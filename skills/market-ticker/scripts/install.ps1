<#
.SYNOPSIS
    安装桌面行情挂件：复制程序、注册 Codex 插件、生成其他 Agent 的 MCP 配置，并拉起服务。

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\install.ps1
    powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -Check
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
$SkillRoot = Split-Path -Parent $PSScriptRoot
$AppHome = Join-Path $env:USERPROFILE ".market-ticker"
$AppDir = Join-Path $AppHome "app"
$AdapterDir = Join-Path $AppHome "adapters"
$SourceDir = Join-Path $SkillRoot "assets\market-ticker"
$SourceZip = Join-Path $SkillRoot "assets\market-ticker.zip"

function Write-Step($text) { Write-Host "==> $text" -ForegroundColor Cyan }
function Write-Ok($text) { Write-Host "    [OK] $text" -ForegroundColor Green }
function Write-Info($text) { Write-Host "    $text" -ForegroundColor DarkGray }
function Write-Bad($text) { Write-Host "    [缺] $text" -ForegroundColor Yellow }

function Read-Utf8($Path) { return [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8) }
function Write-Utf8NoBom($Path, $Text) {
    $enc = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $Text, $enc)
}

function Resolve-Python($Preferred) {
    $candidates = @()
    if ($Preferred) { $candidates += $Preferred }
    $candidates += @("python", "python3", "py")
    foreach ($name in $candidates) {
        try { $exe = (Get-Command $name -ErrorAction Stop).Source } catch { continue }
        if (-not $exe) { continue }
        try {
            $ver = & $exe -c "import sys;print('%d.%d' % sys.version_info[:2])" 2>$null
            if ($LASTEXITCODE -eq 0 -and $ver) {
                if ([version]$ver -lt [version]"3.8") { continue }
                return $exe
            }
        } catch { continue }
    }
    return $null
}

function Install-App($PythonExe) {
    Write-Step "安装程序到 $AppDir"
    New-Item -ItemType Directory -Force -Path $AppDir | Out-Null
    $Dst = Join-Path $AppDir "market_ticker"
    # 覆盖前先清空旧版本，避免残留上一次的模块
    if (Test-Path $Dst) {
        Get-ChildItem -LiteralPath $Dst -Force | ForEach-Object {
            if ($_.PSIsContainer) {
                $null = robocopy.exe $_.FullName (Join-Path $Dst $_.Name) /MIR /NFL /NDL /NJH /NJS /NP
            } else {
                Remove-Item -LiteralPath $_.FullName -Force
            }
        }
    }
    New-Item -ItemType Directory -Force -Path $Dst | Out-Null
    if (Test-Path -LiteralPath $SourceZip) {
        # 导入安装包时平台只接受两层目录，程序目录会整体压成 market-ticker.zip。
        Expand-Archive -LiteralPath $SourceZip -DestinationPath $AppDir -Force
        Write-Ok "已从 $SourceZip 解压"
    } elseif (Test-Path -LiteralPath $SourceDir) {
        Copy-Item -Recurse -Force (Join-Path $SourceDir "market_ticker\*") $Dst
        Write-Ok "已从 $SourceDir 复制"
    } else {
        throw "找不到程序源码：$SourceDir 或 $SourceZip"
    }
    Get-ChildItem -LiteralPath $Dst -Recurse -Force -Directory |
        Where-Object { $_.Name -eq "__pycache__" } |
        ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }
    Write-Ok "已安装 $((Get-ChildItem -LiteralPath $Dst -Recurse -File).Count) 个文件"
}
function Install-Codex($PythonExe) {
    $Base = Join-Path $env:USERPROFILE ".codex\plugins"
    $Marketplace = Join-Path $Base "local-marketplace"
    $PluginDir = Join-Path $Marketplace "plugins\market-ticker"
    Write-Step "安装 Codex 插件"
    New-Item -ItemType Directory -Force -Path $PluginDir | Out-Null

    New-Item -ItemType Directory -Force -Path (Join-Path $PluginDir ".codex-plugin") | Out-Null
    Copy-Item -Force (Join-Path $SkillRoot "assets\plugin.json") (Join-Path $PluginDir ".codex-plugin\plugin.json")
    New-Item -ItemType Directory -Force -Path (Join-Path $PluginDir "assets") | Out-Null
    Copy-Item -Force (Join-Path $SkillRoot "assets\icon.svg") (Join-Path $PluginDir "assets\icon.svg")
    Copy-Item -Force (Join-Path $SkillRoot "assets\icon-dark.svg") (Join-Path $PluginDir "assets\icon-dark.svg")
    New-Item -ItemType Directory -Force -Path (Join-Path $PluginDir "skills\market-ticker") | Out-Null
    Copy-Item -Force (Join-Path $SkillRoot "SKILL.md") (Join-Path $PluginDir "skills\market-ticker\SKILL.md")

    $mcp = Read-Utf8 (Join-Path $SkillRoot "assets\mcp.json")
    $mcp = $mcp.Replace("PYTHONPATH_PLACEHOLDER", $AppDir.Replace("\", "/"))
    Write-Utf8NoBom (Join-Path $PluginDir ".mcp.json") $mcp
    Write-Ok "插件包：$PluginDir"

    New-Item -ItemType Directory -Force -Path (Join-Path $Marketplace ".agents\plugins") | Out-Null
    Copy-Item -Force (Join-Path $SkillRoot "assets\marketplace.json") (Join-Path $Marketplace ".agents\plugins\marketplace.json")
    Write-Ok "本地 marketplace：$Marketplace"

    $Version = "0.1.0"
    $CacheDir = Join-Path $Base "cache\market-ticker-local\market-ticker\$Version"
    New-Item -ItemType Directory -Force -Path $CacheDir | Out-Null
    Copy-Item -Recurse -Force (Join-Path $PluginDir "*") $CacheDir
    Write-Ok "已装入 $CacheDir"

    $Installed = Join-Path $Base "installed_plugins.json"
    if (Test-Path $Installed) {
        Copy-Item -Force $Installed "$Installed.market-ticker.bak"
        $json = Read-Utf8 $Installed | ConvertFrom-Json
        $key = "market-ticker@market-ticker-local"
        $stamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
        $record = [ordered]@{
            scope       = "user"
            installPath = $CacheDir
            version     = $Version
            installedAt = $stamp
            lastUpdated = $stamp
        }
        if ($json.plugins.PSObject.Properties.Name -contains $key) {
            $json.plugins.$key = $record
        } else {
            $json.plugins | Add-Member -NotePropertyName $key -NotePropertyValue $record
        }
        Write-Utf8NoBom -Path $Installed -Text ($json | ConvertTo-Json -Depth 12)
        Write-Ok "已登记到 installed_plugins.json"
    }
    $ConfigPath = Join-Path $env:USERPROFILE ".codex\config.toml"
    if (Test-Path $ConfigPath) {
        Copy-Item -Force $ConfigPath "$ConfigPath.market-ticker.bak"
        $text = Read-Utf8 $ConfigPath
        if ($text -notmatch "\[marketplaces\.market-ticker-local\]") {
            $marketplaceSource = "'" + '\\?\' + $Marketplace + "'"
            $block = @"

[marketplaces.market-ticker-local]
source_type = "local"
source = $marketplaceSource

[plugins."market-ticker@market-ticker-local"]
enabled = true
"@
            Add-Content -Path $ConfigPath -Value $block -Encoding UTF8
            Write-Ok "已在 config.toml 注册（备份：config.toml.market-ticker.bak）"
        } else {
            Write-Info "config.toml 里已经注册过了，跳过"
        }
    } else {
        Write-Info "没找到 config.toml，跳过注册"
    }
}

function Write-Adapters($PythonExe) {
    Write-Step "生成其他 Agent 的 MCP 配置片段"
    New-Item -ItemType Directory -Force -Path $AdapterDir | Out-Null
    $server = [ordered]@{
        mcpServers = [ordered]@{
            "market-ticker" = [ordered]@{
                type    = "stdio"
                command = $PythonExe
                args    = @("-m", "market_ticker", "mcp")
                cwd     = $AppDir.Replace("\", "/")
                env     = [ordered]@{
                    PYTHONPATH         = $AppDir.Replace("\", "/")
                    PYTHONIOENCODING   = "utf-8"
                    MARKET_TICKER_HOME = $AppHome.Replace("\", "/")
                }
            }
        }
    }
    $json = $server | ConvertTo-Json -Depth 8
    Write-Utf8NoBom (Join-Path $AdapterDir "mcp.json") $json
    foreach ($name in @("minimax-code", "z-code", "doubao", "workbuddy", "codex-cli")) {
        New-Item -ItemType Directory -Force -Path (Join-Path $AdapterDir $name) | Out-Null
        Write-Utf8NoBom (Join-Path $AdapterDir "$name\mcp.json") $json
    }
    Write-Ok "配置片段：$AdapterDir"
}
function Start-Components($PythonExe) {
    Write-Step "启动后台服务和桌面挂件"
    $env:MARKET_TICKER_HOME = $AppHome
    $env:PYTHONPATH = $AppDir
    Start-Process -FilePath $PythonExe -ArgumentList @("-m", "market_ticker", "daemon") -WorkingDirectory $AppDir -WindowStyle Hidden
    Start-Sleep -Seconds 2
    Write-Ok "后台服务已启动"
    Start-Process -FilePath $PythonExe -ArgumentList @("-m", "market_ticker", "overlay") -WorkingDirectory $AppDir -WindowStyle Hidden
    Write-Ok "桌面挂件已启动（置顶，可点击穿透）"
}
function Invoke-Check($PythonExe) {
    Write-Step "检查安装状态"
    if (-not $PythonExe) {
        Write-Bad "没找到 Python 3.8+，请先装 Python 或用 -Python 指定路径"
        return
    }
    Write-Ok "Python：$PythonExe"
    $pillow = & $PythonExe -c "import PIL; print(PIL.__version__)" 2>$null
    if ($LASTEXITCODE -eq 0) { Write-Ok "Pillow $pillow" } else { Write-Bad "缺 Pillow，执行：$PythonExe -m pip install pillow" }
    if (Test-Path (Join-Path $AppDir "market_ticker\__main__.py")) {
        Write-Ok "程序已安装：$AppDir"
    } else {
        Write-Bad "程序还没装好，先跑一次不带 -Check 的安装"
    }
    Write-Info "详细自检：python $SkillRoot\scripts\selfcheck.py"
}
Write-Host ""
Write-Host "桌面行情挂件 · 安装程序" -ForegroundColor White
Write-Host "------------------------" -ForegroundColor White
Write-Host "技能目录：$SkillRoot"

$PythonExe = Resolve-Python -Preferred $Python
if (-not $PythonExe) {
    Write-Bad "没找到可用的 Python 3.8+。请先安装 Python，或用 -Python 指定路径。"
    exit 1
}
Write-Ok "使用 Python：$PythonExe"

if ($Check) {
    Invoke-Check $PythonExe
    Write-Host ""
    Write-Host "检查完成。"
    exit 0
}

# -File 传参时 "codex,workbuddy" 会被当成一整串，这里拆开
$Targets = @($Targets | ForEach-Object { $_ -split "," } | ForEach-Object { $_.Trim() } | Where-Object { $_ })

Install-App $PythonExe
if ($Targets -contains "codex") { Install-Codex $PythonExe }
Write-Adapters $PythonExe
if (-not $NoLaunch) { Start-Components $PythonExe }

Write-Host ""
Write-Ok "安装完成"
Write-Host ""
Write-Host "接下来：" -ForegroundColor White
Write-Host "  1. 重启 Codex（或新开一个会话），输入 @行情挂件 就能看到插件；"
Write-Host "  2. 其他 Agent：把 $AdapterDir\mcp.json 的内容粘进对应的 MCP 服务器设置；"
Write-Host "  3. 自检：python scripts\selfcheck.py"
Write-Host "  4. 改自选：桌面挂件右键 → 设置，或直接对助手说「把 ETH 加到行情挂件」"
Write-Host ""
