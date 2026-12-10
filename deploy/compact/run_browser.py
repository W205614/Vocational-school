import os, sys, subprocess, shutil, json, re
from setup import ROOT, LOCAL, OFFSET, SOURCE, configure_acceptance, ACC
from web_transport import web_origin
from student_catalog import check_runtime

engine = os.environ.get('ZXT_BROWSER_ENGINE', 'chromium')
if engine not in ('chromium', 'firefox', 'webkit'):
    raise ValueError('ZXT_BROWSER_ENGINE must be chromium, firefox or webkit')
suffix = '' if engine == 'chromium' else '-' + engine
# Every run uses fresh explicit fixtures, so failed runs do not contaminate later attempts.
configure_acceptance()
__import__('runpy').run_path(str(ACC / 'browser_fixture.py'), run_name='__main__')
if (
    os.environ.get('ZXT_MOTIVATION_FIXTURE') == '1'
    or os.environ.get('GITHUB_ACTIONS') == 'true'
):
    # Advanced historical/replay data belongs only to explicit clones and ephemeral CI.
    os.environ['ZXT_MOTIVATION_FIXTURE'] = '1'
    __import__('runpy').run_path(
        str(SOURCE / 'motivation_fixture.py'), run_name='__main__'
    )
subprocess.run([sys.executable, str(SOURCE / 'rebuild_search.py')], check=True)
check_runtime()
os.environ.update(
    ACCEPTANCE_CONTAINER_UI='1',
    ZXT_UI_RUNTIME_HOME=str(LOCAL),
    ZXT_STUDENT_URL=web_origin(LOCAL, 24500 + OFFSET),
    ZXT_ADMIN_URL=web_origin(LOCAL, 24501 + OFFSET),
    ZXT_PYTHON=sys.executable,
    ZXT_MEDIA_FIXTURE_SCRIPT=str(SOURCE / 'attach_browser_media.py'),
)
command = [
    shutil.which('npm') or 'npm',
    '--prefix',
    str(ROOT / 'frontend'),
    'run',
    'test:e2e',
]
if os.environ.get('ZXT_BROWSER_GREP'):
    command += ['--', '--grep', os.environ['ZXT_BROWSER_GREP']]
with (LOCAL / ('browser' + suffix + '.log')).open('wb') as out:
    r = subprocess.run(command, env=os.environ, stdout=out, stderr=subprocess.STDOUT)
text = (LOCAL / ('browser' + suffix + '.log')).read_text(
    encoding='utf8', errors='replace'
)
counts = {
    key: int(match.group(1)) if (match := re.search(r'(\d+) ' + key, text)) else 0
    for key in ['passed', 'failed', 'skipped']
}
passed = (
    r.returncode == 0
    and counts['passed'] > 0
    and (engine == 'chromium' or counts['skipped'] == 0)
)
(LOCAL / ('browser-result' + suffix + '.json')).write_text(
    json.dumps(
        {
            'status': 'PASSED' if passed else 'FAILED',
            'engine': engine,
            'selection': os.environ.get('ZXT_BROWSER_GREP')
            or ('ALL' if engine == 'chromium' else 'CROSS_BROWSER_CORE'),
            **counts,
        },
        indent=2,
    ),
    encoding='utf8',
)
print('Compact browser regression (' + engine + '):', counts)
raise SystemExit(r.returncode or (0 if passed else 1))
