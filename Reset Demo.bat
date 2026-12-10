@echo off
setlocal
cd /d "%~dp0"
echo This removes the MinIO data, the Nessie catalog, the MLflow database,
echo the Postgres analytics marts, the Airflow metadata and all Vault state.
choice /C YN /M "Continue with a full reset"
if errorlevel 2 exit /b 0
docker compose --profile modern down -v --remove-orphans
echo.
echo Reset complete. Modern Demo.bat will build a fresh lakehouse.
pause
