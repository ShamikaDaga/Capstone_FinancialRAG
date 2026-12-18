# Unattended full v2 pipeline. Reads GROQ_API_KEY from <repo>\.env (via backend/app/core/config.py).
# Order is chosen so a COMPLETE clean leaderboard exists early; every step is resumable and each
# phase is run twice (the second pass retries any errored runs; it is free when nothing failed).
# --max-spend values are circuit breakers set far above the estimates, not scope limits.
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = "C:\Users\shami\anaconda3\python.exe"
$env:KMP_DUPLICATE_LIB_OK = "TRUE"; $env:OMP_NUM_THREADS = "4"; $env:PYTHONIOENCODING = "utf-8"
$logs = Join-Path $root "logs"; New-Item -ItemType Directory -Force $logs | Out-Null
function Log($m) { $line = "{0}  {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m; Add-Content -Path "$logs\driver.log" -Value $line; Write-Host $line }

$all  = "bm25","dense","hybrid_rerank","hyde","raptor","graphrag","crag","self_rag","adaptive_rag","multi_agent_debate","program_of_thought","closed_book","adaptive_rag_noskip"
$noR  = $all | Where-Object { $_ -ne "raptor" }
$studied = "bm25","dense","hybrid_rerank","hyde","raptor","graphrag","crag","self_rag","adaptive_rag","multi_agent_debate","program_of_thought"

function Run($name, $spend, $extra) {
    # repeat until a pass finds nothing left to do (retries errored runs; waits out network outages)
    for ($pass = 1; $pass -le 8; $pass++) {
        Log "START $name pass $pass (breaker `$$spend)"
        & $py scripts\run_benchmark.py --max-spend $spend --workers 8 @extra *>> "$logs\$name.log"
        Log "END   $name pass $pass exit=$LASTEXITCODE"
        $pre = & $py scripts\run_benchmark.py --dry-run @extra 2>&1 | Out-String
        if ($pre -match "TOTAL 0 runs") { Log "DONE  $name (0 runs pending)"; break }
        Log "pending after pass ${pass}: " + (($pre -split "`n" | Where-Object { $_ -match "TOTAL" }) -join "")
        Start-Sleep -Seconds 120
    }
}

function RaptorReady() { (Get-ChildItem "$root\data\cache\raptor_v2" -Filter *.pkl -ErrorAction SilentlyContinue).Count -ge 481 }

Log "=== full v2 pipeline begin ==="
# Phase 1: clean leaderboard, all systems that need no RAPTOR trees
Run "phase1_clean" 30 (@("--architectures") + $noR)

# wait (up to ~6 h) for the RAPTOR per-document trees (built concurrently on its own model bucket)
$waited = 0
while (-not (RaptorReady) -and $waited -lt 360) { Start-Sleep -Seconds 60; $waited++ }
if (RaptorReady) { Log "RAPTOR trees complete (481/481)" } else { Log "WARNING: RAPTOR trees incomplete after wait; raptor phases skipped"; }
$env:RAPTOR_REQUIRE_COMPLETE = "1"
if (RaptorReady) { Run "phase1b_raptor_clean" 6 @("--architectures", "raptor") }

# Phase 2: adversarial variants (retrieval-relevant + unanswerable questions only)
$p2 = if (RaptorReady) { $all } else { $noR }
Run "phase2_adversarial" 70 (@("--adv-only", "--adv-skip-noretrieval", "--architectures") + $p2)

# Phase 3: robustness repeat with a second generator family (judge = the other family)
if (RaptorReady) {
    Run "phase3_gptoss" 15 (@("--generator", "openai/gpt-oss-120b", "--judge", "qwen/qwen3.8-27b",
        "--out", "data\testsets\benchmark_runs_gptoss.jsonl", "--consolidated", "data\testsets\benchmark_results_gptoss.json",
        "--architectures") + $studied)
}
Log "=== full v2 pipeline end ==="
