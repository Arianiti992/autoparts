@echo off
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat (
    echo Po krijoj mjedisin virtual...
    py -m venv venv || python -m venv venv
)
call venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python manage.py migrate
echo.
echo Hape shfletuesin te: http://127.0.0.1:8000/
echo Admin: username  admin   fjalekalimi  Admin@2026
echo.
python manage.py runserver
pause
