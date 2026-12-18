# Generic resumable phase driver for the final run (one benchmark invocation, repeated until nothing is pending).
#   powershell -File scripts\run_phase.ps1 -Name A_gptoss -Spend 4.5 -PromptVersion v2.0 -BenchArgs "--generator","openai/gpt-oss-120b",...
# Reads GROQ_API_KEY from <repo>\.env (via backend/app/core/config.py); never prints it.
# -Spend is a CUMULATIVE circuit breaker for the phase (USD): each pass gets what is left of it.
param(
    [Parameter(Mandatory = $true)][string]$Name,
    [Parameter(Mandatory = $true)][double]$Spend,
    [string]$PromptVersion = "v2.0",
    [int]$Workers = 8,
    [int]$MaxPasses = 4,
    [string[]]$BenchArgs = @()
)
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = "C:\Users\shami\anaconda3\python.exe"
$bench = Join-Path $root "scripts\run_benchmark.py"
$env:KMP_DUPLICATE_LIB_OK = "TRUE"; $env:OMP_NUM_THREADS = "4"; $env:PYTHONIOENCODING = "utf-8"
$env:PROMPT_VERSION = $PromptVersion
$env:RAPTOR_REQUIRE_COMPLETE = "1"
$logs = Join-Path $root "logs"; New-Item -ItemType Directory -Force $logs | Out-Null
$drv = Join-Path $logs "final_driver.log"
$plog = Join-Path $logs ("final_" + $Name + ".log")
$tmp = Join-Path $logs ("final_" + $Name + ".pass.tmp")
function Log($m) { $line = "{0}  [{1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Name, $m; Add-Content -Path $drv -Value $line; Write-Host $line }

$remaining = $Spend
for ($pass = 1; $pass -le $MaxPasses; $pass++) {
    Log ("START pass $pass (breaker left $([math]::Round($remaining,2)) USD, prompt $PromptVersion)")
    & $py $bench --max-spend $remaining --workers $Workers @BenchArgs *> $tmp
    Get-Content $tmp | Add-Content -Path $plog
    $txt = Get-Content $tmp -Raw
    Log "END   pass $pass exit=$LASTEXITCODE"
    $spent = 0.0
    if ($txt -match 'spend this process: \$([0-9.]+)') { $spent = [double]$Matches[1] }
    $remaining = $remaining - $spent
    Log ("spent this pass $spent USD; breaker left $([math]::Round($remaining,2)) USD")
    if ($txt -match "SPEND CAP HIT") { Log "STOP: circuit breaker hit - not retrying"; break }
    if ($remaining -le 0.05) { Log "STOP: breaker exhausted"; break }
    $pre = & $py $bench --dry-run @BenchArgs 2>&1 | Out-String
    if ($pre -match "TOTAL 0 runs") { Log "DONE (0 runs pending)"; break }
    $tot = (($pre -split "`n" | Where-Object { $_ -match "TOTAL" }) -join "")
    Log "pending after pass ${pass}: $tot"
    Start-Sleep -Seconds 60
}
Log "driver exit"
