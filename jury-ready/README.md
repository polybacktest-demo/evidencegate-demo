# EvidenceGate · review claims before a decision
A bounded, read-only public GitHub fact-checking workflow. It provides VERIFIED, CONTRADICTED or UNKNOWN with evidence URLs, retrieval times and response digests. It does not publish, approve a release, place orders, or run an LLM.

**Future AGI Hacks: Research and knowledge work; proposed Track 01.** This is the isolated standalone candidate for Future AGI Hacks; no main-project source or credentials are included.

## Run from a clean checkout
Requirements: Node ≥22.18, npm, Python ≥3.12, Bash, internet access to the official npm registry and api.github.com for live checks. No API key or account required. Use native Linux/macOS or WSL; Windows native Bash compatibility untested.

```sh
sha256sum -c SHA256SUMS  # Linux/WSL; macOS: shasum -a 256 -c
cd omega_judge
npm ci --ignore-scripts --no-audit --no-fund
bash test.sh fresh-check
cat fresh-check/full/result.json
```

The test captures current GitHub responses once, compares uninterrupted and split results within the 60-second freshness window, and checks five missing/corrupt-state refusal cases. A passing equality test is not sufficient if the source returned UNKNOWN: inspect the actual results. Rate limits, unavailable or changing public metadata can cause abstention.

## Check your own new claims (one command after npm installation)

Edit or copy `omega_judge/example_new_claims.json` to a new local file; the content is an example only, not expected answers. Supply 2–12 public GitHub repository claims, exactly three fields each. From `omega_judge`:

```sh
python3 -B judge_task.py example_new_claims.json my-unique-job
```

The helper validates the input, captures fresh public GitHub sources once, and runs the same input and captured evidence twice: uninterrupted and with a scheduled midpoint pause followed by a separate resume process. It checks the completed step IDs, actual replay flags and exact equality of the result. It writes `judge_runs/my-unique-job/JUDGE_RECEIPT.json` and `RESULTS.md`. This is a same-source controlled replay, not a live judge-initiated interruption. For Track 01, use the separate live commands below to provide fresh claims and physically request a pause. Results may be UNKNOWN on missing evidence or rate limits, and no general accuracy claim is made.

## An unseen task with a judge-initiated pause
Copy `claims.json` to a new local file. Replace the entries with 2–12 public GitHub repository claims. Each object must have exactly `repo` (owner/name), `metric` (license, default branch, archived, stars, forks, or open issues (includes pull requests)), and `claimed` (string, boolean, or integer appropriate to metric). Do not enter private identifiers. Start in omega_judge; choose new non-existing job directories.

```sh
node gate.mjs start judge-job new.json live
# From a separate terminal in omega_judge while a check is running:
node gate.mjs pause judge-job
# After the original process reports paused and exits:
node gate.mjs resume judge-job new.json live
cat judge-job/result.json
```

External pause is asynchronous; a request late in a run may allow more checks to finish or the job to finish. For a reproducible scheduled pause during check two, give `2` as the final argument to start (choose index below the number of claims):
```sh
node gate.mjs start scheduled-job new.json live 2
node gate.mjs resume scheduled-job new.json live
```
Resumed checks may use previously stored results, as of each source receipt. Start a new run for current facts.

## Recorded receipt review (offline, not live)
In a new terminal:
```sh
cd bound_judge
python3 -B judge.py
python3 -B serve.py
```
Open http://127.0.0.1:8765/ . Four scenarios: untouched original VERIFIED; controlled parsed field change, wrong digest and missing proof UNKNOWN. Clock is fixed to the public receipt time. No network requests during the replay.

## Evidence and limitations
Official npm Omega core and memory 1.17.2 (Apache-2.0) are pinned in lockfile, installed by the user rather than bundled. The deterministic activity handler uses DurableRunController and durable epoch/journal storage. Python uses local tracing and literal URL containment doubles for this bounded judge entry point; no cloud or model claim. The real ALK evaluation was a separate test. Recovery here is orderly pause at a step boundary, not arbitrary process kill, concurrency or exactly-once side effects. Local files are trusted, plaintext, and checked by an unkeyed seal, not authenticated against adversarial replacement. Raw digest binding detects inconsistent bytes and parse, not source authenticity. Both GitHub endpoints share a provider.

No broad production-accuracy claim. On controlled datasets: 120/120 for our method and separate source-aware rule, 48/120 primary-only; separate typed-equality comparison 60/60, our method 60/60, MiniLM 49/60 with a different input interface. No advantage over the simple source-aware rule shown in that cohort.

Public EvidenceGate repository first commits are dated 27–28 December 2026; the standalone bound-receipt and Omega continuation changes were made and tested 30 December. The generic judge task helper was added 1 January 2027. The proposed competition disclosure identifies earlier private work on evidence provenance and fail-closed archive verification; the entrant must confirm it before submission. The entrant retains rights to this standalone code; no license for redistribution of the entrant's code is selected by this file. Dependencies are not bundled and are subject to their own licenses.
