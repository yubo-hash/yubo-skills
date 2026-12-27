<#
.SYNOPSIS
    安装桌面行情挂件。-Check 仅检查，-NoLaunch 仅安装。
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -Targets codex,workbuddy
#>
[CmdletBinding()]
param(
    [string[]]$Targets = @("codex"),
    [string]$Python,
    [switch]$Check,
    [switch]$NoLaunch
)

$ErrorActionPreference = "Stop"
$candidates = if ($Python) { @($Python) } else { @("python", "python3", "py") }
$PythonExe = $null
foreach ($name in $candidates) {
    try {
        $exe = (Get-Command -Name $name -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
        & $exe -c "import sys; sys.exit(sys.version_info < (3, 8))" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $PythonExe = $exe
            break
        }
    } catch { continue }
}
if (-not $PythonExe) { throw "找不到 Python 3.8+，请用 -Python 指定可用的解释器。" }

$options = @()
if ($Check) { $options += "--check" }
if ($NoLaunch) { $options += "--no-launch" }
if (($Targets -split ',' | ForEach-Object { $_.Trim() }) -contains "codex") {
    $options += "--codex"
}
& $PythonExe (Join-Path $PSScriptRoot "install_app.py") @options
if ($LASTEXITCODE -ne 0) { throw "挂件安装未完成，详见上方提示。" }
