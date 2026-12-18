# Repeats the (resumable) RAPTOR build until all per-document trees exist; docs that failed because of a
# network drop or rate limit are retried on the next pass. RAPTOR summaries use gpt-oss-20b (~$3 total).
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = "C:\Users\shami\anaconda3\python.exe"
$env:KMP_DUPLICATE_LIB_OK = "TRUE"; $env:OMP_NUM_THREADS = "2"
$logs = Join-Path $root "logs"; New-Item -ItemType Directory -Force $logs | Out-Null
for ($i = 1; $i -le 10; $i++) {
    Add-Content "$logs\raptor_driver.log" ("{0} build pass {1}" -f (Get-Date -Format "HH:mm:ss"), $i)
    & $py scripts\build_indexes.py --raptor --max-spend 20 --workers 10 *>> "$logs\raptor_build.log"
    $n = (Get-ChildItem "$root\data\cache\raptor_v2" -Filter *.pkl -ErrorAction SilentlyContinue).Count
    Add-Content "$logs\raptor_driver.log" ("{0} trees built: {1}/481" -f (Get-Date -Format "HH:mm:ss"), $n)
    if ($n -ge 481) { break }
    Start-Sleep -Seconds 90
}
