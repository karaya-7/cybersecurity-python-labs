# Прогін перевірок ЛР №3 зі скріншотами вікна консолі.
$ErrorActionPreference = "Continue"
$Here = $PSScriptRoot
$Root = Split-Path -Parent $Here
Set-Location $Root
$Out = Join-Path $Here "shots"
New-Item -ItemType Directory -Force $Out | Out-Null
Remove-Item (Join-Path $Out "*.png") -ErrorAction SilentlyContinue
$Log = Join-Path $Here "log_scenarios.txt"
Remove-Item $Log -ErrorAction SilentlyContinue
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$Ruff = Join-Path $Root ".venv\Scripts\ruff.exe"
$env:PYTHONUTF8 = "1"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
try {
    $Host.UI.RawUI.WindowTitle = "lab03"
    $Host.UI.RawUI.BufferSize = New-Object Management.Automation.Host.Size(150, 3000)
    $Host.UI.RawUI.WindowSize = New-Object Management.Automation.Host.Size(150, 48)
} catch {}

Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class W {
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int a, out RECT r, int s);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
}
"@
[W]::SetProcessDPIAware() | Out-Null

function Save-Shot($name) {
    Start-Sleep -Milliseconds 800
    $h = [W]::GetForegroundWindow()
    $r = New-Object W+RECT
    if ([W]::DwmGetWindowAttribute($h, 9, [ref]$r, 16) -ne 0) { [W]::GetWindowRect($h, [ref]$r) | Out-Null }
    $w = $r.R - $r.L; $hh = $r.B - $r.T
    $bmp = New-Object Drawing.Bitmap $w, $hh
    $g = [Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($r.L, $r.T, 0, 0, $bmp.Size)
    $bmp.Save((Join-Path $Out "$name.png"), [Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
}
function Show-Cmd($cmd) {
    Write-Host ""
    Write-Host "(.venv) PS $Root> " -NoNewline -ForegroundColor Green
    Write-Host $cmd -ForegroundColor Yellow
}
function Test-Api {
    try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:8000/ping" | Out-Null; return $true } catch { return $false }
}
function Start-Api($n) {
    $p = Start-Process -FilePath $Py -ArgumentList "-m", "uvicorn", "labs.lab03.main:app", "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory $Root -RedirectStandardOutput (Join-Path $Here "server$n.out.log") `
        -RedirectStandardError (Join-Path $Here "server$n.log") -WindowStyle Hidden -PassThru
    for ($i = 0; $i -lt 40 -and -not (Test-Api); $i++) { Start-Sleep -Milliseconds 500 }
    return $p
}
function Run-Check($label, [string[]]$ids) {
    Clear-Host
    Show-Cmd "python _report_lab03/check_api.py $($ids -join ' ')"
    & $Py (Join-Path $Here "check_api.py") $Log @ids
    Save-Shot $label
}

if (Test-Api) {
    Write-Host "Port 8000 is busy: stop your running uvicorn server and run this again." -ForegroundColor Red
    exit 1
}

# 1. Fresh database: keep the old one as a backup copy
$Db = Join-Path $Root "labs\lab03\data\lab3.sqlite3"
if (Test-Path $Db) {
    $Bak = Join-Path $Root ("labs\lab03\data\lab3_backup_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".sqlite3")
    Move-Item $Db $Bak
}
Clear-Host
Show-Cmd "python -m labs.lab03.database"
& $Py -m labs.lab03.database
Show-Cmd "python -m labs.lab03.seed"
& $Py -m labs.lab03.seed
Show-Cmd "python -m labs.lab03.seed   # повторний запуск"
& $Py -m labs.lab03.seed
$q = "import sqlite3; c = sqlite3.connect('labs/lab03/data/lab3.sqlite3'); print('categories:', c.execute('SELECT COUNT(*) FROM categories').fetchone()[0], '| records:', c.execute('SELECT COUNT(*) FROM records').fetchone()[0]); [print(r) for r in c.execute('SELECT * FROM records')]"
Show-Cmd "python -c `"$q`""
& $Py -c $q
Save-Shot "01_seed"

# 2. Server + scenarios
$srv = Start-Api 1
Run-Check "02_s2" @("2")
Run-Check "03_s3" @("3")
Run-Check "04_s4" @("4")
Run-Check "05_s5_s6" @("5", "6")
Run-Check "06_s7_s8" @("7", "8")
Run-Check "07_s9" @("9")
Run-Check "08_s10_s11" @("10", "11")
Run-Check "09_s12_s13" @("12", "13")
Run-Check "10_s14a" @("14a")

Clear-Host
Show-Cmd "uvicorn labs.lab03.main:app --host 127.0.0.1 --port 8000   # журнал сервера"
Get-Content (Join-Path $Here "server1.log") -Encoding UTF8 | Select-Object -Last 40
Save-Shot "11_server_log"

# 3. Restart (scenario 14)
Stop-Process -Id $srv.Id -Force
Start-Sleep -Seconds 1
$srv = Start-Api 2
Clear-Host
Show-Cmd "# сервер зупинено (Ctrl+C) і запущено знову"
Show-Cmd "uvicorn labs.lab03.main:app --host 127.0.0.1 --port 8000"
Get-Content (Join-Path $Here "server2.log") -Encoding UTF8
Show-Cmd "python _report_lab03/check_api.py 14b"
& $Py (Join-Path $Here "check_api.py") $Log "14b"
Save-Shot "12_s14b"

# 4. Ruff
Clear-Host
foreach ($c in @("check labs/lab03", "format --check labs/lab03", "check .", "format --check .")) {
    Show-Cmd "ruff $c"
    & $Ruff @($c -split " ")
}
Show-Cmd "ruff --version"
& $Ruff --version
Save-Shot "13_ruff"

# 5. Git
Clear-Host
Show-Cmd "git remote -v"
git remote -v
Show-Cmd "git log --oneline -5"
git log --oneline -5
Show-Cmd "git status --short"
git status --short
Save-Shot "14_git"
git log -1 --format="%h %H %s" | Out-File (Join-Path $Here "git_head.txt") -Encoding utf8
git status --short | Out-File (Join-Path $Here "git_status.txt") -Encoding utf8
git remote -v | Out-File (Join-Path $Here "git_status.txt") -Append -Encoding utf8
& $Py --version | Out-File (Join-Path $Here "versions.txt") -Encoding utf8
& $Py -m pip freeze | Out-File (Join-Path $Here "versions.txt") -Append -Encoding utf8

# 6. Swagger UI
Start-Process "http://127.0.0.1:8000/docs"
Start-Sleep -Seconds 7
Save-Shot "15_swagger"
Write-Host ""
Write-Host "Swagger is open. Server keeps running 60 s more, then stops." -ForegroundColor Cyan
Start-Sleep -Seconds 60
Stop-Process -Id $srv.Id -Force
