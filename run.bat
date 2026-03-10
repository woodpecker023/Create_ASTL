@echo off
echo Starting ASIN Search Term Ledger Tool...
echo.

REM Check if virtual environment exists
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
call venv\Scripts\activate.bat

REM Install requirements
echo Installing dependencies...
pip install -r requirements.txt -q

REM Run the application
echo.
echo Starting server at http://localhost:5000
echo Press Ctrl+C to stop the server
echo.
python app.py
