ARG LOCKED_BASE=scratch
FROM $LOCKED_BASE
RUN --mount=type=bind,source=rpms,target=/tmp/rpms,ro \
    set -eu; \
    for package in /tmp/rpms/*.rpm; do \
        rpm --checksig -v "$package" | grep -E 'Signature.*: OK'; \
    done; \
    rpm -Uv /tmp/rpms/*.rpm; \
    for package in rpm rpm-libs; do \
        test "$(rpm -q --qf '%{VERSION}-%{RELEASE}' "$package")" = '4.16.1.3-45.el9_9'; \
    done; \
    test "$(rpm -q --qf '%{VERSION}-%{RELEASE}' glib2)" = '2.68.4-29.el9_9.2'; \
    for package in openssl openssl-libs; do \
        test "$(rpm -q --qf '%{EPOCH}:%{VERSION}-%{RELEASE}' "$package")" = '1:3.5.10-1.0.1.el9_9'; \
    done; \
    test "$(rpm -q --qf '%{VERSION}-%{RELEASE}' libzstd)" = '1.5.5-1.el9_9.1'; \
    test "$(rpm -q --qf '%{VERSION}-%{RELEASE}' zstd)" = '1.5.5-1.el9_9.1'
COPY --chmod=0755 gosu /usr/local/bin/gosu
RUN --mount=type=bind,source=wheels,target=/tmp/wheels,ro \
    set -eu; \
    site=/usr/lib/mysqlsh/lib/python3.13/site-packages; \
    cd "$site"; \
    rm -rf -- certifi certifi-2026.2.25.dist-info \
        urllib3 urllib3-2.6.3.dist-info \
        cryptography cryptography-46.0.5.dist-info \
        OpenSSL pyopenssl-25.3.0.dist-info oci oci-2.168.2.dist-info; \
    export LD_LIBRARY_PATH=/usr/lib/mysqlsh/lib; \
    /usr/lib/mysqlsh/bin/python3.13 -m pip --disable-pip-version-check install \
        --no-cache-dir --no-compile --no-index --no-deps --require-hashes \
        --find-links /tmp/wheels --target "$site" -r /tmp/wheels/requirements.txt; \
    /usr/lib/mysqlsh/bin/python3.13 -m pip check; \
    gosu --version; \
    test "$(gosu mysql id -un)" = mysql
