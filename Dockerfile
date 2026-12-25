FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PACKSPHERE_HOST=0.0.0.0 PACKSPHERE_STORAGE_ROOT=/var/lib/packsphere PACKSPHERE_DATABASE_URL=sqlite:////var/lib/packsphere/app.db
WORKDIR /opt/packsphere
COPY pyproject.toml VERSION REVISION BUILD_INFO RELEASE_CHANNEL LICENSE ./
COPY packsphere ./packsphere
COPY migrations ./migrations
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client rsync openssh-client gnupg apt-utils dpkg-dev rpm createrepo-c && rm -rf /var/lib/apt/lists/* && python -m pip install --no-cache-dir --upgrade "pip>=26.3.1,<27" && python -m pip install --no-cache-dir ".[s3,sftp]" && python -m pip check && groupadd -g 10001 packsphere && useradd -u 10001 -g 10001 -d /var/lib/packsphere packsphere && mkdir -p /var/lib/packsphere && chown 10001:10001 /var/lib/packsphere
USER 10001:10001
EXPOSE 8000
CMD ["packsphere"]
