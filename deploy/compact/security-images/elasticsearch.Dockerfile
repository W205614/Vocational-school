ARG LOCKED_BASE=scratch
FROM $LOCKED_BASE
USER 0:0
RUN --mount=type=bind,source=rpms,target=/tmp/rpms,ro \
    set -eu; \
    for package in /tmp/rpms/*.rpm; do \
        rpm --checksig -v "$package" | grep -E 'Signature.*: OK'; \
    done; \
    rpm -Uv /tmp/rpms/*.rpm; \
    test "$(rpm -q --qf '%{VERSION}-%{RELEASE}' libzstd)" = '1.5.5-1.el9_9.1'; \
    test "$(rpm -q --qf '%{EPOCH}:%{VERSION}-%{RELEASE}' openssl-libs)" = '1:3.5.10-1.el9_9'
USER 1000:0
