# EvidenceGate: actual bounded recovery and report-review evidence

Prepared January 2, 2027. These are developer tests on public GitHub facts, not a universal security guarantee or a real business action.

| Test | Previously submitted | Candidate |
|---|---|---|
| Scheduled stop/restart | 2 retained + 3 new, exact result | Existing behavior preserved; original judge helper 2 retained + 2 new, exact |
| Actual SIGKILL after two completed | Two journaled, original resume refuses missing seal | 2 retained + 3 new, zero repeats, byte equal clean output |
| Actual SIGKILL after one completed | Not previously tested | 1 retained + 4 new, zero repeats, byte equal clean output |
| Invalid recovery inputs and active ownership | Not previously evaluated for crash recovery | 15 recovery and 6 orderly-pause checks refused safely |
| Ordinary paragraphs, eligible facts | Dated intake: 0/6 (format mismatch) | 6/6, exact typed binding |
| Ordinary paragraphs, unsupported/false | 0/16 accepted | 0/16 accepted, 15 abstained; 5 verified, 1 contradicted |
| Ordinary paragraphs, valid items | 5/5 blocked by format mismatch | 0/5 wrongly withheld on this small test |
| Missing captured source control | — | 2 UNKNOWN, HOLD |

The recovery test used fresh captured metadata, same evidence in interrupted and clean runs, and actual external SIGKILL exit -9 at handler boundaries. Clean and recovered output SHA256: 3952d5cda9cbddbc45e180e73543c32629c81f3d5f66934aaa77e0e7e989c2f5. Evidence lease was 32 seconds and source lifetime 60 seconds; safe refusal may occur when either constraint cannot be satisfied. The two official native stale-run redispatch checkpoints were observed in the logs. Existing pause evidence remains separately qualified as orderly.

The prose test used 4 developer-authored synthetic paragraphs, 21 pre-labelled units; 6 eligible supported types, 5 true facts, 1 false, 15 unsupported/ambiguous. The old comparison is the dated explicit-source intake applied to the same ordinary paragraphs, **not** the old root parser's native input and not a head-to-head competitor score. Both official GETs share a provider. The test is small and not blinded. No paid model, hidden benchmark, actual outage or external action. The report viewer supplies source and timestamp so a human can make the decision. No guarantee for free-form text, general facts, historical sources, semantic inference, hostile local storage, arbitrary process cuts, or production authorization.

Reproduce with the README commands; the original application scope and approved video remain accurate for orderly recovery. The new features are additional candidate evidence.
