$ErrorActionPreference = 'Stop'
& node (Join-Path $PSScriptRoot 'local.mjs') verify @args
exit $LASTEXITCODE
