# Arranca C1 Speaking Trainer en Windows (PowerShell) con un solo comando.
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Test-PyVersion($cmd, $args) {
  try {
    & $cmd @args -c "import sys;exit(0 if sys.version_info>=(3,10) else 1)" 1>$null 2>$null
    return $LASTEXITCODE -eq 0
  } catch { return $false }
}

# 1) py launcher con versiones >=3.10
foreach ($v in @("3.12", "3.11", "3.10")) {
  if (Test-PyVersion "py" @("-$v")) {
    & py "-$v" "$PSScriptRoot\run.py" @args
    exit $LASTEXITCODE
  }
}

# 2) python.exe del PATH
if (Test-PyVersion "python" @()) {
  & python "$PSScriptRoot\run.py" @args
  exit $LASTEXITCODE
}

Write-Host "ERROR: necesito Python >= 3.10. Instalalo desde https://www.python.org/ y vuelve a probar." -ForegroundColor Red
exit 1
