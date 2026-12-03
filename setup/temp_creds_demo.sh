#!/bin/sh
# Service-to-service authentication, shown end to end.
#
# A service never holds a permanent password. It proves who it is, is handed a
# short-lived credential that expires, and that credential still carries only
# its own permissions - so it cannot reach another service's bucket.
#
# Run it on a live stack (read-only towards your data, it only lists):
#   docker compose run --rm --no-deps --entrypoint sh minio-provision /temp-creds-demo.sh
#
# The credential expires 15 minutes from now; override with e.g. TTL="2 minutes".
set -eu

: "${MINIO_ROOT_USER:?MINIO_ROOT_USER must be set}"
: "${MINIO_ROOT_PASSWORD:?MINIO_ROOT_PASSWORD must be set}"

ENDPOINT="${MINIO_ENDPOINT:-http://minio:9000}"
SEED_DIR="${SEED_DIR:-/s3seed}"
TTL="${TTL:-15 minutes}"

export MC_CONFIG_DIR=/tmp/.mc
mkdir -p "$MC_CONFIG_DIR"

mc alias set local "$ENDPOINT" "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null

echo "service-auth: waiting for $ENDPOINT"
i=0
until mc ready local >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -gt 60 ]; then
    echo "service-auth: MinIO did not become ready" >&2
    exit 1
  fi
  sleep 2
done

# The nessie identity is the same key Vault handed it through its AppRole.
. "$SEED_DIR/nessie.env"

echo
echo "1. the service has its own identity, not the shared root account"
mc alias set nessie "$ENDPOINT" "$ACCESS_KEY" "$SECRET_KEY" >/dev/null
echo "   buckets this identity can see:"
mc ls nessie

echo
echo "2. it is exchanged for a credential that expires in $TTL"
EXPIRY=$(date -u -d "+$TTL" +%Y-%m-%dT%H:%M:%SZ)
json=$(mc --json admin user svcacct add local "$ACCESS_KEY" --expiry "$EXPIRY")
TMP_AK=${json#*\"accessKey\":\"}
TMP_AK=${TMP_AK%%\"*}
TMP_SK=${json#*\"secretKey\":\"}
TMP_SK=${TMP_SK%%\"*}
EXPIRES=${json#*\"expiration\":\"}
EXPIRES=${EXPIRES%%\"*}
if [ -z "$TMP_AK" ] || [ -z "$TMP_SK" ]; then
  echo "   could not issue a temporary credential:" >&2
  echo "   $json" >&2
  exit 1
fi
echo "   temporary access key: $TMP_AK"
echo "   expires at: $EXPIRES"

echo
echo "3. the temporary credential still reaches its own bucket"
mc alias set temp "$ENDPOINT" "$TMP_AK" "$TMP_SK" >/dev/null
mc ls temp/warehouse

echo
echo "4. and is still refused on the other service's bucket"
if mc ls temp/mlflow >/dev/null 2>&1; then
  echo "   UNEXPECTED: the temporary credential could read mlflow" >&2
  exit 1
fi
echo "   mlflow -> AccessDenied, as intended"

echo
echo "5. the root account was used only to issue and revoke the credential"

# Leave nothing behind; the credential would expire on its own anyway.
mc admin user svcacct rm local "$TMP_AK" >/dev/null 2>&1 || true
echo
echo "service-auth: issued, scoped, denied elsewhere, revoked"
