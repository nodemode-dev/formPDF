@echo off
setlocal
cd /d "%~dp0.."
if not defined FORMPDF_PORT set "FORMPDF_PORT=8198"
if not defined FORMPDF_WINDOW_URL set "FORMPDF_WINDOW_URL=http://localhost:5198"
start "formpdf backend" cmd /k "cd /d %cd%\backend && boot_backend.bat"
start "formpdf frontend" cmd /k "cd /d %cd%\frontend && boot_frontend.bat"
echo [formpdf] open the window at the address the backend window prints (formpdf window: open ...); backend http://127.0.0.1:%FORMPDF_PORT%
