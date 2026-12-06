# Phase 5 diagnostic evaluation

From F:\AI in PowerShell, use the dataset virtual environment for both REST adapters and all offline reports.

```powershell
$p = ".\.venv\Scripts\python.exe"
& $p -m visibench.evaluate cloud models
& $p -m visibench.evaluate cloud check --provider gemini
& $p -m visibench.evaluate cloud check --provider groq
& $p -m visibench.evaluate cloud run --provider gemini --model gemini-3.5-flash-lite --confirmed-free-only
& $p -m visibench.evaluate cloud resume --provider groq --model qwen/qwen3.8-27b --confirmed-free-only
& $p -m visibench.evaluate cloud usage --provider groq
& $p -m visibench.evaluate leaderboard
```

The free-only switch records the operator's current console check. Model discovery authenticates on the provider host; it does not certify the project's billing plan. Standard free inference was confirmed for these keys by the operator. Account-specific throttling may stop an evaluation sooner than published limits. Requests go directly to the documented HTTPS hosts with credentials in headers. Grounding and tools are omitted. The ignored .env stays local. Model-specific standard pricing and limits are documented by [Google](https://ai.google.dev/gemini-api/docs/pricing) and [Groq](https://console.groq.com/docs/rate-limits). Groq documents the supported vision request format in its [vision guide](https://console.groq.com/docs/vision).

Optional `--limits RPM TPM RPD TPD` sets local ceilings. Reservations include estimated image and text tokens and the output allowance, then reconcile to reported total tokens on success. Failed attempts retain their reservation. Day windows roll over 24 hours. The lower provider limit still applies. Resume after a daily reset; a completed run returns before any provider call. Each experiment holds an OS lock, a flushed per-sample journal and a content-addressed response cache. Cache hits preserve original provider latency and record lookup time. The manifest seals prompt, model, discovery version, panel and generation options. Returned backend fingerprints are retained in raw responses; Groq can route the same model to different backends. Estimates cannot certify a bill. The zero-cost guarantee depends on the confirmed free-only plan.

Both providers identified the red and blue controls and scored 3/4 on the representative examples. Panel examples used for sanity were served from cache on their second use. Gemini completed 100/100, scoring 67; Groq completed 57/100, scoring 34, before a daily quota response. The remaining 43 are pending. Gemini made 102 generation attempts (113,280 reported input and 2,436 output tokens). Groq made 86 (59 successful, 26 minute-rate responses and one daily-quota response; 83,938 input and 237 output tokens reported). Five authenticated read-only discovery requests were made during setup and these runs. Provider inference cost was INR 0 under the confirmed plans. There was no billing API reconciliation. Historical on-device runs have no provider token bill.

[Leaderboard and common 40-question comparison](../experiments/multimodel_comparison/model_comparison_report.md) · [Capability gap counts](../experiments/multimodel_comparison/capability_gap_report.md) · [Preliminary training targets](../experiments/multimodel_comparison/training_recommendations.json). All comparison outputs and individual model summaries are rebuilt by the offline leaderboard command. Provider outputs are evaluation-only. Synthetic verified answers supply future training supervision.

