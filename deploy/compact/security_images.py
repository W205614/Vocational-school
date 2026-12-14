"""Build compact infrastructure security images from locked upstream inputs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen


RECIPES = Path(__file__).resolve().with_name('security-images')
LOCK_FILE = RECIPES / 'inputs.json'
LOCK = json.loads(LOCK_FILE.read_text(encoding='utf8'))
SERVICES = ('mysql', 'elasticsearch', 'grafana')
INPUT_LABEL = 'io.zhixuetang.infra.inputs'


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def recipe_digest(service):
    return hashlib.sha256(
        LOCK_FILE.read_text(encoding='utf8').encode()
        + (RECIPES / (service + '.Dockerfile')).read_text(encoding='utf8').encode()
    ).hexdigest()


def inspect(reference):
    result = subprocess.run(
        ['docker', 'image', 'inspect', reference], capture_output=True, check=False
    )
    if result.returncode:
        return None
    return json.loads(result.stdout)[0]


def binding_images():
    images = {}
    for service in SERVICES:
        name = LOCK[service]['image']
        info = inspect(name)
        if info is None or (info['Config'].get('Labels') or {}).get(INPUT_LABEL) != recipe_digest(service):
            raise RuntimeError('Build the locked images with security_images.py first: ' + name)
        images[service] = info['Id']
    return images


def download(record, directory):
    target = directory / record['file']
    with urlopen(record['url'], timeout=60) as source, target.open('wb') as output:
        shutil.copyfileobj(source, output)
    if digest(target) != record['sha256']:
        raise RuntimeError('Download checksum mismatch: ' + target.name)


def build_gosu(directory):
    gosu = LOCK['gosu']
    source = directory / 'source'
    subprocess.run(
        ['git', 'clone', '--quiet', '--depth', '1', '--branch', gosu['tag'], gosu['repository'], str(source)],
        check=True,
    )
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip()
    if revision != gosu['commit']:
        raise RuntimeError('gosu source commit differs from the lock')
    environment = os.environ | {
        'GOTOOLCHAIN': gosu['toolchain'],
        'GOPROXY': 'https://proxy.golang.org',
        'GOSUMDB': 'sum.golang.org',
        'GOFLAGS': '',
        'GOOS': 'linux',
        'GOARCH': 'amd64',
        'GOAMD64': 'v1',
        'CGO_ENABLED': '0',
    }
    subprocess.run(['go', 'mod', 'verify'], cwd=source, env=environment, check=True)
    binary = directory / 'gosu'
    subprocess.run(
        ['go', 'build', '-trimpath', '-ldflags', '-s -w', '-o', str(binary), '.'],
        cwd=source, env=environment, check=True,
    )
    if digest(binary) != gosu['sha256']:
        raise RuntimeError('Rebuilt gosu differs from the verified Linux binary')


def download_wheels(wheels, packages):
    pinned = wheels / 'requirements.txt'
    locked_urls = wheels.parent / 'downloads.txt'
    pinned.write_text(''.join(
        f"{item['name']}=={item['version']} --hash=sha256:{item['sha256']}\n"
        for item in packages
    ), encoding='utf8')
    locked_urls.write_text(''.join(
        f"{item['name']} @ {item['url']} --hash=sha256:{item['sha256']}\n"
        for item in packages
    ), encoding='utf8')
    subprocess.run([
        sys.executable, '-m', 'pip', '--disable-pip-version-check', 'download',
        '--no-deps', '--require-hashes', '--only-binary', ':all:',
        '--python-version', '3.13', '--implementation', 'cp', '--abi', 'cp313',
        '--platform', 'manylinux_2_34_x86_64', '--platform', 'manylinux_2_28_x86_64',
        '--platform', 'manylinux2014_x86_64', '--timeout', '40', '--retries', '3',
        '--dest', str(wheels), '-r', str(locked_urls),
    ], check=True)


def locked_base(service):
    reference = LOCK[service]['base']
    digest_value = reference.split('@')[1]
    image = inspect(reference) or inspect(digest_value)
    if image is None:
        subprocess.run(['docker', 'pull', '--platform', LOCK['platform'], reference], check=True)
        image = inspect(reference)
    if not image or (
        image['Id'] != digest_value and reference not in (image.get('RepoDigests') or ())
    ):
        raise RuntimeError('Cannot resolve the locked base: ' + reference)
    if '/'.join((image['Os'], image['Architecture'])) != LOCK['platform']:
        raise RuntimeError('Unexpected base platform for ' + service)
    alias = 'zhixuetang-compact-infra/base-' + service + ':' + digest_value.split(':')[1]
    subprocess.run(['docker', 'image', 'tag', image['Id'], alias], check=True)
    return alias


def build(service, no_cache):
    spec = LOCK[service]
    with TemporaryDirectory(prefix='zxt-security-') as temporary:
        directory = Path(temporary).resolve()
        package_type = 'apks' if service == 'grafana' else 'rpms'
        packages = directory / package_type
        packages.mkdir()
        if service == 'mysql':
            wheels = directory / 'wheels'
            wheels.mkdir()
            build_gosu(directory)
            download_wheels(wheels, spec['wheels'])
            (directory / '.dockerignore').write_text('source/\ndownloads.txt\n', encoding='utf8')
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda package: download(package, packages), spec[package_type]))
        command = ['docker', 'build', '--platform', LOCK['platform'], '--network', 'none']
        if no_cache:
            command.append('--no-cache')
        subprocess.run(command + [
            '--build-arg', 'LOCKED_BASE=' + locked_base(service),
            '--label', INPUT_LABEL + '=' + recipe_digest(service),
            '-f', str(RECIPES / (service + '.Dockerfile')),
            '-t', spec['image'], str(directory),
        ], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-cache', action='store_true', help='rebuild Docker layers during verification')
    args = parser.parse_args()
    for service in SERVICES:
        build(service, args.no_cache)
    for service, image in binding_images().items():
        print(f'{service} {image}')


if __name__ == '__main__':
    main()
