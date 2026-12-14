@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv || goto failed
)
".venv\Scripts\python.exe" -c "import streamlit, requests, dotenv, pandas, sklearn, matplotlib" 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
)
".venv\Scripts\python.exe" -m streamlit run app.py --server.address localhost --browser.gatherUsageStats false
if errorlevel 1 goto failed
exit /b
:failed
echo Check Python 3, the py launcher and your internet connection.
pause
exit /b 1
