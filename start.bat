@echo off
echo =========================================
echo       Intelligent Interview Assistant
echo             Quick Start Script
echo =========================================

echo.
echo [1/4] Starting Docker services...
docker compose up -d

echo.
echo [2/4] Configuring backend...
cd backend

echo   - Installing backend dependencies (Global)...
C:\Users\Administrator\AppData\Local\Programs\Python\Python311\python.exe -m pip install -r requirements.txt -q

echo   - Running database migrations...
C:\Users\Administrator\AppData\Local\Programs\Python\Python311\python.exe -m alembic upgrade head

echo   - Cleaning up old backend processes...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do taskkill /F /PID %%a >nul 2>&1

echo   - Starting backend service in new window...
start "Backend Service - Port 8000" cmd /k "C:\Users\Administrator\AppData\Local\Programs\Python\Python311\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
cd ..

echo.
echo [3/4] Configuring frontend...
cd frontend
if not exist node_modules (
    echo   - Installing frontend dependencies...
    call npm install
)

echo   - Cleaning up old frontend processes...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :5173 ^| findstr LISTENING') do taskkill /F /PID %%a >nul 2>&1

echo   - Starting frontend service in new window...
start "Frontend Service - Vite" cmd /k npm run dev
cd ..

echo.
echo =========================================
echo All services have been dispatched!
echo Please keep the two new windows running.
echo.
echo Access URLs:
echo - Frontend: http://localhost:5173
echo - Backend API: http://localhost:8000/docs
echo =========================================
pause
