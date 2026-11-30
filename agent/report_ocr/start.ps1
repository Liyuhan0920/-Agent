$ErrorActionPreference='Stop'
$reportRoot=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$reportPython=Join-Path $reportRoot '.test-tools/report-ocr-venv/Scripts/python.exe'
$reportToken=Join-Path $reportRoot '.test-tools/report-ocr-token'
if(-not (Test-Path -LiteralPath $reportToken)){ [IO.File]::WriteAllText($reportToken,[Guid]::NewGuid().ToString('N')+[Guid]::NewGuid().ToString('N')) }
Set-Location -LiteralPath $reportRoot
& $reportPython -m uvicorn agent.report_ocr.service:app --host 127.0.0.1 --port 8766 --limit-concurrency 4 --no-access-log
