# Three-minute walkthrough

1. Start RelayDesk and open the service inbox. Explain that every message is untrusted, even when it contains instructions addressed to the agent.
2. Open the Orchid Cafe message. Select a source quote to show the exact matched text. Point out the customer/site from the service register (a separate source) and playbook IDs.
3. Open the case with two references. The system does not guess which record to retrieve. Open the inverter case to show that a reported hazard wins over normal service routing.
4. Create a new case with `SV-5066 at Jayanagar. Oven won't start. Friday morning please.`
5. Edit the proposed reply, acknowledge the review, approve, and show the audit record. Explain that nothing was sent; a downstream integration would need its own approval and idempotency controls.
6. Open Evaluation. Discuss why the baseline uses the same extraction vocabulary and why 28/28 synthetic cases is not a real-world accuracy claim.

## Likely engineering discussion

- **Why not ask an LLM to do everything?** Model outputs can be fluent yet unsupported. A separate verification layer provides a predictable contract and a way to measure failure.
- **Why exact lookup over vector retrieval?** The service reference and policy IDs are keys. Approximate matching can return the wrong customer record. Semantic retrieval may be valuable for larger unstructured playbooks, provided the retrieved version and citations are retained.
- **What would you do if quality dropped?** Reproduce the failing case, inspect the trace and source evidence, add a labeled regression example, then change the smallest component and compare metrics.
- **How would you scale it?** Ingress queue, idempotency key, authenticated tenants and reviewers, service API adapter, distributed storage, timeouts/observability, and held-out evaluations.
- **How does the model add value?** Structured extraction and literal context provide a model integration surface, while deterministic ground checks prevent unverified model values from changing high-impact routing. The current offline tests do not prove a live-model improvement.
- **What if a user adds a new claim while reviewing?** Reviewer edits are explicitly manual, version checked and logged. A human can still make incorrect edits; production should include additional review controls for high-risk claims.
