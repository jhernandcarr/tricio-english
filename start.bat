@echo off
REM Arranca C1 Speaking Trainer en Windows con un solo comando.
setlocal
cd /d "%~dp0"

REM 1) Intenta el py launcher con versiones >=3.10
for %%V in (3.12 3.11 3.10) do (
  py -%%V -c "import sys" 1>nul 2>nul
  if not errorlevel 1 (
    py -%%V run.py %*
    goto :eof
  )
)

REM 2) Intenta python.exe del PATH si es >=3.10
python -c "import sys;exit(0 if sys.version_info>=(3,10) else 1)" 1>nul 2>nul
if not errorlevel 1 (
  python run.py %*
  goto :eof
)

echo ERROR: necesito Python ^>= 3.10. Instalalo desde https://www.python.org/ y vuelve a probar.
exit /b 1
