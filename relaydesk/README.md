# RelayDesk

An evidence-first customer service handoff agent for a field-service team.

A customer writes a WhatsApp message, sends an email, or leaves a voice note. Before a technician or support operator can act, someone has to find the service reference, understand the symptom, check the register, resolve conflicting information, and draft a reply. RelayDesk turns that work into a reviewable case, keeping the original words next to each extracted fact.

This is a local, single-operator portfolio prototype. It deliberately does **not** send messages, book appointments, diagnose equipment, or change service records.

## Try it

Python 3.11+ is required. No API key is needed for the default offline mode.

```powershell
# Windows PowerShell (from the repository root)
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m relaydesk
```

Open **http://127.0.0.1:8000** in a browser. The first run loads six synthetic cases in a local SQLite database. The API explorer is at http://127.0.0.1:8000/docs.

On macOS/Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m relaydesk
```

A good first case to create:

```text
Hello, this is for SV-1042 at Indiranagar.
Fridge is warm again. Could you send someone tomorrow afternoon?
```

Select an evidence quote to highlight its exact position in the original message. Check the service-register match and playbook sources, edit the suggested reply if necessary, then explicitly acknowledge and approve it. The approval is stored in the audit log, not sent to a customer.

Try this next to see why the routing layer exists:

```text
Uh, it may be SV-2087 or SV-3150. The unit is sparking.
Can you send someone today?
```

It must escalate instead of selecting the first reference or claiming a technician is booked.

## How it works

```mermaid
flowchart TD
    A[Untrusted customer message] --> B[Independent rule extraction]
    A --> C[Optional structured LLM extraction]
    C --> D[Exact evidence and canonical-value verification]
    B --> D
    D --> E[Merge grounded spans and preserve conflicts]
    E --> F[Read-only service register lookup]
    F --> G[Playbook retrieval and deterministic checks]
    G --> H{Route}
    H --> I[Review]
    H --> J[Clarify]
    H --> K[Escalate]
    I --> L[Template acknowledgement and review inbox]
    J --> L
    K --> L
    L --> M[Human edit / approve / reject]
    M --> N[(SQLite case and audit trail)]
```

- **Extraction:** reference, symptom, reported site, requested window and intent. Optional model output uses structured JSON, with a verbatim extra context field for relevant customer wording.
- **Grounding:** every accepted field has an exact source quote and Unicode code-point offsets. Canonical field/value pairs must also match independent evidence; the model cannot override a conflict or a hazard.
- **Tools:** the orchestrator invokes a read-only service register lookup and retrieves playbook rules by stable IDs. No model-controlled database writes or arbitrary tool execution.
- **Routing:** configured positive hazards take precedence; incorrect or ambiguous references, site conflicts, missing symptoms, completed references and conflicting requests are flagged. The draft makes no appointment, price or warranty promises.
- **Approval:** pending cases may be edited, approved or rejected. Explicit acknowledgement is required to approve; rejection requires a reason. Optimistic version checks prevent stale edits; decisions are recorded atomically.

## Optional language model mode

The default pipeline runs completely offline. The model adapter is intentionally optional, so a reviewer can try the repository without credentials and evaluation can run in CI.

Set environment variables in the **same terminal** before starting RelayDesk:

```powershell
$env:RELAYDESK_MODEL_ENABLED = "true"
$env:OPENAI_API_KEY = "your-api-key"
$env:RELAYDESK_MODEL = "gpt-4.1-mini"
.\.venv\Scripts\python.exe -m relaydesk
```

The adapter calls the configured chat-completions endpoint with a strict response schema, separates system instructions from untrusted input, validates returned JSON, and rejects unsupported semantic mappings. Obvious email and phone strings are redacted before an optional remote call. Redaction is **not complete PII anonymization**; only use synthetic text in this demo.

`RELAYDESK_BASE_URL` defaults to `https://api.openai.com/v1`. The endpoint/model must support strict JSON schema responses and the supplied chat parameters. Missing keys, invalid responses, timeouts and provider errors fall back to rules. The UI and trace make the extraction mode visible. Remote calls may cost money. The provider adapter is covered by mock tests; a real provider call has not been verified in this repository.

The model can contribute literal extra context, but cannot broaden the trusted symptom/site vocabulary or decide workflow actions. This is a deliberate safety boundary, not an assertion that a regex extractor generalizes to all customer language.

## Evaluation

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m relaydesk.evaluation --output docs/evaluation-report.json
```

macOS/Linux: substitute `.venv/bin/python`.

The local evaluation uses 28 labeled synthetic cases, including reference mismatches, multiple references, negated hazards, safety precedence, cancellation, an injection attempt, and Unicode source offsets. It measures exact field-value pairs and routing independently.

| Metric | First-mention baseline | Verified workflow |
| --- | ---: | ---: |
| Route accuracy | 13/28 (46.4%) | 28/28 (100%) |
| Exact field F1 | 97.0% | 100% |
| Safety escalation recall | 0/6 | 6/6 |
| Exact span integrity | Not measured | 100% |

These are measured results on a small synthetic regression set, not a claim of real-world or live-model accuracy. The baseline takes the first recognized value per field and routes based on whether a reference and symptom exist. It shares the same extraction vocabulary to isolate the effect of verification and policy checks. The offline pipeline is well suited to this fixture set by design; a separate, representative held-out dataset collected with consent is needed before production usage.

The Evaluation tab runs the same offline suite. See [evaluation report](docs/evaluation-report.json), [evaluation protocol](docs/evaluation.md), and [architecture notes](docs/design.md). To compare a configured model locally, run `python -m relaydesk.evaluation --model --output model-report.json`. This makes external calls; it requires a compatible provider and may incur cost. Review the per-case extractor mode and rejected candidate counts rather than assuming every case used the model.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Local status and model mode |
| GET | `/api/cases` | Recent stored cases |
| POST | `/api/cases` | Process a customer message |
| GET | `/api/cases/{id}` | Handoff and activity log |
| POST | `/api/cases/{id}/decision` | Version-checked save, approve or reject |
| GET | `/api/evaluation` | Run offline regression suite |

Example in PowerShell:

```powershell
$body = @{
  channel = "Chat"
  message = "SV-2087 Whitefield. Water dripping. Send someone Friday morning."
} | ConvertTo-Json

Invoke-RestMethod -Uri http://127.0.0.1:8000/api/cases `
  -Method Post -ContentType application/json -Body $body
```

See FastAPI's interactive docs for request and response schemas.

## Repository layout

```text
relaydesk/
  relaydesk/
    agent.py          # orchestration and deterministic policy routing
    extract.py        # independent extraction and exact evidence validation
    model.py          # optional structured LLM adapter
    tools.py          # read-only service register and playbook tools
    domain.py         # typed handoff, policy and evidence contracts
    store.py          # SQLite persistence and atomic review decisions
    api.py            # FastAPI routes and input validation
    evaluation.py     # baseline comparison and regression metrics
    data/             # synthetic messages, register, playbook and labels
    static/           # browser review workspace (HTML/CSS/JS)
  tests/              # unit, API integration, mocked provider and browser smoke tests
  docs/               # design notes, eval report and demo walkthrough
  .github/workflows/  # CI
  Dockerfile
  pyproject.toml
```

## Docker

```bash
docker build -t relaydesk .
docker run --rm -p 127.0.0.1:8000:8000 relaydesk
```

Storage is ephemeral by default in Docker. Use a writable volume mounted at `/app/.local` if persistence is required. `.env.example` lists supported environment settings and can be passed via Docker's `--env-file` option after configuration. The application itself reads process environment variables, not a `.env` file.

## Scope and next steps

- This is a local, single-user prototype: no authentication, multi-tenant authorization, transport integration, real customer data, or rate limiting. Do not expose it publicly as-is.
- Voice notes are accepted as already transcribed text; audio transcription is not implemented.
- The service register and playbook are version-controlled synthetic JSON; retrieval is deterministic key lookup, not vector search. This small domain does not need vector search yet.
- Rules cover a limited English vocabulary and simple negation. Unknown paraphrases, locations, sarcasm, pronouns and complex negations may be missed. More labeled examples and human review are required; safety detection is not a production safety system.
- The language model uses strict structured output, not autonomous function calling. Explicit read-only tool orchestration is easier to audit for this use case.
- A production implementation would add authenticated reviewer identities, robust privacy controls, provider observability, idempotent ingress, a separate held-out evaluation dataset, stronger hazard handling, and approved outbound integrations.

For a short walkthrough, see [demo guide](docs/demo.md).
