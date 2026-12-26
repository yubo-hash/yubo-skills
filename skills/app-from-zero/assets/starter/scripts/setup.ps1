$ErrorActionPreference = 'Stop'
& node (Join-Path $PSScriptRoot 'local.mjs') setup @args
exit $LASTEXITCODE
