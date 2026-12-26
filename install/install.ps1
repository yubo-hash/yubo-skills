<#
.SYNOPSIS
    把本仓库 skills/ 下的技能安装到本机 Agent 的 skills 目录。

.DESCRIPTION
    默认目标目录：%USERPROFILE%\.codex\skills（Codex CLI）。
    MiniMax Code 用 %USERPROFILE%\.minimax\skills，Claude Code 用 %USERPROFILE%\.claude\skills。

.EXAMPLE
    .\install.ps1
    安装全部技能。

.EXAMPLE
    .\install.ps1 -Skill video-downloader
    只装指定技能。

.EXAMPLE
    .\install.ps1 -Skill video-downloader -Target "$env:USERPROFILE\.minimax\skills"
    装到指定目录。

.EXAMPLE
    .\install.ps1 -Force
    更新同名技能文件，保留本机配置、虚拟环境和已有下载。
#>
[CmdletBinding()]
param(
    [string[]]$Skill,
    [string]$Target,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'

$repoRoot  = Split-Path -Parent $PSScriptRoot
$skillsSrc = Join-Path $repoRoot 'skills'

if (-not (Test-Path -LiteralPath $skillsSrc)) {
    throw "找不到 skills 目录：$skillsSrc"
}

if (-not $Target) {
    $Target = Join-Path $env:USERPROFILE '.codex\skills'
}

$available = @(Get-ChildItem -LiteralPath $skillsSrc -Directory | Select-Object -ExpandProperty Name)

if ($Skill -and $Skill.Count -gt 0) {
    $missing = @($Skill | Where-Object { $_ -notin $available })
    if ($missing.Count -gt 0) {
        throw "仓库里没有这些技能：$($missing -join ', ')。现有：$($available -join ', ')"
    }
    $selected = $Skill
} else {
    $selected = $available
}

New-Item -ItemType Directory -Force -Path $Target | Out-Null
$targetFull = (Resolve-Path -LiteralPath $Target).Path
$installed = @()

foreach ($name in $selected) {
    $src = Join-Path $skillsSrc $name
    $dst = Join-Path $targetFull $name

    if (Test-Path -LiteralPath $dst) {
        if (-not $Force) {
            Write-Host "[跳过] $dst 已存在（加 -Force 覆盖）" -ForegroundColor Yellow
            continue
        }
        # 只更新目标目录下的普通技能文件夹。
        $dstFull = (Resolve-Path -LiteralPath $dst).Path
        if ((Split-Path -Parent $dstFull) -ne $targetFull -or $dstFull -eq $src -or
            ((Get-Item -LiteralPath $dstFull).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "拒绝覆盖此路径：$dstFull"
        }
        if (-not (Test-Path -LiteralPath (Join-Path $dstFull 'SKILL.md'))) {
            throw "拒绝覆盖：$dstFull 里没有 SKILL.md，它可能不是技能目录"
        }
    }

    # 仅复制发布内容，已有配置和用户文件原地保留。
    $null = robocopy.exe $src $dst /E /XJ /XD __pycache__ .venv venv downloads .pytest_cache .test-output .git /XF settings.local.json *.pyc *.mp4 *.part /NFL /NDL /NJH /NJS /NP
    if ($LASTEXITCODE -ge 8) { throw "复制 $name 失败（robocopy 退出码 $LASTEXITCODE）" }
    $installed += $name
    Write-Host "[安装] $name -> $dst" -ForegroundColor Green
}

Write-Host ''
if ($installed.Count -gt 0) {
    Write-Host "完成。已安装：$($installed -join ', ')"
    Write-Host '如果 Agent 里没看到新技能，重启或刷新一下会话。'
} else {
    Write-Host '没有安装或更新任何技能。'
}
