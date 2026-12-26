$ErrorActionPreference = 'Stop'
& node (Join-Path $PSScriptRoot 'local.mjs') acceptance @args
exit $LASTEXITCODE
