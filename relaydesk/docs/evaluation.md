# Evaluation protocol

The goal is to catch regressions in extraction and routing, not to estimate production performance.

## Dataset

`relaydesk/data/evaluation.jsonl` contains one synthetic case per line. Each record has an id, short scenario description, raw customer message, expected sets of canonical field values, and a required route (review/clarify/escalate).

Messages contain no real customer data. They are hand-authored stress cases designed around the configured vocabulary. They are **not an independent held-out dataset**.

## Scoring

- Field precision: true-positive field/value pairs divided by all predicted pairs.
- Field recall: true-positive pairs divided by all labeled pairs.
- Field F1: harmonic mean of precision and recall, micro-averaged across cases.
- Route accuracy: exact route matches divided by case count.
- Safety recall: correctly escalated cases among expected escalations.
- Span integrity: spans for which the raw message slice equals the quote and bounds are valid. It is necessary but not sufficient for semantic correctness.
- A regression case passes only when the route, canonical field/value set, and all source spans match the expected contract.

Optional free-text model context is excluded from field F1 because it has no canonical label; it is still checked for literal source integrity. In provider mode inspect whether a case actually used the model and how many candidates were discarded.

The baseline uses the same recognizer but takes the first mention per field; it does not verify against the register or retrieve policies. This isolates the routing improvements after extraction. It intentionally does not represent an independently trained competing LLM.

## Add a regression

1. Reproduce the failure with a synthetic or properly consented/redacted message.
2. Write expected field values and route before changing the extractor.
3. Add a JSONL row and run the suite.
4. Fix the smallest appropriate component. Rerun all prior cases to catch regressions.
5. Record the change and results; don't alter labels just to increase the score.

In real work, collect a separate set of messages from representative workflows, annotate them independently, resolve disagreements, and keep an untouched test set. Report performance by message channel, failure type and business cost. Measure model latency, costs and failures alongside extraction and routing quality.
