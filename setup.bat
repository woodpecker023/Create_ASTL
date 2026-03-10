@echo off
echo Setting up ASIN Search Term Ledger Tool...
echo.

REM Create virtual environment
echo Creating virtual environment...
python -m venv venv

REM Activate virtual environment
call venv\Scripts\activate.bat

REM Install requirements
echo Installing dependencies...
pip install -r requirements.txt

echo.
echo ============================================
echo Setup complete!
echo ============================================
echo.
echo Next steps:
echo 1. Place your Google Service Account JSON file in this folder and rename it to 'credentials.json'
echo 2. Edit the .env file with your UiPath Orchestrator settings
echo 3. Run 'run.bat' to start the application
echo.
pause
