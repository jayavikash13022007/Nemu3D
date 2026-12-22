$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Project Python environment is missing. Run the backend setup command from README.md first.' }
& $python -m pip install pyinstaller
if ($LASTEXITCODE -ne 0) { throw 'Could not install PyInstaller.' }
& $python -m PyInstaller --noconfirm --clean --onefile --noconsole --name Nemu3D --distpath $root --workpath (Join-Path $root 'build\pyinstaller') --specpath (Join-Path $root 'build') (Join-Path $root 'launcher.py')
if ($LASTEXITCODE -ne 0) { throw 'Could not build Nemu3D.exe.' }
Write-Host "Created $root\Nemu3D.exe"
