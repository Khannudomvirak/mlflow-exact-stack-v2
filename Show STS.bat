@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   Service to service  -  a temporary credential, on screen
echo ============================================================
echo.

docker info >nul 2>&1
if errorlevel 1 (
  echo Docker is not running. Start Docker Desktop, or run Modern Demo.bat first.
  echo.
  pause
  exit /b 1
)

docker compose ps --services --status running | findstr minio >nul 2>&1
if errorlevel 1 (
  echo MinIO is not running. Run Modern Demo.bat first, then this file.
  echo.
  pause
  exit /b 1
)

echo   A service proves who it is, is handed a credential that expires,
echo   and that credential still reaches only that service's bucket.
echo   Everything below is read-only: it lists, it does not change data.
echo.

docker compose run --rm --no-deps --entrypoint sh minio-provision /temp-creds-demo.sh
if errorlevel 1 (
  echo.
  echo   The demo failed. Check the stack with: docker compose ps
  echo   Details: see README.md, section "Vault: each service logs in as itself".
  echo.
  pause
  exit /b 1
)

echo.
echo   Say: Vault gave the service its identity; MinIO exchanged that identity
echo   for a key with a deadline; the key never exceeds the parent's permissions.
echo.
echo   The same credential is visible until it is revoked or expires:
echo     docker compose run --rm --no-deps --entrypoint sh minio-provision -c "mc admin user svcacct ls local nessie-svc"
echo.
pause
exit /b 0
