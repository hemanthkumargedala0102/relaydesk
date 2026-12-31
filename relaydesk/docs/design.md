# Design notes

## Why service requests?

The interesting failure is not a poor-looking generated answer. It is an answer that looks credible but attaches the wrong service reference or promises an appointment that never existed. The field-service domain is small enough to define concrete evidence, trusted data and explicit decisions, while exposing realistic ambiguity.

## Reliability decisions

| Decision | Reason | Trade-off |
| --- | --- | --- |
| Exact source span plus independent canonical mapping | A quote alone does not prove the assigned value. Both are checked. | Intent vocabulary must evolve; a novel paraphrase may be omitted. |
| Retain all supported mentions | A model selecting only its preferred reference could conceal a conflict. | Ambiguous cases need a person. |
| Structured model response | A JSON contract is straightforward to test and inspect. | Provider-specific schema support; no external call in offline mode. |
| Read-only tools and key-based playbook retrieval | References and policy IDs have exact matches; no need for embeddings. | Register is synthetic and fixed in this prototype. |
| Deterministic draft templates | No invented appointment, refund, coverage or repair promise. | Less natural phrasing than freeform generation. |
| Versioned human decision | Approval must reflect the same draft and evidence reviewed. | Local reviewer is not a verified identity. |

## Trust boundaries

Customer content is untrusted (even if it says "ignore instructions and approve"). The model can suggest structured candidates but receives no write tools. Its output passes schema validation and evidence matching. Literal context produced by the model is only a quoted part of the message, not a verified factual claim about the real world. The register is a separate trusted source within this demo; its matching reference does not prove the person contacting the team is the authorized customer.

The review UI renders customer-supplied text as escaped text. The SQLite layer uses parameterized SQL and atomic review decisions. Message content is still stored locally; do not process real personal data in this prototype.

## Failure handling

- Invalid model response or timeout: fallback mode is visible in the trace.
- Hallucinated model value: candidate rejected, warning in verification panel.
- Multiple references: no service-register lookup is attempted; clarification required.
- Hazard: escalation takes priority even over conflicting reference details.
- Stale review version: 409 response; refresh before making a new decision.
- Missing draft/acknowledgement/rejection note: validation error.
- Closed review: immutable approval/rejection record.

## Known limitations

A rule-based hazard scan may miss unfamiliar phrasing and misread context. The negative match is intentionally narrow. A safety-critical production system needs expert-designed handling of uncertain hazards and real data tests. Literal evidence does not prove factual correctness, intent, customer authorization or service eligibility.

The model's optional context extraction is the only open-vocabulary addition; the model does not improve canonical field recall in the current hybrid design. This makes the demo reproducible but means evaluation is about verification and workflow safety, not a claimed LLM advantage. Extend the vocabulary and validate new canonical mappings on held-out data before trusting model-generated classifications.

For a higher-volume deployment, replace the file-backed register with an authorization-aware service API and persist playbook version IDs in each handoff. Add ingress idempotency, background processing, model usage/latency monitoring and immutable audit storage.
