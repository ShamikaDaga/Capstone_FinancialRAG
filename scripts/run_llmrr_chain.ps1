# Sequential chain for the LLM-reranked hybrid variant (one process at a time: the 64-passage rerank prompts are large, so the per-model token bucket is the bottleneck).
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:GROQ_TPM_LIMIT = "250000"
& "$PSScriptRoot\run_phase.ps1" -Name L1_llmrr_clean -Spend 2.2 -PromptVersion v2.0 -Workers 6 -BenchArgs @("--architectures","hybrid_llmrerank","--out","data\testsets\benchmark_runs_llmrr.jsonl","--consolidated","data\testsets\benchmark_results_llmrr.json")
& "$PSScriptRoot\run_phase.ps1" -Name L2_llmrr_ext -Spend 1.3 -PromptVersion v2.0 -Workers 6 -BenchArgs @("--gold","data\testsets\indian_fin_qa_gold_ext.json","--architectures","hybrid_llmrerank","--out","data\testsets\benchmark_runs_llmrr_ext.jsonl","--consolidated","data\testsets\benchmark_results_llmrr_ext.json")
& "$PSScriptRoot\run_phase.ps1" -Name L3_llmrr_adv -Spend 6.8 -PromptVersion v2.0 -Workers 6 -BenchArgs @("--architectures","hybrid_llmrerank","--adv-only","--adv-skip-noretrieval","--out","data\testsets\benchmark_runs_llmrr_adv.jsonl","--consolidated","data\testsets\benchmark_results_llmrr_adv.json")
