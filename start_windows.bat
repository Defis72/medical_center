@echo off
setlocal
cd /d "%~dp0"

rem --- find the project root (folder with manage.py)
if not exist manage.py (
    if exist medical_center\manage.py (
        cd medical_center
    ) else (
        echo ERROR: manage.py not found. Put this file next to manage.py
        goto :fail
    )
)

rem --- find Python
set PYCMD=
py -3 --version >nul 2>&1 && set PYCMD=py -3
if not defined PYCMD (
    python --version >nul 2>&1 && set PYCMD=python
)
if not defined PYCMD (
    echo ERROR: Python is not installed. Install Python 3.12 from https://www.python.org/downloads/
    echo        and tick "Add Python to PATH" during installation.
    goto :fail
)
echo Using: %PYCMD%
%PYCMD% --version

rem --- virtual environment
if not exist venv\Scripts\activate.bat (
    echo Creating virtual environment...
    %PYCMD% -m venv venv
    if errorlevel 1 goto :fail
)
call venv\Scripts\activate.bat

echo Installing dependencies...
python -m pip install --upgrade pip --quiet
pip install -r requirements.txt
if errorlevel 1 goto :fail

if not exist .env copy .env.example .env >nul

echo Applying migrations...
python manage.py migrate
if errorlevel 1 goto :fail

echo Loading demo data...
python manage.py load_data
if errorlevel 1 goto :fail

set DJANGO_SUPERUSER_USERNAME=admin
set DJANGO_SUPERUSER_PASSWORD=admin123
set DJANGO_SUPERUSER_EMAIL=admin@example.com
python manage.py createsuperuser --no-input >nul 2>&1

echo.
echo ===============================================
echo  Site:   http://127.0.0.1:8000
echo  Admin:  http://127.0.0.1:8000/admin
echo  Login:  admin   Password: admin123
echo  Stop the server with Ctrl+C
echo ===============================================
python manage.py runserver
goto :end

:fail
echo.
echo Something went wrong - see the messages above.

:end
pause
