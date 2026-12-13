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

# Допоміжний скрипт звіту форматуємо тією ж версією Ruff, що й проєкт
& $Ruff format --quiet (Join-Path $Here "check_api.py")
Clear-Host
foreach ($c in @("check labs/lab03", "format --check labs/lab03", "check .", "format --check .")) {
    Show-Cmd "ruff $c"
    & $Ruff @($c -split " ")
}
Show-Cmd "ruff --version"
& $Ruff --version
Save-Shot "13_ruff"
