@echo off
setlocal
cd /d "%~dp0.."
set "ROOT=%cd%"
if not exist backend\venv\Scripts\activate.bat ( echo [formpdf] backend venv missing, run formpdf.bat install & exit /b 1 )
call backend\venv\Scripts\activate.bat
python -c "import PyInstaller" >nul 2>nul || ( echo [formpdf] PyInstaller missing, run formpdf.bat install-desktop & exit /b 1 )
set "TRIPLE="
if defined FORMPDF_TARGET ( set "TRIPLE=%FORMPDF_TARGET%" ) else ( for /f "tokens=2" %%t in ('rustc -vV 2^>nul ^| findstr /b "host:"') do set "TRIPLE=%%t" )
if not defined TRIPLE ( echo [formpdf] rustc not found, install Rust or set FORMPDF_TARGET & exit /b 1 )
if not exist frontend\dist\index.html ( call setup\build_frontend.bat || exit /b 1 )
set "FONTS="
if exist "%ROOT%\backend\app\fonts" set FONTS=--add-data "%ROOT%\backend\app\fonts;fonts"
if exist "%ROOT%\backend\app\dict" set FONTS=%FONTS% --add-data "%ROOT%\backend\app\dict;dict"
set "FONTS=%FONTS% --hidden-import ptyprocess --collect-submodules keyring"
python -c "import winpty" >nul 2>nul && set FONTS=%FONTS% --hidden-import winpty
if not "%FORMPDF_ENGINE_WINDOWED%"=="0" set FONTS=%FONTS% --noconsole
python -c "import rapidocr, onnxruntime" >nul 2>nul && set FONTS=%FONTS% --collect-all rapidocr --collect-all onnxruntime --collect-all shapely --collect-all pyclipper
python "%ROOT%\setup\formtranslate.py" || ( if defined FORMCOMPILER_VERSION exit /b 1 )
if exist "%ROOT%\backend\vendor\formtranslate" set "PYTHONPATH=%ROOT%\backend\vendor;%PYTHONPATH%"
if exist "%ROOT%\backend\vendor\formtranslate" set FONTS=%FONTS% --paths "%ROOT%\backend\vendor" --collect-all formtranslate
python "%ROOT%\setup\check_engine_libraries.py" || ( echo [formpdf] machine translation needs the engine without Intel's libraries, run formpdf.bat install-desktop with Python 3.12 & exit /b 1 )
python -c "import ctranslate2, sentencepiece" >nul 2>nul && set FONTS=%FONTS% --collect-all ctranslate2 --collect-all sentencepiece
python -c "import uharfbuzz" >nul 2>nul && set FONTS=%FONTS% --collect-all uharfbuzz
cd backend
if exist build\pyinstaller rmdir /s /q build\pyinstaller
if exist dist-engine rmdir /s /q dist-engine
pyinstaller --noconfirm --clean --onedir --contents-directory formpdf-engine-files --add-data "%ROOT%\setup\mcp_stdio.py;." --name formpdf-engine --distpath dist-engine --workpath build\pyinstaller --specpath build\pyinstaller --add-data "%ROOT%\frontend\dist;frontend_dist" --add-data "%ROOT%\THIRD-PARTY-NOTICES.txt;." --collect-submodules app --collect-submodules uvicorn --collect-submodules fontTools --collect-all pptx --collect-all pdfplumber --hidden-import pypdfium2 --collect-all pyhanko --collect-all pyhanko_certvalidator %FONTS% "%ROOT%\backend\formpdf_engine.py" || exit /b 1
if not exist "%ROOT%\src-tauri\binaries" mkdir "%ROOT%\src-tauri\binaries"
dist-engine\formpdf-engine\formpdf-engine.exe --selfcheck || exit /b 1
if exist "%ROOT%\src-tauri\binaries\formpdf-engine-files" rmdir /s /q "%ROOT%\src-tauri\binaries\formpdf-engine-files"
xcopy /e /i /q /y dist-engine\formpdf-engine\formpdf-engine-files "%ROOT%\src-tauri\binaries\formpdf-engine-files" >nul || exit /b 1
copy /y dist-engine\formpdf-engine\formpdf-engine.exe "%ROOT%\src-tauri\binaries\formpdf-engine-%TRIPLE%.exe" >nul || exit /b 1
echo [formpdf] sidecar ready: %ROOT%\src-tauri\binaries\formpdf-engine-%TRIPLE%.exe
