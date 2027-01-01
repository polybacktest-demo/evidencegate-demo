# EvidenceGate

**A confident AI claim is not a verified fact.** EvidenceGate checks concrete claims against public evidence before releasing them as verified. If the data contradicts a claim or cannot establish it, the system says so instead of guessing.

## Try the demo

Open `jury_demo.html` in any browser. It is a recorded, timestamped public-source run, not an interactive live verification. The example checks eight statements about software packages and public repositories: 3 verified, 3 contradicted, 2 not established. Expand a card to see the exact source, retrieval date and response hash.

Fresh run (Python 3.12, no model/API key needed; package installation requires Internet):

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python text_agent.py jury_report.txt --trace fresh_trace.jsonl --output fresh_result.json
python render_demo.py fresh_result.json fresh_trace.jsonl fresh_demo.html
```

Use a new trace filename for every run. A public API failure returns UNKNOWN; the live result may differ as metadata changes. The read-only sources are GitHub and PyPI, fixed hosts; no packages are executed as part of verification. No claim about package authorship or security is inferred from a declared repository link.

## Reproducible results

Four synthetic labelled regression suites (13 structured + 21 text + 21 provenance + 14 package): 69 cases, 16 verified, 12 contradicted, 41 unknown, zero false acceptances in that bounded corpus. The naive accept-all baseline is not an LLM benchmark.

```sh
python test_agent.py
python test_text_agent.py
python test_evidence_policy.py
python test_package_evidence.py
python cloud_eval.py
```

## Future AGI

The local Agent Learning Kit checks citation presence; exact source-field comparison is the factual gate. A native Future AGI Code evaluator compares recorded verdicts with expected labels and rejects missing/invalid labels. On Dec 28, all 69 of 69 cloud checks completed and matched. The original 50 passed rows are unchanged; only the 19 rate-limited rows were retried. `cloud_eval_results.csv` is the final row-level export, and `proof/cloud_eval_previous.csv` preserves the original partial result. No general accuracy claim or fresh source verification is implied by the comparison. The local evaluator also has 64 equality/invalid-input controls. The optional `future_agi_bridge.py` prepares a restricted OpenTelemetry payload, dry-run by default; cloud trace ingestion has not yet been confirmed. Do not use credentials from other projects.

## Complete evidence bundle

[Download EvidenceGate_demo_bundle.zip](EvidenceGate_demo_bundle.zip), SHA-256 `29c8127057968a53faf478360d5f83af97a2746f301123a1e7382a7af52f49b9`. Extract it and enter `evidencegate-demo-review/` to run the additional tests and inspect the proof directory described below. The root repository contains the same standalone demo code and final cloud CSV; the ZIP also includes all 44 hash-verified evidence files.

## Comparison: false approvals, not just accuracy

A separate pre-registered public-source cohort comprised 54 constructed source claims plus four wording controls. Both variants replayed the same archived public-source records (38 requests; 31 complete and seven incomplete). Full joint policy matched 58/58 labels vs 52/58 primary-only. On the 28 cases with complete joint proof, both matched 28/28; full policy abstained on six additional cases with incomplete corroboration (3 unsupported confirmations + 3 unsupported contradictions). All 14 supported confirmations retained. This tests the joint evidence policy, not general fact correctness, and does not prove the declarations in the incomplete-evidence subgroup false. The original unchanged core was used with explicit SDK test doubles. See `proof/public_source_cohort/`; the full raw source archive (SHA-256 fe0b8e897e54ef1fda7aa7fb501bfa2f43ebdf415f07940cb8dd5b3e3c6bc09a) is separately held privately for independent audit.

On the original 35 matched synthetic provenance/package cases, a one-source ablation approved 8 of 30 unsupported labels; full EvidenceGate approved 0. On a new frozen 30-case synthetic challenge, one-source approved 4 of 22 unsupported labels; full EvidenceGate approved 0. All 13 supported approvals were retained across the two comparisons. The full gate additionally abstained in the 12 newly blocked cases. The one-source check is an ablation, not a named commercial competitor. The new challenge was authored after the pinned implementation and not used for tuning; it is not blinded or representative production data. It uses the real core with explicit local SDK doubles.

```sh
python proof/reproduce.py . /tmp/evidencegate-challenge-recheck.json
```
See `proof/cases.json`, `proof/results.json`, `proof/matched_ablation_35.json`, and `proof/EvidenceGate_comparison_final_EN.png`. Results should only be interpreted within their stated scope.

## Genuine local SDK demonstration (Dec 28)

See `proof/sdk_20261228/`: independent fresh input, original network-failure results and successful repeat with actual Agent Learning Kit 0.3.8 and OpenTelemetry SDK 1.42.1. Same three claims yielded VERIFIED, CONTRADICTED, UNKNOWN; 8 genuine local spans including the ALK evidence gate. The first unreachable-source pass withheld all claims. No cloud trace ingestion or LLM inference claimed.

## Scope and privacy

This is a bounded research verifier, not a universal fact checker or proof of software safety. It can abstain on unsupported wording and insufficient evidence. The recorded trace has infrastructure metadata removed; span hierarchy, evidence attributes and timing are retained. No private project history, credentials, private repositories or model weights are distributed. This standalone contest demo contains no main-project source and has no public code license selected. The full production projects are not included.

## Judge-ready Omega continuation demo (Jan 1)

[Open the isolated judge package and instructions](jury-ready/README.md). Supply 2–12 structured claims about public GitHub repositories, capture evidence, and reproduce an uninterrupted run and a scheduled pause/resume comparison. The separate manual pause instructions support a judge-initiated pause. The original demo and evaluation evidence above remain unchanged. The added package is bounded to public-repository fields, and no main-project source or credentials are included.
