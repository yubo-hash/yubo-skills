$ErrorActionPreference = 'Stop'
& node (Join-Path $PSScriptRoot 'local.mjs') start @args
exit $LASTEXITCODE
