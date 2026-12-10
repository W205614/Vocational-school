package com.zhixuetang.learning.config;

import io.micrometer.core.instrument.MeterRegistry;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.time.Clock;
import java.time.LocalDateTime;
import java.time.YearMonth;

import static com.zhixuetang.learning.service.impl.LearningSeasonService.MONTH;

/** Scrapes use the cached database sample and the local maintenance lifecycle. */
@Slf4j
@Component
public class LearningSeasonMetrics {
    private static final int SAMPLE_STALE_SECONDS = 45;

    private final JdbcTemplate jdbc;
    private final Clock clock;
    private volatile Sample sample = new Sample(Double.NaN, 0, 0, 0);
    private volatile boolean running;
    private volatile long lastCompleted;

    public LearningSeasonMetrics(
            JdbcTemplate jdbc, @Qualifier("learningClock") Clock clock, MeterRegistry meters) {
        this.jdbc = jdbc;
        this.clock = clock;
        meters.gauge("zxt.seasons.blocked", this, metrics -> metrics.sample.blocked());
        meters.gauge("zxt.seasons.metrics.last.success.timestamp.seconds", this,
                metrics -> metrics.sample.observedAt());
        meters.gauge("zxt.seasons.maintenance.last.completed.timestamp.seconds", this,
                metrics -> metrics.lastCompleted);
        meters.gauge("zxt.seasons.settlement.last.success.timestamp.seconds", this,
                metrics -> metrics.sample.settledAt());
        meters.gauge("zxt.seasons.settlement.oldest.due.seconds", this,
                LearningSeasonMetrics::oldestDueSeconds);
        meters.gauge("zxt.seasons.settlement.state", this, LearningSeasonMetrics::state);
    }

    public void observeMaintenance(Runnable maintenance) {
        running = true;
        try {
            maintenance.run();
        } finally {
            lastCompleted = clock.instant().getEpochSecond();
            running = false;
        }
    }

    @Scheduled(fixedDelayString = "${zxt.learning.season-metrics-interval-ms:15000}")
    public void refresh() {
        try {
            LocalDateTime now = LocalDateTime.now(clock);
            sample = jdbc.queryForObject("""
                    SELECT COUNT(CASE WHEN state='BLOCKED' AND board_month<? THEN 1 END) AS blocked,
                           MIN(CASE WHEN state NOT IN ('SETTLED','LEGACY_READONLY') AND freeze_at<=?
                                    THEN freeze_at END) AS oldest_due,
                           MAX(CASE WHEN state='SETTLED' THEN settled_at END) AS last_settled
                      FROM learning_season
                    """,
                    (row, index) -> new Sample(
                            row.getLong("blocked"),
                            timestamp(row.getObject("oldest_due", LocalDateTime.class)),
                            timestamp(row.getObject("last_settled", LocalDateTime.class)),
                            timestamp(now)),
                    YearMonth.from(now).format(MONTH), now);
        } catch (RuntimeException unavailable) {
            log.warn("赛季结算指标采样失败: {}", unavailable.getClass().getSimpleName());
        }
    }

    private long oldestDueSeconds() {
        long oldest = sample.oldestDueAt();
        return oldest == 0 ? 0 : Math.max(0, clock.instant().getEpochSecond() - oldest);
    }

    private int state() {
        Sample observed = sample;
        if (observed.observedAt() == 0
                || clock.instant().getEpochSecond() - observed.observedAt() > SAMPLE_STALE_SECONDS)
            return 4;
        if (running) return 1;
        if (observed.blocked() > 0) return 2;
        return observed.oldestDueAt() != 0 ? 3 : 0;
    }

    private long timestamp(LocalDateTime date) {
        return date == null ? 0 : date.atZone(clock.getZone()).toEpochSecond();
    }

    private record Sample(double blocked, long oldestDueAt, long settledAt, long observedAt) {}
}
