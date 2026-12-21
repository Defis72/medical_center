@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat (
    echo Run start_windows.bat first to create the environment.
    pause
    exit /b 1
)
call venv\Scripts\activate.bat
pip install -r requirements.txt --quiet

echo.
echo ===== Lab 2: unit + integration + scenario tests with coverage =====
python -m pytest tests --cov --cov-report=term-missing --cov-report=html
echo.
echo HTML coverage report: htmlcov\index.html
echo Known defects only:   python -m pytest tests -m defect -rx
pause
