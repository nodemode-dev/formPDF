@echo off
setlocal
cd /d "%~dp0"
set "PY="
py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul && set "PY=python"
if not defined PY ( echo [formpdf] Python 3.12 or newer is required & exit /b 1 )
if not exist venv ( %PY% -m venv venv || exit /b 1 )
if not exist venv\Scripts\activate.bat ( echo [formpdf] backend venv is incomplete, delete backend\venv and run the install again & exit /b 1 )
call venv\Scripts\activate.bat
python -m pip install --upgrade pip || exit /b 1
pip install -r requirements.txt || exit /b 1
if not "%FORMPDF_NO_OCR%"=="1" pip install -r requirements_ocr.txt || echo [formpdf] Text recognition (OCR) could not be installed; everything else works. Run formpdf.bat install again to retry.
python ..\setup\formtranslate.py || ( if defined FORMCOMPILER_VERSION exit /b 1 )
python ..\setup\formtranslate.py --check || echo [formpdf] The translation library could not be installed; everything but translation works. Run formpdf.bat install again to retry.
if not "%FORMPDF_NO_MACHINE_TRANSLATION%"=="1" pip install -r requirements_translate.txt || echo [formpdf] Machine translation could not be installed; everything else works. Run formpdf.bat install again to retry.
