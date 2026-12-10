"""Persist the result of each completed recovery phase before advancing."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import time


class RecoveryResult:
    def __init__(self, directory, backup, upgrading):
        self.directory = directory
        self.path = directory / 'recovery-result.json'
        self.result = {
            'status': 'PENDING',
            'backup': str(backup),
            'rawRestoreProof': {'status': 'PENDING'},
            'migrationUpgradeProof': {'status': 'PENDING' if upgrading else 'NOT_REQUESTED'},
            'phases': {},
        }
        self.upgrading = upgrading

    def save(self):
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.result, indent=2), encoding='utf8')
        temporary.replace(self.path)

    @contextmanager
    def phase(self, name, logs=()):
        started = time.monotonic()
        phase = {'status': 'RUNNING', 'startedAt': datetime.now(timezone.utc).isoformat()}
        self.result['phases'][name] = phase
        self.save()
        try:
            yield
        except BaseException as error:
            phase['status'] = 'FAILED'
            self.result.update(
                status='FAILED', failedPhase=name, failureType=type(error).__name__
            )
            if self.result['rawRestoreProof']['status'] == 'PENDING':
                self.result['rawRestoreProof']['status'] = 'FAILED'
            if self.upgrading:
                self.result['migrationUpgradeProof']['status'] = 'FAILED'
            raise
        else:
            phase['status'] = 'PASSED'
        finally:
            phase['durationSeconds'] = round(time.monotonic() - started, 3)
            phase['logs'] = [log for log in logs if (self.directory / log).is_file()]
            self.save()
