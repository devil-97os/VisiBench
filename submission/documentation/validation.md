# Internal validation matrix

The organizer has not supplied its full validation matrix. These checks describe VisiBench's own evidence and their limits.

| Layer | Oracle or invariant | Evidence and reproduction |
|---|---|---|
| Image integrity | Decode RGB images, check size, format, metadata schema, pixel hash, raw-data fingerprint, count and uniqueness. Compare encoded image against a metadata replay. | dataset_factory/validator.py, qa/visibility.py; container validate; tests/test_audit_regressions.py |
| Chart fidelity | Historical artist audit measured bar rectangles, stack totals, line points, pie geometry, table cells, scale limits and annotation content. V2 renderer checks visible labels, legend/category correspondence, clipping, text collisions and table-cell containment. | testing/QUALITY_AUDIT.md, testing/audit.py; execution records and readability.md under validation_evidence |
| Visual limits | Bounding boxes detect geometric collisions. They cannot establish human comprehension, color discriminability or natural phrasing. | Separate human preview and AI-assisted full-size inspection; full-size human sign-off remains open. |
| Question correctness | Eligibility uses renderer-visible data. Independent rational calculations and invariants verify units, denominators, extrema, alignment, difficulty, precision and answer. Replay recomputes the bound record. | tests/test_questions.py, test_v2.py, test_submission.py; docker validate |
| Dataset integrity | Namespace seeds by split. Reject canonical source overlap and task collisions. Check CSV, conversations and inference-only JSONL against QA records. Verify the full exported ZIP and its contents. | tests/test_questions.py, test_engine.py, container check; compare image/QA manifest fingerprints |
| Evaluation | Original sample ID, image SHA, prompt policy, revision and scorer configuration must agree. All scheduled outcomes count in full-run accuracy. Show deferred cloud requests separately. | tests/test_evaluation.py, test_cloud.py, submission_tools/findings.py and model_evaluation/findings.json |
| Training | Disjoint train/validation/held-out sources, assistant-only labels, nonzero gradients, frozen base hashes, changed LoRA hashes, disk tensor equality and clean reload. | tests/test_adaptation.py, visibench/adapt/test_smoke.py, adaptation/*/runs/*/verification.json |
| Execution | Non-root Linux image, network none, no secrets or GPU stack, clean volume, repeated seed, distinct seed, positive and negative exits. | reproducibility/final/checks.json; python -m submission_tools.container_check NEW_DIRECTORY |
| Interactive app | Real browser generated a new task set, downloaded a ZIP, requested local inference and inspected history. Mobile navigation, no matching records and disconnected backend were exercised. Prior Phase 4 records cover training cancellation. | demo/browser-checks.json, demo/frames, tests/test_adaptation.py |
| Mutation testing | Edit one expression per temporary source copy, require its baseline test to pass, then detect assertion failures separately from invalid setups. | python -m submission_tools.mutations NEW_DIRECTORY; mutation_evidence/source-v1/results.json |

Source-mutation score uses killed / (killed + survived), with invalid and equivalent cases reported separately. The sample is deliberately limited to eight relevant changes. Corrupted-input cases are reported separately and do not inflate this score. Re-run the regression suite with the optional development dependencies to exercise historical integration tests. A pure CPU core build intentionally omits FastAPI, model runtimes and CUDA.

