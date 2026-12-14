"""Reproducible compact deployment. Defaults create synthetic data in a new isolated project.
No private historical artifact is needed. init refuses an occupied application database.
"""

from runtime_compose import (
    active_compose,
    compose_command,
    resolve_project,
    rabbit_username,
)
from pathlib import Path
import argparse, hashlib, json, os, re, secrets, shutil, subprocess, sys, time
import yaml

SOURCE = Path(__file__).resolve().parent
BASE = Path(os.environ.get('ZXT_COMPACT_HOME', str(SOURCE))).resolve()
BASE.mkdir(parents=True, exist_ok=True)
ROOT = SOURCE.parents[1]
ACC = SOURCE.parent / 'acceptance'
LOCAL = BASE / '.local'
sys.path.insert(0, str(ACC))
from start_service import MODULES
from operations_config import private_directory, private_file, private_text

GROUPS = {
    'identity': ['auth', 'user'],
    'commerce': ['trade', 'pay', 'promotion'],
    'education': ['course', 'learning', 'exam', 'remark'],
    'support': ['media', 'search', 'message', 'data'],
}
PORTS = {
    'identity': 24001,
    'commerce': 24002,
    'education': 24003,
    'support': 24004,
    'gateway': 24310,
}
OFFSET = int(os.environ.get('ZXT_COMPACT_PORT_OFFSET', '0'))
PORTS = {k: v + OFFSET for k, v in PORTS.items()}
PROJECT = resolve_project(BASE, os.environ.get('ZXT_COMPACT_PROJECT'))
COMPOSE = compose_command(BASE, PROJECT)


def run(command, name, input=None):
    LOCAL.mkdir(exist_ok=True)
    with (LOCAL / (name + '.log')).open('wb') as log:
        result = subprocess.run(
            command, input=input, stdout=log, stderr=subprocess.STDOUT
        )
    if result.returncode:
        raise RuntimeError('Command failed; private diagnostic: ' + name + '.log')


def mysql(sql):
    result = subprocess.run(
        COMPOSE
        + [
            'exec',
            '-T',
            'mysql',
            'sh',
            '-c',
            'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -uroot -N -B --default-character-set=utf8mb4',
        ],
        input=sql.encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode:
        (LOCAL / 'mysql-error.log').write_bytes(result.stderr)
        raise RuntimeError('SQL failed; private diagnostic retained')
    return result.stdout.decode('utf8').strip()


def secrets_config():
    private_directory(LOCAL)
    from secret_store import environment, write_values, read_values
    if not (BASE / '.env').exists() and not (LOCAL / 'environment.enc').exists():
        write_values(BASE, 'environment', {
            k: secrets.token_hex(32) for k in (
                'ACCEPTANCE_DB_PASSWORD', 'ACCEPTANCE_MQ_PASSWORD',
                'ACCEPTANCE_INTERNAL_TOKEN', 'ACCEPTANCE_GRAFANA_PASSWORD')})
        private_text(BASE / '.env', '# Credentials are encrypted in .local/environment.enc\n')
    env = environment(BASE)
    legacy = LOCAL / 'database-accounts.json'
    if legacy.exists():
        accounts = json.loads(legacy.read_text(encoding='utf8'))
    elif (LOCAL / 'database-accounts.enc').exists():
        accounts = read_values(BASE, 'database-accounts')
    else:
        accounts = {a: secrets.token_hex(24) for a in MODULES
                    if MODULES[a][3] and a != 'data'}
        write_values(BASE, 'database-accounts', accounts)
    os.environ.update({'ZXT_DB_' + a: value for a, value in accounts.items()})
    return env, {a: pw for a, pw in accounts.items() if a != 'data'}


def prepare(infrastructure_images=None):
    if (LOCAL / 'init-state.json').exists() or any((LOCAL / 'configs').glob('*.yml')):
        raise RuntimeError('Existing deployment: use incremental upgrade, not prepare')
    if subprocess.check_output(
        [
            'docker',
            'ps',
            '-aq',
            '--filter',
            'label=com.docker.compose.project=' + PROJECT,
        ],
        text=True,
    ).strip():
        raise RuntimeError(
            'This project already owns containers; prepare requires a fresh deployment'
        )
    from tuning_profile import profile

    tuning = profile(
        sum(
            database is not None and alias not in {'data', 'gateway'}
            for alias, (_, _, _, database) in MODULES.items()
        )
    )
    env, dbkeys = secrets_config()
    configs = LOCAL / 'configs'
    configs.mkdir(exist_ok=True)
    (LOCAL / 'objects').mkdir(exist_ok=True)
    from operations_config import private_export_directory

    private_export_directory(BASE)
    private_text(LOCAL / 'app.env', 'ZXT_INTERNAL_TOKEN=${ACCEPTANCE_INTERNAL_TOKEN:?Decrypt credentials first}\n')
    key = LOCAL / 'signing.jks'
    if not key.exists():
        run(
            [
                shutil.which('keytool') or 'keytool',
                '-genkeypair',
                '-alias',
                'compact',
                '-keyalg',
                'RSA',
                '-keysize',
                '2048',
                '-validity',
                '365',
                '-dname',
                'CN=Zhixuetang Local Compact',
                '-storetype',
                'JKS',
                '-keystore',
                str(key),
                '-storepass',
                env['ACCEPTANCE_INTERNAL_TOKEN'],
                '-keypass',
                env['ACCEPTANCE_INTERNAL_TOKEN'],
            ],
            'keytool',
        )
    targets = {
        a: 'http://app-' + g + ':' + str(PORTS[g]) + '/_modules/' + a
        for g, aliases in GROUPS.items()
        for a in aliases
    }
    owners = {a: g for g, aliases in GROUPS.items() for a in aliases}
    internal_ports = {g: PORTS[g] + 1000 for g in GROUPS}
    excludes = [
        line.strip()
        for source in ROOT.glob(
            'zxt-*/**/src/main/resources/META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports'
        )
        for line in source.read_text(encoding='utf8').splitlines()
        if line.strip()
    ] + [
        'com.zhixuetang.authsdk.resource.config.ResourceInterceptorConfiguration',
        'com.zhixuetang.authsdk.resource.config.FeignRelayUserAutoConfiguration',
        'org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration',
        'org.springframework.boot.amqp.autoconfigure.RabbitAutoConfiguration',
        'org.springframework.boot.data.redis.autoconfigure.DataRedisAutoConfiguration',
        'com.baomidou.mybatisplus.autoconfigure.MybatisPlusAutoConfiguration',
    ]
    for alias, (module, _, _, database) in MODULES.items():
        if alias in {'data', 'gateway'}:
            database = None
        c = yaml.safe_load(
            (ROOT / module / 'src/main/resources/application.yml').read_text(
                encoding='utf8'
            )
        )
        s = c['spring']
        c['server'] = {
            'port': PORTS.get(alias, 0),
            'shutdown': 'graceful',
            'forward-headers-strategy': 'none',
        }
        s['profiles'] = {'active': 'local-simulator'}
        s['config'] = {'import': []}
        s['main'] = {'allow-bean-definition-overriding': False}
        # Fixed-delay tasks keep one pending invocation per registered job. Two bounded
        # scheduler threads let durable progress flushing coexist with command/outbox
        # polling, instead of serializing every task behind one busy database batch.
        task = s.setdefault('task', {})
        task.setdefault('scheduling', {}).update(
            {
                'pool': {'size': tuning['workers']},
                'thread-name-prefix': alias + '-schedule-',
            }
        )
        task.setdefault('execution', {}).update(
            {
                'pool': {
                    'core-size': tuning['workers'],
                    'max-size': 4,
                    'queue-capacity': 100,
                }
            }
        )
        s['cloud']['sentinel'] = {'enabled': False}
        s['cloud']['nacos'] = {
            'config': {'enabled': False, 'import-check': {'enabled': False}},
            'discovery': {'enabled': False},
        }
        module_targets = {
            a: (
                'http://'
                + ('127.0.0.1' if owners.get(alias) == g else 'app-' + g)
                + ':'
                + str(internal_ports[g])
                + '/_modules/'
                + a
            )
            for a, g in owners.items()
        }
        s['cloud']['discovery'] = {
            'client': {
                'health-indicator': {'enabled': False},
                'simple': {
                    'instances': {
                        a + '-service': [{'uri': url}]
                        for a, url in module_targets.items()
                    }
                },
            }
        }
        clients = (
            s['cloud']
            .setdefault('openfeign', {})
            .setdefault('client', {})
            .setdefault('config', {})
        )
        s['cloud']['openfeign']['httpclient'] = {
            'connection-timeout': 1500,
            'max-connections': 128,
            'max-connections-per-route': 64,
            'hc5': {
                'connection-request-timeout': 1500,
                'connection-request-timeout-unit': 'milliseconds',
                'socket-timeout': 5,
                'socket-timeout-unit': 'seconds',
            },
        }
        for a, url in module_targets.items():
            clients[a] = clients[a + '-service'] = {
                'url': url,
                'connectTimeout': 1500,
                'readTimeout': 5000,
                'loggerLevel': 'none',
            }
        for source in ROOT.glob('zxt-*/**/src/main/java/**/*Client.java'):
            for declaration in re.findall(
                r'@FeignClient\(([^)]*)\)', source.read_text(encoding='utf8')
            ):
                named = re.search(r'(?:value|name)\s*=\s*"([^"]+)"', declaration)
                positional = re.match(r'\s*"([^"]+)"', declaration)
                service = named or positional
                if not service:
                    continue
                target = module_targets.get(service.group(1).removesuffix('-service'))
                context = re.search(r'contextId\s*=\s*"([^"]+)"', declaration)
                if target and context:
                    clients[context.group(1)] = {
                        'url': target,
                        'connectTimeout': 1500,
                        'readTimeout': 5000,
                        'loggerLevel': 'none',
                    }
        s['data'] = {'redis': {'host': 'redis', 'port': 6379, 'timeout': '2s'}}
        s['rabbitmq'] = {
            'host': 'rabbitmq',
            'port': 5672,
            'username': 'zhixuetang',
            'password': '${ACCEPTANCE_MQ_PASSWORD}',
            'publisher-confirm-type': 'correlated',
            'publisher-returns': True,
            'listener': {
                'simple': {
                    'retry': {
                        'enabled': True,
                        'max-attempts': 3,
                        'initial-interval': '500ms',
                    },
                    'default-requeue-rejected': False,
                    'concurrency': 1,
                    'max-concurrency': 2,
                    'prefetch': 10,
                }
            },
        }
        if database:
            s['datasource'] = {
                'url': 'jdbc:mysql://mysql:3306/'
                + database
                + '?connectionTimeZone=Asia/Shanghai&forceConnectionTimeZoneToSession=true',
                'username': 'app_' + alias,
                'password': '${ZXT_DB_' + alias + '}',
                'driver-class-name': 'com.mysql.cj.jdbc.Driver',
                'hikari': {
                    'maximum-pool-size': tuning['pool'],
                    'minimum-idle': 0,
                    'idle-timeout': 60000,
                    'connection-timeout': 3000,
                    'pool-name': alias + '-db',
                },
            }
        else:
            s.pop('datasource', None)
            s['autoconfigure'] = {
                'exclude': [
                    'org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration'
                ]
            }
        zxt = c.setdefault('zxt', {})
        zxt['xxljob'] = {'enabled': False}
        zxt.setdefault('swagger', {})['enable'] = False
        zxt['feign'] = {
            'max-concurrent': 32,
            'internal-ports': ','.join(str(port) for port in internal_ports.values()),
        }
        zxt['reliability'] = {
            'enabled': database is not None,
            'operation-interval-ms': tuning['interval'],
            'dispatch-interval-ms': tuning['interval'],
            'operation-core': tuning['workers'],
            'operation-max': 4,
            'outbox-core': tuning['workers'],
            'outbox-max': 2,
        }
        if alias == 'trade':
            zxt.setdefault('trade', {}).update(
                {
                    'creation-interval-ms': tuning['interval'],
                    'financial-interval-ms': tuning['interval'],
                }
            )
        resource = zxt.setdefault('auth', {}).setdefault('resource', {})
        resource['enable'] = True
        resource.setdefault('excludeLoginPaths', []).extend(
            ['/actuator/health/**', '/readyz']
        )
        if alias in ('course', 'search'):
            resource['excludeLoginPaths'].extend(['/api/v2/public/**'])
        if alias == 'auth':
            c['encrypt'] = {
                'key-store': {
                    'alias': 'compact',
                    'location': 'file:/run/compact/signing.jks',
                    'password': '${ZXT_INTERNAL_TOKEN}',
                    'secret': '${ZXT_INTERNAL_TOKEN}',
                }
            }
            resource['includeLoginPaths'] = [
                '/menus/me',
                '/accounts/logout',
                '/accounts/sessions/**',
            ]
        if alias == 'user':
            zxt['privacy'] = {
                'archive': {
                    'provider': 'LOCAL',
                    'directory': '/run/privacy-exports/private',
                }
            }
        if alias == 'media':
            zxt['platform'] = {'file': 'LOCAL', 'media': 'LOCAL'}
            zxt['local-storage'] = {'enabled': True, 'directory': '/run/objects'}
            zxt['tencent']['vod']['enable'] = False
            zxt['tencent']['cos']['enable'] = False
            resource['excludeLoginPaths'].extend(
                ['/local-content/**', '/trial-content/**', '/course-covers/*']
            )
            s['servlet'] = {
                'multipart': {'max-file-size': '200MB', 'max-request-size': '201MB'}
            }
        if alias == 'search':
            s['elasticsearch'] = {'uris': 'http://elasticsearch:9200'}
            zxt['interests'] = {'top-number': 10}
        if alias == 'message':
            zxt.setdefault('sms', {})['simulated'] = True
        if alias == 'pay':
            zxt['pay']['simulated'] = True
            zxt['pay']['notifyHost'] = (
                'http://app-gateway:' + str(PORTS['gateway']) + '/api/v2'
            )
            resource['excludeLoginPaths'].extend(
                [
                    '/pay-orders/**',
                    '/refund-orders/**',
                    '/pay-channels/list',
                    '/notify/**',
                ]
            )
        if alias == 'learning':
            zxt['learning'] = {
                'progress-interval-ms': tuning['interval'],
                'points-interval-ms': tuning['interval'],
            }
        if alias == 'gateway':
            s['main']['web-application-type'] = 'reactive'
            s['cloud']['gateway']['server']['webflux']['routes'] = []
            zxt['routes'] = targets
            zxt['simulators'] = {
                'enabled': True,
                'url': targets['pay'],
                'storage': True,
                'video': True,
                'sms': True,
            }
            zxt['reliability'] = {'enabled': False}
            resource['enable'] = False
        c['springdoc'] = {
            'api-docs': {'enabled': False},
            'swagger-ui': {'enabled': False},
        }
        c['mybatis-plus'] = {
            'mapper-locations': 'classpath*:mapper/**/*.xml',
            'configuration': {'map-underscore-to-camel-case': True},
        }
        c['logging'] = {
            'level': {'root': 'INFO', 'com.alibaba.nacos': 'WARN', 'feign': 'WARN'}
        }
        c['management']['endpoint']['health']['group']['readiness']['include'] = (
            'readinessState,redis' + (',db' if database else '')
        )
        from operations_config import module_defaults

        c = module_defaults(alias, c)
        (configs / (alias + '.yml')).write_text(
            yaml.safe_dump(c, allow_unicode=True, sort_keys=False), encoding='utf8'
        )
    for group in GROUPS:
        c = {
            'server': {
                'port': PORTS[group],
                'shutdown': 'graceful',
                'tomcat': {
                    'threads': {'max': 80, 'min-spare': 4},
                    'accept-count': 50,
                    'max-connections': 2000,
                },
            },
            'spring': {
                'application': {'name': group + '-app'},
                'autoconfigure': {'exclude': excludes},
                'main': {'allow-bean-definition-overriding': False},
                'cloud': {
                    'sentinel': {'enabled': False},
                    'nacos': {
                        'config': {
                            'enabled': False,
                            'import-check': {'enabled': False},
                        },
                        'discovery': {'enabled': False},
                    },
                },
            },
            'zxt': {
                'compact': {'config-directory': '/run/compact/configs'},
                'reliability': {'enabled': False},
            },
            'management': {
                'endpoints': {
                    'web': {'exposure': {'include': 'health,info,prometheus'}}
                },
                'endpoint': {
                    'health': {
                        'probes': {'enabled': True},
                        'group': {
                            'readiness': {
                                'include': 'readinessState,modules',
                                'additional-path': 'server:/readyz',
                            }
                        },
                    }
                },
            },
        }
        c['zxt']['compact']['internal-port'] = internal_ports[group]
        c['spring']['cloud']['discovery'] = {
            'client': {'health-indicator': {'enabled': False}}
        }
        (configs / (group + '.yml')).write_text(
            yaml.safe_dump(c, sort_keys=False), encoding='utf8'
        )
    infrastructure = {
        'mysql': {
            'image': 'mysql:8.4',
            'environment': {
                'MYSQL_ROOT_PASSWORD': '${ACCEPTANCE_DB_PASSWORD}',
                'TZ': 'Asia/Shanghai',
            },
            'command': [
                '--default-time-zone=+08:00',
                '--innodb-buffer-pool-size=256M',
                '--max-connections=160',
            ],
            'ports': ['127.0.0.1:' + str(24316 + OFFSET) + ':3306'],
            'volumes': ['compact_mysql:/var/lib/mysql'],
            'mem_limit': '1g',
            'healthcheck': {
                'test': [
                    'CMD-SHELL',
                    'MYSQL_PWD=$$MYSQL_ROOT_PASSWORD mysql -uroot -N -e "SELECT 1"',
                ],
                'interval': '5s',
                'timeout': '3s',
                'retries': 60,
            },
        },
        'redis': {
            'image': 'redis:7.4-alpine',
            'command': [
                'redis-server',
                '--appendonly',
                'yes',
                '--maxmemory',
                '192mb',
                '--maxmemory-policy',
                'noeviction',
            ],
            'ports': ['127.0.0.1:' + str(24379 + OFFSET) + ':6379'],
            'volumes': ['compact_redis:/data'],
            'mem_limit': '256m',
            'healthcheck': {
                'test': ['CMD', 'redis-cli', 'ping'],
                'interval': '5s',
                'timeout': '3s',
                'retries': 30,
            },
        },
        'rabbitmq': {
            'image': 'rabbitmq:4.1-management',
            'environment': {
                'RABBITMQ_DEFAULT_USER': 'zhixuetang',
                'RABBITMQ_DEFAULT_PASS': '${ACCEPTANCE_MQ_PASSWORD}',
            },
            'ports': ['127.0.0.1:' + str(24373 + OFFSET) + ':5672'],
            'volumes': ['compact_rabbit:/var/lib/rabbitmq'],
            'mem_limit': '512m',
            'healthcheck': {
                # The diagnostics CLI can create the Erlang cookie during first boot.
                'test': ['CMD', 'gosu', 'rabbitmq', 'rabbitmq-diagnostics', '-q', 'ping'],
                'interval': '5s',
                'timeout': '10s',
                'retries': 30,
            },
        },
        'elasticsearch': {
            'image': 'docker.elastic.co/elasticsearch/elasticsearch:9.5.5',
            'environment': {
                'discovery.type': 'single-node',
                'xpack.security.enabled': 'false',
                'ES_JAVA_OPTS': '-Xms512m -Xmx512m',
            },
            'ports': ['127.0.0.1:' + str(24920 + OFFSET) + ':9200'],
            'volumes': ['compact_search_v9:/usr/share/elasticsearch/data'],
            'mem_limit': '1536m',
            'healthcheck': {
                'test': [
                    'CMD-SHELL',
                    'curl -fsS http://localhost:9200/_cluster/health',
                ],
                'interval': '5s',
                'timeout': '3s',
                'retries': 60,
            },
        },
    }
    services = dict(infrastructure)
    infrastructure['elasticsearch'][
        'image'
    ] = 'docker.elastic.co/elasticsearch/elasticsearch:9.5.5'
    infrastructure['elasticsearch']['volumes'] = [
        'compact_search_v9:/usr/share/elasticsearch/data'
    ]
    for group in list(GROUPS) + ['gateway']:
        from application_layout import application_mounts, application_dependencies

        services['app-' + group] = {
            'image': 'zhixuetang-compact/' + group + ':local',
            'restart': 'unless-stopped',
            'env_file': ['./.local/app.env'],
            'ports': ['127.0.0.1:' + str(PORTS[group]) + ':' + str(PORTS[group])],
            'volumes': application_mounts(group),
            'mem_limit': '1536m' if group != 'gateway' else '768m',
            'environment': {
                'APP_PORT': str(PORTS[group]),
                'ACCEPTANCE_MQ_PASSWORD': '${ACCEPTANCE_MQ_PASSWORD:?Decrypt credentials first}',
                **{'ZXT_DB_' + a: '${ZXT_DB_' + a + ':?Decrypt credentials first}'
                   for a in GROUPS.get(group, []) if a in dbkeys},
            },
            'command': [
                '--spring.config.location=file:/run/compact/configs/' + group + '.yml'
            ],
            'depends_on': application_dependencies(group),
            'healthcheck': {
                'test': [
                    'CMD',
                    'java',
                    '-Xms16m',
                    '-Xmx32m',
                    '-cp',
                    '/app/health',
                    'HealthProbe',
                ],
                'interval': '10s',
                'timeout': '4s',
                'start_period': '90s',
                'retries': 30,
            },
        }
        from http_ports import listener_sysctls

        services['app-' + group]['sysctls'] = listener_sysctls(
            PORTS[group], internal_ports.get(group)
        )
    for app, port in [('student', 24500 + OFFSET), ('admin', 24501 + OFFSET)]:
        services['web-' + app] = {
            'image': 'zhixuetang-compact/' + app + ':local',
            'environment': {'GW_UPSTREAM': 'app-gateway:' + str(PORTS['gateway'])},
            'ports': ['127.0.0.1:' + str(port) + ':8080'],
            'mem_limit': '128m',
            'depends_on': {'app-gateway': {'condition': 'service_healthy'}},
        }
    from operations_config import observability, generate

    compose = observability(
        {
            'name': PROJECT,
            'services': services,
            'volumes': {
                n: {}
                for n in [
                    'compact_mysql',
                    'compact_redis',
                    'compact_rabbit',
                    'compact_search',
                    'compact_search_v9',
                ]
            },
        },
        OFFSET,
    )
    for service, image in (infrastructure_images or {}).items():
        compose['services'][service]['image'] = image
    active_compose(BASE).write_text(
        yaml.safe_dump(compose, sort_keys=False), encoding='utf8'
    )
    generate(BASE, compose, env['ACCEPTANCE_INTERNAL_TOKEN'])
    print(
        'Independent compact configuration generated; secrets kept in ignored files',
        flush=True,
    )


def initialize(clone=None, migrate_schema=True):
    if not migrate_schema and clone is None:
        raise RuntimeError('Skipping migration requires a complete recovery bundle')
    run(
        COMPOSE + ['up', '-d', '--wait', 'mysql', 'redis', 'rabbitmq', 'elasticsearch'],
        'infra',
    )
    occupied = (
        mysql(
            "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name LIKE 'tj\\_%'"
        )
        != '0'
    )
    state = LOCAL / 'init-state.json'
    if occupied and not state.exists():
        raise RuntimeError(
            'Refusing to replace an occupied business schema without this initializer journal'
        )
    if not state.exists():
        state.write_text(
            json.dumps({'phase': 'IMPORTING', 'clone': str(clone) if clone else None}),
            encoding='utf8',
        )
    phase = json.loads(state.read_text(encoding='utf8'))['phase']
    if phase == 'COMPLETE':
        print('Initialization already completed')
        return
    if phase == 'IMPORTING' and clone:
        from zipfile import ZipFile

        sys.path.insert(0, str(SOURCE.parent / 'operations'))
        from runtime_backup import verify

        verify(clone)
        run(
            COMPOSE
            + [
                'exec',
                '-T',
                'mysql',
                'sh',
                '-c',
                'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -uroot',
            ],
            'restore',
            input=(clone / 'business.sql').read_bytes(),
        )
        with ZipFile(clone / 'media.zip') as archive:
            archive.extractall(LOCAL / 'objects')
    elif phase == 'IMPORTING':
        mysql((SOURCE / 'schema.sql').read_text(encoding='utf8'))
        mysql((SOURCE / 'catalog.sql').read_text(encoding='utf8'))
    state.write_text(
        json.dumps({'phase': 'SCHEMA', 'clone': str(clone) if clone else None}),
        encoding='utf8',
    )
    configure_acceptance()
    if migrate_schema:
        import migrate

        migrate.main()
    env, passwords = secrets_config()
    sql = ''
    for a, pw in passwords.items():
        db = MODULES[a][3]
        sql += (
            "CREATE USER IF NOT EXISTS 'app_"
            + a
            + "'@'%' IDENTIFIED BY '"
            + pw
            + "';GRANT SELECT,INSERT,UPDATE,DELETE ON `"
            + db
            + "`.* TO 'app_"
            + a
            + "'@'%';"
        )
    mysql(sql)
    if not clone:
        import runpy

        runpy.run_path(str(ACC / 'seed_accounts.py'), run_name='__main__')
        mysql((SOURCE / 'demo.sql').read_text(encoding='utf8'))
        from browser_fixture import main as seed_courses

        seed_courses(demo=True)
    state.write_text(
        json.dumps({'phase': 'COMPLETE', 'clone': str(clone) if clone else None}),
        encoding='utf8',
    )
    print(
        'Business schemas initialized; runtime accounts have only own-schema DML privileges',
        flush=True,
    )


def configure_acceptance():
    import prepare as p

    p.LOCAL = LOCAL
    p.COMPOSE = COMPOSE
    p.RUNTIME = BASE
    p.local_secrets = lambda: dict(
        secrets_config()[0], ACCEPTANCE_MQ_USERNAME=rabbit_username(BASE)
    )
    return p


def build(package=True, group=None):
    requested_group = group
    # Linux bind mounts retain host ownership. Keep the container non-root while
    # allowing the developer to read backups of files created by the application.
    app_uid = os.getuid() if hasattr(os, 'getuid') and os.getuid() != 0 else 10001
    app_gid = os.getgid() if hasattr(os, 'getgid') and os.getgid() != 0 else 10001
    mvn = shutil.which('mvn') or 'mvn'
    # Profile switches must rebuild plain dependency jars, never reuse standalone BOOT-INF jars.
    from build_provenance import (
        clean_commit,
        packaged,
        require_package,
        digest,
        retain_previous_image,
        new_web_context,
    )

    commit = clean_commit(ROOT)
    if package:
        run([mvn, '-B', '-Pcompact', '-DskipTests', 'clean', 'package'], 'maven')
        packaged(
            ROOT,
            LOCAL,
            commit,
            'compact',
            {
                g: ROOT
                / (
                    'zxt-gateway/target/zxt-gateway.jar'
                    if g == 'gateway'
                    else 'zxt-compact/' + g + '/target/zxt-' + g + '-app.jar'
                )
                for g in list(GROUPS) + ['gateway']
            },
        )
    journal = require_package(LOCAL, commit, 'compact')
    from check_packaging import verify

    manifest = (
        json.loads((LOCAL / 'images.json').read_text(encoding='utf8'))
        if (LOCAL / 'images.json').exists()
        else {}
    )
    selected = [group] if group else list(GROUPS) + ['gateway']
    for group in selected:
        jar = ROOT / (
            'zxt-gateway/target/zxt-gateway.jar'
            if group == 'gateway'
            else 'zxt-compact/' + group + '/target/zxt-' + group + '-app.jar'
        )
        if digest(jar) != journal['jars'].get(group):
            raise RuntimeError('Packaged artifact changed after source binding')
        if group != 'gateway':
            verify(jar, GROUPS[group])
        folder = LOCAL / 'images' / group
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(jar, folder / 'app.jar')
        run(
            [
                shutil.which('javac') or 'javac',
                '-d',
                str(folder),
                str(ACC / 'docker/HealthProbe.java'),
            ],
            'health-compile',
        )
        heap = '384m' if group == 'gateway' else '768m'
        packages = (
            "tzdata 'zlib>=1.4-r0' 'sqlite-libs>=3.54.1-r0' 'libcrypto3>=3.5.9-r2' 'libssl3>=3.5.9-r2' "
            "'busybox>=1.37.0-r32' 'busybox-binsh>=1.37.0-r32' 'ssl_client>=1.37.0-r32' "
            "'openssl>=3.5.9-r2' 'gnutls>=3.8.14-r0' 'libfontenc>=1.1.10-r0' "
            "'libexpat>=2.11.0-r0'"
            + (' ffmpeg' if group == 'support' else '')
        )
        media_probe = 'RUN apk add --no-cache --upgrade ' + packages + '\n'
        (folder / 'Dockerfile').write_text(
            'FROM eclipse-temurin:21-jre-alpine@sha256:b6ea71e690a72ba240b3d1b5c477410014862f9ea2cc73ab40e41ff21b03ba1c\nENV TZ=Asia/Shanghai\nWORKDIR /app\n'
            + media_probe
            + 'RUN addgroup -g '
            + str(app_gid)
            + ' app && adduser -D -H -u '
            + str(app_uid)
            + ' -G app app && mkdir -p /app/logs/csp && chown -R app:app /app/logs\nCOPY app.jar /app/app.jar\nCOPY HealthProbe.class /app/health/HealthProbe.class\nUSER app\nENTRYPOINT ["java","-Xms96m","-Xmx'
            + heap
            + '","-XX:MaxDirectMemorySize=96m","-XX:ActiveProcessorCount=2","-jar","/app/app.jar"]\n',
            encoding='utf8',
        )
        retain_previous_image(group)
        image = 'zhixuetang-compact/' + group + ':local'
        run(
            [
                'docker',
                'build',
                '--pull=false',
                '--label',
                'org.opencontainers.image.revision=' + commit,
                '-t',
                image,
                str(folder),
            ],
            'image-' + group,
        )
        run(
            ['docker', 'tag', image, 'zhixuetang-release/' + group + ':' + commit],
            'tag-' + group,
        )
        manifest[group] = {
            'image': image,
            'jarSha256': hashlib.sha256(jar.read_bytes()).hexdigest(),
            'imageId': subprocess.check_output(
                ['docker', 'image', 'inspect', image, '--format', '{{.Id}}']
            )
            .decode()
            .strip(),
        }
        print('Built compact ' + group, flush=True)
    if not requested_group:
        run(
            [
                shutil.which('npm') or 'npm',
                '--prefix',
                str(ROOT / 'frontend'),
                'run',
                'build',
            ],
            'frontend',
        )
        for app in ['student', 'admin']:
            folder = new_web_context(LOCAL, app)
            shutil.copytree(ROOT / 'frontend/apps' / app / 'dist', folder / 'dist')
            shutil.copyfile(
                ACC / 'docker/nginx.conf.template', folder / 'nginx.conf.template'
            )
            shutil.copyfile(ACC / 'docker/Dockerfile.web', folder / 'Dockerfile')
            retain_previous_image(app)
            run(
                [
                    'docker',
                    'build',
                    '--pull=false',
                    '--label',
                    'org.opencontainers.image.revision=' + commit,
                    '-t',
                    'zhixuetang-compact/' + app + ':local',
                    str(folder),
                ],
                'image-' + app,
            )
            run(
                [
                    'docker',
                    'tag',
                    'zhixuetang-compact/' + app + ':local',
                    'zhixuetang-release/' + app + ':' + commit,
                ],
                'tag-' + app,
            )
            manifest[app] = {
                'image': 'zhixuetang-compact/' + app + ':local',
                'imageId': subprocess.check_output(
                    [
                        'docker',
                        'image',
                        'inspect',
                        'zhixuetang-compact/' + app + ':local',
                        '--format',
                        '{{.Id}}',
                    ]
                )
                .decode()
                .strip(),
            }
    (LOCAL / 'images.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    if clean_commit(ROOT) != commit:
        raise RuntimeError('Production source changed while building images')


def up(group=None):
    run(
        COMPOSE + ['up', '-d', '--wait'] + (['app-' + group] if group else []),
        'up-' + str(group),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        'action',
        choices=[
            'prepare',
            'init',
            'build',
            'up',
            'migrate',
            'migrate-runtime',
            'stop',
        ],
    )
    parser.add_argument('--skip-package', action='store_true')
    parser.add_argument('--clone', type=Path)
    parser.add_argument('--group', choices=list(GROUPS) + ['gateway'])
    parser.add_argument('--security-images', action='store_true', help='bind the locally built security images when preparing a fresh deployment')
    args = parser.parse_args()
    if args.security_images and args.action != 'prepare':
        parser.error('--security-images applies only to prepare')
    from maintenance import maintenance_lock

    with maintenance_lock(LOCAL):
        if args.action == 'prepare':
            if args.security_images:
                from security_images import binding_images

                prepare(binding_images())
            else:
                prepare()
        elif args.action == 'init':
            initialize(args.clone)
        elif args.action == 'build':
            build(not args.skip_package, args.group)
        elif args.action == 'migrate':
            configure_acceptance()
            import migrate

            migrate.main()
        elif args.action == 'migrate-runtime':
            from runtime_compose import verify_migration

            print(
                'Runtime configuration verified: '
                + str(verify_migration(BASE, PROJECT))
            )
        elif args.action == 'stop':
            run(COMPOSE + ['stop'], 'stop')
        else:
            up(args.group)


if __name__ == '__main__':
    main()
