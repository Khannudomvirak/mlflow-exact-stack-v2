@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   Lakehouse  -  Modern stack (Trino, Superset, Airflow, Streamlit)
echo ============================================================

docker info >nul 2>&1
if not errorlevel 1 goto docker_ready

set "DOCKER_EXE=%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
if not exist "%DOCKER_EXE%" set "DOCKER_EXE=%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
if not exist "%DOCKER_EXE%" (
  echo Start Docker Desktop, wait for the engine, then run this file again.
  pause
  exit /b 1
)

echo [1/6] Starting Docker Desktop...
start "" "%DOCKER_EXE%"
for /l %%i in (1,1,90) do (
  timeout /t 2 /nobreak >nul
  docker info >nul 2>&1 && goto docker_ready
)
echo Docker Desktop did not become ready in time.
pause
exit /b 1

:docker_ready
echo [2/6] Starting MinIO, Nessie, MLflow, Spark, Trino, Postgres, Superset, Airflow and Streamlit...
docker compose --profile modern up -d --build
if errorlevel 1 goto fail

echo [3/6] Waiting for the four new UIs...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$urls=@('http://localhost:8080/v1/info','http://localhost:8088/health','http://localhost:8085/health','http://localhost:8501/_stcore/health'); foreach($u in $urls){$ok=$false; for($i=0;$i -lt 90;$i++){try{$r=Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 $u; if($r.StatusCode -eq 200){$ok=$true;break}}catch{}; Start-Sleep -Seconds 2}; if(-not $ok){Write-Host ('Timed out waiting for ' + $u); exit 1}}; Write-Host 'Trino, Superset, Airflow and Streamlit are up.'"
if errorlevel 1 goto fail

echo [4/6] Loading the lakehouse if it is empty...
docker compose --profile modern exec -T trino trino --execute "SELECT 1 FROM iceberg.lakehouse.churn_features LIMIT 1" >nul 2>&1
if not errorlevel 1 goto lakehouse_ready
echo   No iceberg.lakehouse.churn_features yet, running the Spark ingest job...
docker compose --profile modern exec -T spark spark-submit --master "local[2]" /workspace/jobs/ingest.py
if errorlevel 1 goto fail
:lakehouse_ready

echo [5/6] Seeding the Superset dashboard if it is not there yet...
docker compose --profile modern up -d superset-bootstrap
if errorlevel 1 goto fail

echo [6/6] Opening the UIs...
start "" http://localhost:8088/superset/dashboard/1/
start "" http://localhost:8501/
start "" http://localhost:8085/
start "" http://localhost:5000/

echo.
echo Superset  http://localhost:8088   admin / admin
echo Airflow   http://localhost:8085   admin / admin
echo Streamlit http://localhost:8501
echo Trino     http://localhost:8080   trino CLI inside the container
echo.
echo The DAG runs hourly; run it once now with:
echo   docker compose --profile modern exec airflow airflow dags test churn_marts
echo.
pause
exit /b 0

:fail
echo Something failed. Check: docker compose --profile modern ps
pause
exit /b 1
