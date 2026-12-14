ARG LOCKED_BASE=scratch
FROM $LOCKED_BASE
USER 0:0
RUN --mount=type=bind,source=apks,target=/tmp/apks,ro \
    apk add --no-network --no-cache /tmp/apks/*.apk
USER 472
