FROM python:3.12-slim

RUN groupadd --gid 10001 loai \
    && useradd --create-home --uid 10001 --gid 10001 loai \
    && mkdir -p /var/lib/loai \
    && chown 10001:10001 /var/lib/loai

WORKDIR /workspace
USER 10001:10001
ENTRYPOINT ["python"]
