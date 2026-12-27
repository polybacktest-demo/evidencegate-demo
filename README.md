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

The local Agent Learning Kit checks citation presence; exact source-field comparison is the factual gate. A native Future AGI Code evaluator compares recorded verdicts with expected labels and rejects missing/invalid labels. On Dec 27, 50 of 69 cloud checks completed and matched; 19 hit a service rate limit. `cloud_eval_results.csv` is the exported row-level audit, with the 19 service errors retained. No general accuracy claim or fresh source verification is implied by the comparison. The local evaluator also has 64 equality/invalid-input controls. The optional `future_agi_bridge.py` prepares a restricted OpenTelemetry payload, dry-run by default; cloud trace ingestion has not yet been confirmed. Do not use credentials from other projects.

## Scope and privacy

This is a bounded research verifier, not a universal fact checker or proof of software safety. It can abstain on unsupported wording and insufficient evidence. The recorded trace has infrastructure metadata removed; span hierarchy, evidence attributes and timing are retained. No private project history, credentials, private repositories or model weights are distributed. This independent contest copy is currently private, with no public code license selected.
