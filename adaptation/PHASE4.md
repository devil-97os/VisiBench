# Capability Analysis and VisiBench Adapt

Two controlled studies completed on the local RTX 5060 Laptop GPU. Each trained a general and a targeted adapter from the pinned SmolVLM-500M-Instruct revision. Each final configuration received five AdamW updates. Inside each study all three models used identical held-out tasks and scorer 1.0.2.

| Study | Base | General | Targeted | Correctness transitions |
|---|---:|---:|---:|---:|
| Fixed learning rate | 6/16 | 6/16 | 6/16 | 0 |
| Validation-selected learning rate | 5/16 | 5/16 | 5/16 | 0 |

The observed change was zero percentage points in every paired comparison. The small panels, shared template families and single optimizer seed limit inference. Neither study demonstrated an accuracy improvement or a capability regression. The second study selected 0.00008 by a validation-loss margin of 0.000238 on eight images. That margin offers little evidence of a learning-rate advantage.

The historical 100-question diagnostic ranked extraction (13/17) and comparison (14/20) above arithmetic, multi-step reasoning and ratios/percentages (each 0/16). The last three tied under the Wilson upper-bound rule. The default selected the first two alphabetically. Five general, three challenge and 12 focus examples comprised each targeted training arm. With incidental examples in the other two components, each targeted set contained eight arithmetic and six multi-step questions. Neither targeted arm selected a trend task. Held-out trend accuracy nevertheless stayed 2/2 in each study, with considerable uncertainty.

## Evidence

- [Fixed pilot report](pilot01/REPORT.md) and [paired predictions and metrics](pilot01/comparison/)
- [Validation-selected pilot report](study-4d2f0de7c1ea/REPORT.md), [validation decision](study-4d2f0de7c1ea/selection/decision.json) and [paired predictions and metrics](study-4d2f0de7c1ea/comparison/)
- [Capability screenshot](demo/capability.png), [Adapt screenshot](demo/adapt.png) and [browser-launched training](demo/live-demo.png)
- [Browser workflow log](browser.log), [regressions](regression.log) and [ML-environment tests](ml_tests.log)
- [Interactive adapted prediction](../interactive/runs/2b843815f4b13017b410a14314ebc9ee/results.json). The adapter returned “44.” for a verified Week 2 distance of 44 km.
- [Launch and reproduction commands](../README.md#capability-analysis-and-visibench-adapt)

## Changed source files

| Area | Files |
|---|---|
| Diagnosis, study construction and verification | visibench/adapt/capabilities.py, design.py, audit.py |
| Training, validation selection and paired evaluation | visibench/adapt/smoke_train.py, pilot.py, validation_pilot.py |
| API, adapter discovery and resource release | api/adaptation.py, main.py, studio.py, inference.py, visibench/models/ollama.py |
| Browser interface | frontend/src/App.tsx, frontend/src/components/Research.tsx, research.css, ExperimentExplorer.tsx |
| Verification and instructions | tests/test_adaptation.py, testing/studio_browser.mjs, README.md |

The four final adapters each occupy 3,294,888 bytes of safetensors weights. Each reload produced 16 real held-out responses. Both experiments store pre/post parameter hashes, per-step losses, gradients, elapsed time, trainable counts and allocation measurements. The historical diagnostic and interactive results use separate directories. Training exposures and held-out questions use distinct images and numerical identities. The proportional-shape screen had only one comparable cross-arm pair per study and cannot rule out every form of semantic similarity.

For a follow-up, predeclare more training seeds and a larger independent held-out panel. Include paired extraction and arithmetic tasks on the same visual stimulus to distinguish directly readable-value errors from errors on the requested calculation. Keep those development probes separate from final scoring.

