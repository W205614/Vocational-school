import copy
import json
from pathlib import Path
import tempfile
import unittest
import yaml
from operations_config import (
    observability, module_defaults, upgrade, MONITORS, private_directory, private_text,
)
from runtime_compose import active_compose


class OperationsConfigurationTest(unittest.TestCase):
    def test_runtime_secrets_have_operator_only_storage_permissions(self):
        import importlib.util

        with tempfile.TemporaryDirectory() as temporary:
            directory = private_directory(Path(temporary) / 'private')
            secret = directory / 'app.env'
            private_text(secret, 'TOKEN=synthetic\n')
            private_text(secret, 'TOKEN=replaced\n')
            self.assertEqual('TOKEN=replaced\n', secret.read_text())
            specification = importlib.util.spec_from_file_location(
                'permission_check',
                Path(__file__).resolve().parents[1] / 'production/database.py',
            )
            permissions = importlib.util.module_from_spec(specification)
            specification.loader.exec_module(permissions)
            self.assertEqual(secret.resolve(), permissions.private_file(secret))

    def test_existing_privacy_and_trial_configuration_is_upgraded_idempotently(self):
        user = module_defaults('user', {})
        self.assertEqual(
            {'provider': 'LOCAL', 'directory': '/run/privacy-exports/private'},
            user['zxt']['privacy']['archive'],
        )
        self.assertEqual(user, module_defaults('user', user))
        custom = {
            'zxt': {
                'privacy': {
                    'archive': {'provider': 'COS', 'directory': '/custom-private'}
                }
            }
        }
        self.assertEqual(custom['zxt'], module_defaults('user', custom)['zxt'])
        media = {
            'zxt': {'auth': {'resource': {'excludeLoginPaths': ['/local-content/**']}}}
        }
        upgraded = module_defaults('media', media)
        self.assertEqual(
            ['/local-content/**', '/trial-content/**'],
            upgraded['zxt']['auth']['resource']['excludeLoginPaths'],
        )
        self.assertEqual(upgraded, module_defaults('media', upgraded))
        self.assertEqual(
            ['/local-content/**'], media['zxt']['auth']['resource']['excludeLoginPaths']
        )

    def test_static_discovery_probe_is_disabled_for_fresh_and_upgraded_module_defaults(
        self,
    ):
        original = {
            "spring": {
                "cloud": {
                    "discovery": {
                        "client": {
                            "simple": {
                                "instances": {
                                    "auth-service": [
                                        {
                                            "uri": "http://app-identity:25001/_modules/auth"
                                        }
                                    ]
                                }
                            }
                        }
                    }
                }
            }
        }
        before = copy.deepcopy(original)
        for alias in ("auth", "gateway", "compact-identity"):
            updated = module_defaults(alias, original)
            client = updated["spring"]["cloud"]["discovery"]["client"]
            self.assertFalse(client["health-indicator"]["enabled"])
            self.assertEqual(
                before["spring"]["cloud"]["discovery"]["client"]["simple"],
                client["simple"],
            )
            self.assertEqual(updated, module_defaults(alias, updated))
        self.assertEqual(before, original)

    def compose(self):
        names = [
            'mysql',
            'redis',
            'rabbitmq',
            'elasticsearch',
            'app-identity',
            'app-commerce',
            'app-education',
            'app-support',
            'app-gateway',
            'web-student',
            'web-admin',
        ]
        result = {
            'services': {
                name: {
                    'image': 'sha256:preserved',
                    'environment': {
                        'APP_PORT': str(24310 if name == 'app-gateway' else 24001)
                    },
                    'volumes': [],
                }
                for name in names
            },
            'volumes': {'original_search_volume': {}},
        }
        result['services']['elasticsearch']['volumes'] = [
            'original_search_volume:/data'
        ]
        return result

    def test_monitor_defaults_match_public_template_and_keep_existing_images(self):
        template = yaml.safe_load(Path(__file__).with_name('compose.yaml').read_text(encoding='utf8'))
        fresh = observability(self.compose())
        for name in MONITORS:
            self.assertEqual(template['services'][name]['image'], fresh['services'][name]['image'])
            fresh['services'][name]['image'] = 'sha256:' + 'a' * 64
        existing = observability(fresh)
        for name in MONITORS:
            self.assertEqual('sha256:' + 'a' * 64, existing['services'][name]['image'])

    def test_hardening_keeps_images_data_and_limits_observability(self):
        original = self.compose()
        before = copy.deepcopy(original)
        result = observability(original, 1000)
        self.assertEqual(before, original)
        for name, service in before['services'].items():
            self.assertEqual(service['image'], result['services'][name]['image'])
        self.assertEqual(
            ['original_search_volume:/data'],
            result['services']['elasticsearch']['volumes'],
        )
        self.assertEqual('unless-stopped', result['services']['mysql']['restart'])
        for name in MONITORS:
            self.assertTrue(
                result['services'][name]['ports'][0].startswith('127.0.0.1:')
            )
            self.assertEqual(
                '3', result['services'][name]['logging']['options']['max-file']
            )
        self.assertIn(
            '--storage.tsdb.retention.size=256MB',
            result['services']['prometheus']['command'],
        )
        self.assertEqual('8m', result['services']['grafana']['healthcheck']['start_period'])
        self.assertEqual(result, observability(result, 1000))

    def test_incremental_upgrade_preserves_custom_settings_and_retains_originals(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            configs = home / '.local/configs'
            configs.mkdir(parents=True)
            original = self.compose()
            (home / 'compose.yaml').write_text(yaml.safe_dump(original))
            gateway = {
                'server': {'port': 24310},
                'zxt': {
                    'gateway': {'proxy': {'trusted-addresses': ['existing-proxy']}}
                },
            }
            (configs / 'gateway.yml').write_text(yaml.safe_dump(gateway))
            backup = upgrade(home, 'private-token', rabbit_hostname='original-node')
            self.assertEqual(
                original, yaml.safe_load((backup / 'compose.yaml').read_text())
            )
            current = yaml.safe_load((configs / 'gateway.yml').read_text())
            self.assertTrue((home / '.local/privacy-exports').is_dir())
            self.assertIn(
                './.local/privacy-exports:/run/privacy-exports',
                yaml.safe_load(active_compose(home).read_text())['services'][
                    'app-identity'
                ]['volumes'],
            )
            self.assertEqual(
                ['existing-proxy'],
                current['zxt']['gateway']['proxy']['trusted-addresses'],
            )
            self.assertEqual('none', current['server']['forward-headers-strategy'])
            self.assertFalse((home / '.local/observability/internal-token').exists())
            collector = yaml.safe_load(active_compose(home).read_text())['services']['prometheus']
            self.assertIn('/run/collector:', collector['tmpfs'][0])
            self.assertIn('ZXT_METRICS_TOKEN', collector['environment'])
            self.assertNotIn('private-token', (home / 'compose.yaml').read_text())
            dashboard = json.loads(
                (home / '.local/observability/dashboards/reliability.json').read_text(
                    encoding='utf8'
                )
            )
            self.assertEqual('tianji-reliability', dashboard['uid'])
            self.assertEqual('Zhixuetang Reliability', dashboard['title'])
            self.assertEqual(
                original, yaml.safe_load((home / 'compose.yaml').read_text())
            )
            self.assertEqual(
                'original-node',
                yaml.safe_load(active_compose(home).read_text())['services'][
                    'rabbitmq'
                ]['hostname'],
            )


if __name__ == '__main__':
    unittest.main()
