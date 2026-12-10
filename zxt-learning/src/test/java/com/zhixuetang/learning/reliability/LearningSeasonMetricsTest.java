package com.zhixuetang.learning.reliability;

import com.zhixuetang.learning.config.LearningSeasonMetrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;

import java.sql.ResultSet;
import java.time.*;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class LearningSeasonMetricsTest {
    @Test
    @SuppressWarnings("unchecked")
    void tracksDueSeasonsMaintenanceAndStaleDatabaseSamples() throws Exception {
        var jdbc = mock(JdbcTemplate.class);
        var now = Instant.parse("2026-09-30T17:00:00Z");
        var clock = mock(Clock.class);
        when(clock.instant()).thenReturn(now);
        when(clock.getZone()).thenReturn(ZoneId.of("Asia/Shanghai"));
        var localTime = LocalDateTime.ofInstant(now, clock.getZone());
        var row = mock(ResultSet.class);
        when(jdbc.queryForObject(anyString(), any(RowMapper.class), eq("202610"), any(LocalDateTime.class)))
                .thenAnswer(call -> ((RowMapper<?>) call.getArgument(1)).mapRow(row, 0));

        var meters = new SimpleMeterRegistry();
        try {
            var metrics = new LearningSeasonMetrics(jdbc, clock, meters);
            var state = meters.get("zxt.seasons.settlement.state").gauge();
            var oldest = meters.get("zxt.seasons.settlement.oldest.due.seconds").gauge();
            var settled = meters.get("zxt.seasons.settlement.last.success.timestamp.seconds").gauge();
            var completed = meters.get("zxt.seasons.maintenance.last.completed.timestamp.seconds").gauge();
            assertEquals(4, state.value());
            verifyNoInteractions(jdbc);

            metrics.refresh();
            assertEquals(0, state.value());
            assertEquals(0, oldest.value());
            metrics.observeMaintenance(() -> assertEquals(1, state.value()));
            assertEquals(now.getEpochSecond(), completed.value());
            assertEquals(0, state.value());

            when(row.getLong("blocked")).thenReturn(1L);
            when(row.getObject("oldest_due", LocalDateTime.class)).thenReturn(localTime.minusSeconds(181));
            metrics.refresh();
            assertEquals(2, state.value());
            assertEquals(181, oldest.value());

            when(clock.instant()).thenReturn(now.plusSeconds(46));
            when(jdbc.queryForObject(anyString(), any(RowMapper.class), eq("202610"), any(LocalDateTime.class)))
                    .thenThrow(new IllegalStateException("database unavailable"));
            metrics.refresh();
            assertEquals(4, state.value());
            assertEquals(227, oldest.value());

            when(row.getLong("blocked")).thenReturn(0L);
            when(row.getObject("oldest_due", LocalDateTime.class)).thenReturn(null);
            when(row.getObject("last_settled", LocalDateTime.class)).thenReturn(localTime.plusSeconds(46));
            doAnswer(call -> ((RowMapper<?>) call.getArgument(1)).mapRow(row, 0)).when(jdbc)
                    .queryForObject(anyString(), any(RowMapper.class), eq("202610"), any(LocalDateTime.class));
            metrics.refresh();
            assertEquals(0, state.value());
            assertEquals(0, oldest.value());
            assertEquals(now.plusSeconds(46).getEpochSecond(), settled.value());
        } finally {
            meters.close();
        }
    }
}
