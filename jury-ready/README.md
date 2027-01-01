# EvidenceGate · review claims before a decision
A bounded, read-only public GitHub fact-checking workflow. It provides VERIFIED, CONTRADICTED or UNKNOWN with evidence URLs, retrieval times and response digests. It does not publish, approve a release, place orders, or run an LLM.

**Future AGI Hacks: Research and knowledge work; Track 01 — Best agent for a real job.** This is the isolated standalone candidate for Future AGI Hacks; no main-project source or credentials are included.

## Run from a clean checkout
Requirements: Node ≥22.18, npm, Python ≥3.12, Bash, internet access to the official npm registry and api.github.com for live checks. No API key or account required. This version requires Linux or WSL with `/usr/bin/flock` for safe same-host recovery. macOS and Windows native are not verified for this version.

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
Official npm Omega core and memory 1.17.2 (Apache-2.0) are pinned in lockfile, installed by the user rather than bundled. The deterministic activity handler uses DurableRunController and durable epoch/journal storage. Python uses local tracing and literal URL containment doubles for this bounded judge entry point; no cloud or model claim. The real ALK evaluation was a separate test. Orderly pause remains supported. The explicit recovery command was independently tested with two actual process deaths at handler boundaries, with zero replay of previously completed activity handlers. It safely refuses when job binding, journal, lease, or evidence is uncertain. It does not guarantee recovery from arbitrary crash cuts, multi-host execution, or exactly-once side effects. Local workspace is trusted; unkeyed digests are not adversarial authentication or rollback protection. Raw digest binding detects inconsistent bytes and parse, not source authenticity. Both GitHub endpoints share a provider.

No broad production-accuracy claim. On controlled datasets: 120/120 for our method and separate source-aware rule, 48/120 primary-only; separate typed-equality comparison 60/60, our method 60/60, MiniLM 49/60 with a different input interface. No advantage over the simple source-aware rule shown in that cohort.

Public EvidenceGate repository first commits are dated 27–28 December 2026; the standalone bound-receipt and Omega continuation changes were made and tested 30 December. The generic judge task helper was added 1 January 2027. The submitted competition disclosure identifies earlier private work on evidence provenance and fail-closed archive verification. New private recovery and report-intake work was tested January 2, after the original submission; this candidate would be a later update. The entrant retains rights to this standalone code; no license for redistribution of the entrant's code is selected by this file. Dependencies are not bundled and are subject to their own licenses.

## Technical report review (new bounded intake)

Use the full public repository checkout (including the existing root parser and package-verification modules). After the locked Omega install above, from `omega_judge/intake/prose`:

```sh
python3 -IB prose.py mistake.txt preview-only
python3 -IB prose.py mistake.txt live-error-check --mode public
python3 -IB prose.py clear.txt live-clean-check --mode public
python3 -IB prose.py clear.txt unavailable-source-check --mode outage
```

Preview extracts without approving. Public mode requests only the fixed official GitHub API for explicit named public repositories; it never sends the original paragraph. In the synthetic mistake example, GitHub reported BSD-3-Clause for Werkzeug while the report claimed MIT; the branch assertion was verified, but the report was held. Exit 0 means eligible **for human review only**; exit 2 means HOLD. Failure or missing audit means HOLD. Independent English sentences using explicitly named repositories and supported factual predicates can be extracted; unsupported, quoted, temporal, compound or ambiguous context is held. Retrieval time is obtained from evidence, not inferred past truth. No LLM or legal authorization is involved. Unsupported context may suppress subsequent otherwise parseable statements; no generic prose accuracy claim.

## Explicit process-death recovery (new)

Use the same working folder, job, exact input and source mode; only after the worker dies and the original 32-second activity/run lease has expired. Do not force takeover. For live mode, from `omega_judge`:

```sh
node gate.mjs recover judge-job new.json live
```

Orderly pauses still use `resume`. The frozen-source test can be reproduced on Linux/WSL with fresh job directories (public reads only):

```sh
python3 -u crash.py run1
python3 -u negatives.py neg
python3 samepath.py
# For the stale-source refusal, wait until both the lease and the 60-second evidence limit have elapsed:
node gate.mjs recover neg/test frozen.json neg/expired.json
```

Expected stale-source exit is nonzero; a safe refusal is not a PASS for completing an unavailable job. On the tested Linux host, actual SIGKILL after 1 and 2 completed activities yielded 1+4 and 2+3, zero repeated completed handler calls, byte-identical clean results. In-flight read may be retried. Arbitrary interruption between checkpoints, expired evidence, mismatched state and pre-patch jobs may require a new job; no auto-fallback. See `RECOVERY_AND_PROSE_EVIDENCE.md` for exact scope and comparison.
