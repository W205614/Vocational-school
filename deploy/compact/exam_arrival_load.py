"""Measure fixed-rate exam submissions against a reset, isolated benchmark."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import time

from load_workflows import WorkloadFailure


def fixed_arrivals(submit, count, rate, lanes):
    """Offer one submission per slot. A busy lane drops its slot instead of queueing it."""
    period = 1 / rate
    base = time.monotonic()
    rows = []
    pending = {}
    futures = []

    def send(index, target):
        started = time.monotonic()
        row = {'slot': index, 'scheduledMs': round((target - base) * 1000)}
        if started >= target + period:
            return {**row, 'outcome': 'missed', 'reason': 'late-dispatch'}
        row['startedMs'] = round((started - base) * 1000)
        try:
            submit(index)
        except WorkloadFailure as error:
            row.update(outcome='failed', reason=error.kind)
        else:
            row['outcome'] = 'ok'
        row['latencyMs'] = round((time.monotonic() - started) * 1000)
        return row

    with ThreadPoolExecutor(max_workers=lanes) as pool:
        for index in range(count):
            target = base + index * period
            remaining = target - time.monotonic()
            if remaining > 0:
                time.sleep(remaining)
            lane = index % lanes
            prior = pending.get(lane)
            if prior is not None and not prior.done():
                rows.append({
                    'slot': index, 'scheduledMs': round(index * period * 1000),
                    'outcome': 'missed', 'reason': 'busy-lane',
                })
            else:
                pending[lane] = pool.submit(send, index, target)
                futures.append(pending[lane])
        rows.extend(future.result() for future in futures)
    return sorted(rows, key=lambda row: row['slot'])


def summarize(rows):
    latencies = sorted(row['latencyMs'] for row in rows if row['outcome'] == 'ok')
    return {
        'scheduled': len(rows),
        'started': sum('startedMs' in row for row in rows),
        'missed': sum(row['outcome'] == 'missed' for row in rows),
        'completed': len(latencies),
        'p95Ms': latencies[math.ceil(len(latencies) * .95) - 1] if latencies else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', type=Path, required=True)
    parser.add_argument('--rate', type=int, required=True)
    parser.add_argument('--seconds', type=int, required=True)
    args = parser.parse_args()
    if args.rate < 1 or args.seconds < 1:
        parser.error('Rate and duration must be positive')
    count = args.rate * args.seconds

    import benchmark_snapshot
    from evidence import digest, manifest, utcnow
    from load_workflows import Actor
    from mixed_load import Observer, Stats
    from setup import COMPOSE, LOCAL, OFFSET, ROOT, secrets_config
    from web_transport import web_origin

    benchmark_snapshot.guard()
    origin = web_origin(LOCAL, 24500 + OFFSET)
    if not origin.startswith('https://'):
        parser.error('Exam arrival benchmarks need HTTPS for Secure session renewal; see OPTIMIZATION.md')
    fixture_path = LOCAL / 'load-fixture.json'
    fixture = json.loads(fixture_path.read_text(encoding='utf8'))
    accounts = json.loads((LOCAL / 'load-accounts.json').read_text(encoding='utf8'))
    lanes = min(40, len(accounts), count)
    if not lanes or math.ceil(count / lanes) > fixture['cyclesPerActor']:
        parser.error('The isolated benchmark fixture does not cover the requested slots')

    output = LOCAL / 'performance' / ('exam-arrival-' + str(time.time_ns()))
    output.mkdir(parents=True, exist_ok=False)
    report = {
        'status': 'RUNNING',
        'startedAt': utcnow(),
        'ratePerSecond': args.rate,
        'durationSeconds': args.seconds,
        'fixtureFingerprint': digest(fixture_path),
        'workloadFingerprints': {
            path.name: digest(path)
            for path in (Path(__file__), Path(__file__).with_name('load_workflows.py'))
        },
    }
    actors = []
    observer = None
    try:
        report['phase'] = 'reset'
        benchmark_snapshot.restore(args.snapshot)
        report['manifest'] = manifest(LOCAL, COMPOSE, ROOT, args.snapshot)
        observer = Observer(secrets_config()[0]['ACCEPTANCE_DB_PASSWORD'])
        stats = Stats()
        for index in range(lanes):
            actors.append(Actor(index, 'exam', accounts[index], fixture, origin, stats, observer.scalar))

        def prepare(lane):
            actor = actors[lane]
            actor.login()
            return [
                (index, actor.start_exam(index // lanes))
                for index in range(lane, count, lanes)
            ]

        report['phase'] = 'prepare'
        with ThreadPoolExecutor(max_workers=4) as pool:
            attempts = dict(pair for lane in pool.map(prepare, range(lanes)) for pair in lane)
        if len(set(attempts.values())) != count:
            raise RuntimeError('Expected one independent exam attempt per arrival slot')

        report['phase'] = 'submit'
        observations = fixed_arrivals(
            lambda index: actors[index % lanes].submit_exam(attempts[index]),
            count, args.rate, lanes,
        )
        report['submissions'] = observations
        report.update(summarize(observations))
        report['phase'] = 'drainSubmissions'
        (output / 'result.json').write_text(json.dumps(report, indent=2), encoding='utf8')
        started = time.monotonic()
        report['submissionsDrained'] = observer.drain()
        report['submissionDrainSeconds'] = round(time.monotonic() - started, 3)

        report['phase'] = 'verifyAndGrade'
        def verify_lane(lane):
            actor = actors[lane]
            verified = 0
            for row in observations[lane::lanes]:
                if row['outcome'] != 'ok':
                    continue
                index = row['slot']
                attempt = attempts[index]
                persisted = observer.scalar(
                    """SELECT COUNT(*) FROM tj_exam.exam_attempt a
                       JOIN tj_exam.exam_answer objective ON a.id=objective.attempt_id
                       JOIN tj_exam.exam_answer subjective ON a.id=subjective.attempt_id
                       WHERE a.id=%s AND a.status='WAIT_GRADING' AND a.submitted_at IS NOT NULL
                       AND objective.question_id=%s AND objective.score=10
                       AND subjective.question_id=%s AND subjective.response='reliable transactions'""",
                    (attempt, fixture['objective'], fixture['subjective']),
                )
                if persisted != 1:
                    raise WorkloadFailure('submission-persistence')
                if 'teacher' not in actor.clients:
                    actor.login('teacher')
                actor.grade_exam(attempt)
                receipts = observer.scalar(
                    """SELECT COUNT(*) FROM tj_exam.reliability_outbox o
                       JOIN tj_learning.reliability_inbox i ON i.event_id COLLATE utf8mb4_bin=o.event_id COLLATE utf8mb4_bin
                       WHERE o.business_key=%s AND i.consumer_name='learning.exam'""",
                    ('exam:' + attempt + ':passed',),
                )
                if receipts != 1:
                    raise WorkloadFailure('exam-receipt-count')
                verified += 1
            return verified

        # Grading starts after the measured arrivals. One worker owns each lane's sessions.
        report['graded'] = 0
        with ThreadPoolExecutor(max_workers=min(lanes, 8)) as pool:
            for verified in pool.map(verify_lane, range(lanes)):
                report['graded'] += verified
        report['persisted'] = report['graded']

        report['phase'] = 'drainGrading'
        started = time.monotonic()
        report['gradingDrained'] = observer.drain()
        report['gradingDrainSeconds'] = round(time.monotonic() - started, 3)
        report['phase'] = 'validate'
        report['status'] = 'FAILED'
        if (
            report['started'] == report['completed'] == report['persisted'] == report['graded'] == count
            and report['missed'] == 0
            and report['p95Ms'] <= 3000
            and report['submissionsDrained']
            and report['gradingDrained']
            and observer.invariants()
        ):
            report['status'] = 'PASSED'
    except BaseException as error:
        report['status'] = 'FAILED'
        report['failureType'] = getattr(error, 'kind', type(error).__name__)
        raise
    finally:
        report['finishedAt'] = utcnow()
        (output / 'result.json').write_text(json.dumps(report, indent=2), encoding='utf8')
        print('Exam arrival report:', output / 'result.json')
        for actor in actors:
            for client in actor.clients.values():
                client.close()
        if observer is not None:
            observer.close()
    return 0 if report['status'] == 'PASSED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
