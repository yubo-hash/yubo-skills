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
    覆盖已存在的同名技能目录。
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

foreach ($name in $selected) {
    $src = Join-Path $skillsSrc $name
    $dst = Join-Path $targetFull $name

    if (Test-Path -LiteralPath $dst) {
        if (-not $Force) {
            Write-Host "[跳过] $dst 已存在（加 -Force 覆盖）" -ForegroundColor Yellow
            continue
        }
        # 只允许覆盖「目标目录直属、且含 SKILL.md」的子目录，避免误删
        $dstFull = (Resolve-Path -LiteralPath $dst).Path
        if ((Split-Path -Parent $dstFull) -ne $targetFull) {
            throw "拒绝覆盖目标目录之外的路径：$dstFull"
        }
        if (-not (Test-Path -LiteralPath (Join-Path $dstFull 'SKILL.md'))) {
            throw "拒绝覆盖：$dstFull 里没有 SKILL.md，它可能不是技能目录"
        }
        Remove-Item -LiteralPath $dstFull -Recurse -Force
    }

    # 用 robocopy 拷贝，顺带排除 Python 缓存
    $null = robocopy $src $dst /E /XD __pycache__ /XF *.pyc /NFL /NDL /NJH /NJS /NP
    if ($LASTEXITCODE -ge 8) { throw "复制 $name 失败（robocopy 退出码 $LASTEXITCODE）" }
    Write-Host "[安装] $name -> $dst" -ForegroundColor Green
}

Write-Host ''
Write-Host "完成。已安装：$($selected -join ', ')"
Write-Host '如果 Agent 里没看到新技能，重启或刷新一下会话。'