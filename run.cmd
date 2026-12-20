@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Windows 10/11. No policy changes, downloads or printer access for inspection.
set "OPEN3D_ROOT=%~dp0"
set "OPEN3D_PYTHON="
if "%~1"=="" goto usage
for %%C in (inspect-machine hardware-spec hardware-coupon inventory printer-status printer-selftest camera-snap demo selftest) do if /i "%~1"=="%%C" goto discover
if "%~2"=="" goto usage
if /i "%~1"=="make" goto make
if /i "%~1"=="flash" goto flash
if /i "%~1"=="preview" if "%~3"=="" goto usage
for %%C in (printer-connect solve audit-gcode audit-3mf preview python) do if /i "%~1"=="%%C" goto discover
:usage
echo Usage: run.cmd make designs\name.py ^| flash out\name\v1\01-name.stl 1>&2
echo        run.cmd inspect-machine ^| hardware-spec [options] ^| hardware-coupon [folder] [0.4^|0.6] [PLA] ^| inventory [list^|add^|weigh^|deduct^|selftest] 1>&2
echo        run.cmd solve spec.json [printer.json] [--shelf shelf.json] ^| audit-gcode file.gcode [material] [printer.json] [options] 1>&2
echo        run.cmd printer-connect ip [--prompt] ^| printer-status ^| camera-snap [file.jpg] ^| printer-selftest 1>&2
echo        run.cmd demo [folder] ^| audit-3mf folder ^| preview model.3mf image.png ^| selftest ^| python script.py 1>&2
exit /b 2

:make
where.exe "$PATH:uv.exe" >nul 2>&1 || (
    echo Model creation needs uv. Ask before installing anything. 1>&2
    exit /b 1
)
set "UV_CONCURRENT_INSTALLS=1"
set "UV_CONCURRENT_DOWNLOADS=2"
uv.exe run --quiet --no-build --no-python-downloads --script "%~dp0tools\make.py" %2
exit /b %errorlevel%

:flash
uv.exe run --quiet --offline --no-python-downloads --python 3.12 python "%~dp0tools\flash.py" %2
exit /b %errorlevel%

:discover
rem Skip Microsoft Store execution aliases. Only try interpreters on PATH or in a standard user install.
for /f "delims=" %%P in ('where.exe "$PATH:python.exe" "$PATH:python3.exe" 2^>nul ^| findstr.exe /i /v /l "WindowsApps"') do if not defined OPEN3D_PYTHON call :probe "%%P"
if defined LOCALAPPDATA for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%LOCALAPPDATA%\Python\pythoncore-*") do if not defined OPEN3D_PYTHON if exist "%%D\python.exe" call :probe "%%D\python.exe"
if not defined OPEN3D_PYTHON call :probe_uv
if /i "%~1"=="inspect-machine" goto inspect
if not defined OPEN3D_PYTHON (
    echo No usable Python 3.9+ found. Use your slicer and the browser guide in README.md. Nothing was installed. 1>&2
    exit /b 1
)
"%OPEN3D_PYTHON%" "%~dp0tools\windows_cli.py" %*
exit /b %errorlevel%

:probe_uv
where.exe "$PATH:uv.exe" >nul 2>&1 || exit /b 0
for /f "delims=" %%P in ('uv.exe python find --offline --no-python-downloads 3.12 2^>nul') do if not defined OPEN3D_PYTHON call :probe "%%P"
exit /b 0

:probe
"%~1" -I -S -c "import sys;sys.exit(sys.version_info < (3,9))" >nul 2>&1
if not errorlevel 1 set "OPEN3D_PYTHON=%~1"
exit /b 0

:inspect
powershell.exe -NoProfile -NonInteractive -Command ^
  "$ErrorActionPreference='SilentlyContinue';" ^
  "$pc=Get-CimInstance Win32_ComputerSystem; $cpu=Get-CimInstance Win32_Processor | Select-Object -First 1; $os=Get-CimInstance Win32_OperatingSystem;" ^
  "$ram=if ($pc.TotalPhysicalMemory) {[math]::Round($pc.TotalPhysicalMemory/1GB,1)} else {'unknown'};" ^
  "$cores=[int]$cpu.NumberOfLogicalProcessors; $light=($ram -eq 'unknown' -or $ram -le 8 -or $cores -le 4);" ^
  "$disk=(Get-Item -LiteralPath $env:OPEN3D_ROOT).PSDrive.Free; $free=if ($null -ne $disk) {[math]::Floor($disk/1GB)} else {'unknown'};" ^
  "$roots=@($env:ProgramFiles,[Environment]::GetFolderPath('ProgramFilesX86'),($env:LOCALAPPDATA+'\Programs'));" ^
  "$names=(Get-ChildItem -LiteralPath $roots -Directory).Name;" ^
  "$keys='HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*','HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*','HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*';" ^
  "$apps=@($names)+@((Get-ItemProperty $keys).DisplayName) | Where-Object {$_ -match '^(Flash[ -]?(Print|Studio)|Orca[ -]?(FlashForge|Slicer))'} | Sort-Object -Unique;" ^
  "$info=[ordered]@{os=if($os.Caption){$os.Caption}else{'Windows'}; arch=if($env:PROCESSOR_ARCHITEW6432){$env:PROCESSOR_ARCHITEW6432}else{$env:PROCESSOR_ARCHITECTURE}; cpu=$cpu.Name; cores=$cores; ramGb=[string]$ram; freeDiskGb=[string]$free;" ^
  "performanceTier=if($light){'ultra_light_laptop'}else{'standard'}; detectedFlashForgeSlicers=if($apps){$apps -join ', '}else{'none_detected'};" ^
  "hasUv=if(Get-Command uv.exe -CommandType Application){'yes'}else{'no'}; hasRealPython3=if($env:OPEN3D_PYTHON){'yes'}else{'no'}; recommendedMaxPartTriangles=if($light){25000}else{50000}};" ^
  "$info | ConvertTo-Json"
exit /b %errorlevel%
