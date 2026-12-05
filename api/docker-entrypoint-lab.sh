#!/bin/sh
# Ensure the bind-mounted uploads directory is writable by Apache (www-data).
# The host directory is often owned by the developer (uid 1000), so a fresh
# `docker compose up` would otherwise make /lab/captures fail with upload_failed.
set -e
if [ -d /var/www/html/uploads ]; then
  # Only the directories need to be writable; do not touch the mode of the
  # tracked demo images (that would show up as a git diff on every restart).
  mkdir -p /var/www/html/uploads/lab
  chmod 0777 /var/www/html/uploads /var/www/html/uploads/lab 2>/dev/null || true
fi
exec docker-php-entrypoint "$@"
