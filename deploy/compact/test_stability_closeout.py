import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest

from exam_arrival_load import fixed_arrivals, summarize
from recovery_result import RecoveryResult
from student_catalog import await_catalog


class CatalogTest(unittest.TestCase):
    def test_http_200_empty_catalog_cannot_hide_missing_course_and_recovers(self):
        class Handler(BaseHTTPRequestHandler):
            published = False

            def do_GET(self):
                data = {'id': '9007199254740993'} if self.path.endswith('/9007199254740993') else {
                    'list': [{'id': '9007199254740993'}] if self.published else []
                }
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({'code': 200, 'data': data}).encode())

            def log_message(self, *_):
                pass

        with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                origin = 'http://127.0.0.1:' + str(server.server_port)
                await_catalog(origin, None, timeout=0)
                with self.assertRaisesRegex(RuntimeError, 'missing from the catalog'):
                    await_catalog(origin, ('9007199254740993', 'Course'), timeout=0)
                Handler.published = True
                await_catalog(origin, ('9007199254740993', 'Course'), timeout=0)
            finally:
                server.shutdown()
                thread.join()


class RecoveryReportTest(unittest.TestCase):
    def test_browser_failure_keeps_prior_phase_and_browser_diagnostics(self):
        with TemporaryDirectory() as directory:
            home = Path(directory)
            report = RecoveryResult(home, home / 'backup', upgrading=True)
            with report.phase('rawRestore'):
                report.result['rawRestoreProof']['status'] = 'PASSED'
            with self.assertRaisesRegex(RuntimeError, 'browser assertion failed'):
                with report.phase('browser', ('browser.log', 'missing.log')):
                    (home / 'browser.log').write_text('diagnostic', encoding='utf8')
                    report.result['browser'] = {'status': 'FAILED', 'failed': 1}
                    raise RuntimeError('browser assertion failed')
            result = json.loads(report.path.read_text(encoding='utf8'))
            self.assertEqual('FAILED', result['status'])
            self.assertEqual('browser', result['failedPhase'])
            self.assertEqual('PASSED', result['rawRestoreProof']['status'])
            self.assertEqual('FAILED', result['migrationUpgradeProof']['status'])
            self.assertEqual({'status': 'FAILED', 'failed': 1}, result['browser'])
            self.assertEqual(['browser.log'], result['phases']['browser']['logs'])
            self.assertGreaterEqual(result['phases']['browser']['durationSeconds'], 0)


class FixedArrivalsTest(unittest.TestCase):
    def test_occupied_lane_does_not_queue_missed_submissions(self):
        def submit(_):
            time.sleep(0.35)

        rows = fixed_arrivals(submit, count=3, rate=10, lanes=1)
        report = summarize(rows)
        self.assertEqual(3, report['scheduled'])
        self.assertEqual(1, report['started'])
        self.assertEqual(2, report['missed'])
        self.assertTrue(all(row['reason'] == 'busy-lane' for row in rows[1:]))
