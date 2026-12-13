$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
Set-Location -LiteralPath $repo
$python = Join-Path $repo '.release-build/control-env/Scripts/python.exe'
if (!(Test-Path -LiteralPath $python)) { py -3.12 -m venv .release-build/control-env }
& $python -m pip install -r deploy/homelab/control/requirements-build.txt
if ($LASTEXITCODE) { throw 'Build dependencies unavailable' }
$out = Join-Path $repo 'release/HomeLab'
$work = Join-Path $repo '.release-build/control-package'
New-Item -ItemType Directory -Force $work | Out-Null
& $python -m PyInstaller --noconfirm --windowed --onedir --name 'TOTET Home Lab' --icon "$PSScriptRoot/control.ico" --add-data "$PSScriptRoot/control.ico;." --distpath $out --workpath $work --specpath $work --exclude-module numpy --exclude-module matplotlib --exclude-module PIL "$PSScriptRoot/center.py"
if ($LASTEXITCODE) { throw 'PyInstaller failed' }
$exe = Join-Path $out 'TOTET Home Lab/TOTET Home Lab.exe'
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'TOTET Home Lab.lnk'))
$link.TargetPath = $exe
$link.WorkingDirectory = $repo
$link.IconLocation = "$exe,0"
$link.Description = 'TOTET Home Lab Control Center'
$link.Save()
Get-FileHash -LiteralPath $exe
