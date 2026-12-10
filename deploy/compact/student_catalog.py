"""Check the student site's anonymous catalog through its actual web origin."""

import time

import requests


def await_catalog(origin, expected, timeout=120):
    deadline = time.monotonic() + timeout
    with requests.Session() as student:
        while True:
            try:
                params = {'pageSize': 100}
                if expected:
                    params['keyword'] = expected[1]
                response = student.get(
                    origin + '/api/v2/public/courses', params=params, timeout=3
                )
                response.raise_for_status()
                catalog = response.json()
                if catalog.get('code') != 200:
                    raise ValueError('catalog application response failed')
                rows = catalog['data']['list']
                if not isinstance(rows, list):
                    raise ValueError('catalog response has no list')
                if not expected:
                    if not rows:
                        return
                    reason = 'catalog contains entries with no published courses in the database'
                elif any(str(row.get('id')) == expected[0] for row in rows):
                    response = student.get(
                        origin + '/api/v2/public/courses/' + expected[0], timeout=3
                    )
                    response.raise_for_status()
                    detail = response.json()
                    if detail.get('code') == 200 and str(detail['data']['id']) == expected[0]:
                        return
                    reason = 'published course detail did not match the catalog entry'
                else:
                    reason = 'published course is missing from the catalog'
            except requests.HTTPError as error:
                reason = 'student endpoint returned HTTP ' + str(error.response.status_code)
            except (requests.RequestException, ValueError, KeyError, AttributeError, TypeError) as error:
                reason = 'student catalog check failed (' + type(error).__name__ + ')'
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError('Student catalog did not become ready: ' + reason)
            time.sleep(min(1, remaining))


def check_runtime():
    from setup import LOCAL, OFFSET, mysql
    from web_transport import web_origin

    row = mysql(
        "SELECT id, HEX(name) FROM tj_course.course "
        "WHERE status IN (2,4) AND deleted=0 ORDER BY id LIMIT 1"
    )
    if row:
        course_id, name_hex = row.split('\t')
        expected = (course_id, bytes.fromhex(name_hex).decode('utf8'))
    else:
        expected = None
    await_catalog(web_origin(LOCAL, 24500 + OFFSET), expected)
    print('Student catalog ready' if expected else 'Student catalog ready (no published courses)')


if __name__ == '__main__':
    check_runtime()
