# HR Webhook Integration Layer

A webhook receiver and integration layer across three HR platforms — HiBob, Ashby, and Remote — built to demonstrate one specific thing: these three platforms disagree about what a failed webhook delivery means, and an integration built against any one of their failure models is silently wrong for the other two.

---

## The honesty note (read this first)

**Only Remote provides a public sandbox.** The code for it is written to make real API calls to `gateway.remote-sandbox.com`: logging in with OAuth2, fetching a country's employment JSON schema, and creating an employment record (gated behind a dry-run flag that's on by default). That needs your own sandbox login. This repo has no record of a run with one, so treat the live calls as untested.

**HiBob and Ashby have no public sandbox.** Neither exposes a hosted environment an outside developer can register against. For both, the request-building and response-checking logic in this repo (`receiver/platforms/ashby_client.py`, `receiver/platforms/hibob_client.py`) is written from each platform's public docs. Its tests use made-up answers, not a live account. The example webhook messages in `receiver/simulators/` are built from those docs too.

Nowhere in this project is a simulated call presented as a live one. If you're reading the code and it's not obvious which is which from the file it's in, that's a bug in the comments — file an issue against yourself and fix it. See `RESEARCH.md` for exactly what's sourced from where.

---

## What it does

- **Verifies three different webhook signature schemes correctly, separately.** Remote (HMAC-SHA256, hex, over `raw_body + ":" + timestamp`), Ashby (HMAC-SHA256, hex, `sha256=` prefix, over raw bytes), HiBob (HMAC-SHA512, base64). No shared "generic HMAC verifier" — see `receiver/signatures.py`'s docstring for why that abstraction was tried and reverted.
- **Dedupes by event ID, and separately, by fan-out.** A durable SQLite queue means a literal redelivery is a no-op. A second layer handles Ashby's `candidateHire` also firing `applicationUpdate` and `candidateStageChange` for the same hire — three event IDs, one `applicationId`, one downstream run. Earlier messages about the same application, such as a move to interview, are kept separate. It holds when all three arrive at the same moment.
- **Has one table for identity, never matched by email.** `receiver/person_mapping.py` is tested, but the receiver doesn't use it yet: canonical ID, one row per human, every platform ID hangs off it, with a `merged_into` chain for the case where two records turn out to be the same person.
- **Talks to each platform through a wrapper that encodes what actually breaks integrations.** Ashby's `success: false`-inside-a-200. HiBob's WAF lockout on retried auth errors. Remote's per-company (not per-token) rate limit.
- **Has the steps for one hire.** Fetch Remote's JSON schema for the country → validate → create the employment in the sandbox. Dry-run by default. An idempotency key made from `(event_id, target_system, operation)` stops the same hire being created twice. Tested against a pretend Remote. Nothing starts these steps yet.
- **Refuses what it can't check.** If a platform's webhook secret is missing or blank, its messages get a 503 and go no further.
- **Demonstrates the failure-philosophy disagreement directly.** `receiver/failure_demo.py` sends an unsigned request for each platform to a real local server that always returns 500, then lays out — clearly labeled OBSERVED vs. DOCUMENTED — what each platform actually does next. Run it; the terminal output is the point.

---

## Wins

**Three signature schemes, implemented separately on purpose.** The temptation to write one `verify_signature(algorithm, ...)` helper is real and was deliberately not acted on — see the DEVLOG entry on why. Each platform signs a different thing over a different encoding; collapsing that into one function hides exactly the detail an integration engineer needs to see.

**The Ashby fan-out is handled and tested, not just described.** `tests/test_queue_dedupe.py::test_ashby_fan_out_collapses_to_one_run` sends all three real event shapes through the actual queue and asserts exactly one comes out `queued`. The other two are recorded (for audit — nothing is silently dropped) and marked as fan-out skips.

**Auth errors halt. They never retry.** `hibob_client.py` and `ashby_client.py` both raise a dedicated `*AuthError` on 401/403 that nothing in this codebase catches and retries. Tests check that each sends a refused login once. This is the one design decision repeated in three places (the two clients, and the DEVLOG entry explaining why) because getting it wrong doesn't just fail one call — a retry loop against a WAF-fronted auth failure can lock out every automation sharing that source IP.

**The failure-philosophy demo does something real.** It doesn't just print a table — it starts an actual local HTTP server, sends it real requests, and shows the real 500 that comes back, before explaining what each platform's real infrastructure does with that response. The distinction between what was just observed and what's documented from public sources is printed inline, not buried in a comment.

**35 unit tests, stdlib only.** Signature verification (valid, tampered, missing-header and missing-secret cases for all three platforms), queue dedup (exact redelivery, fan-out collapse, independent events), person-mapping (creation, lookup by any platform ID, merge-chain resolution), settings, the three platform clients, and the hire flow. The clients and the hire flow are tested with made-up answers. `python -m unittest discover -s tests` — no install step.

---

## Constraints

**HiBob's exact WAF lockout number is asserted, not verified.** The 50-failures-in-10-seconds / 5-minute-block figure comes from the project brief, not from HiBob's public docs, which don't publish that specific threshold. Stated plainly in `RESEARCH.md` and in `hibob_client.py`'s docstring — the defensive design (never retry an auth failure) is correct regardless of the exact number, but the number itself isn't independently confirmed.

**The n8n workflows are a design sketch. They don't work yet.** `n8n/workflows/*.json` show how the pieces are meant to connect: the receiver checks each message, then n8n decides what happens next. They have never been run, and four things are missing:

- The two addresses they call on the receiver, `/internal/hire-flow` and `/internal/person-mapping/upsert`, don't exist.
- They look for the receiver at a computer named `receiver`, and `docker-compose.yml` doesn't set one up.
- Nothing passes messages from the queue to n8n.
- Ashby's hire message has no country in the form the hire flow needs, so something has to add it.

**One gap in the "never twice" check.** The hire flow notes that a hire is done after Remote answers. If the program crashes between the two, the note is never made, and a second try would create the person again. Closing that gap means checking with Remote before trying again.

**The JSON Schema validator in `hire_flow.py` is a deliberate subset.** It checks `required` fields and top-level `type` matches — no `$ref`, no nested composition, no format validators. A full implementation is a solved problem (the `jsonschema` package); reimplementing it badly would be worse than reimplementing a known-partial version and saying so.

**Remote's write window isn't modeled with its own guard yet.** The hire flow creates an employment before any invite step exists in this project, so it never hits the "can't edit after invite" wall in practice — but a fuller build would need its own "has this person already been invited" check before calling update, because Remote's API error on a post-invite change doesn't explain why it failed. Documented in `RESEARCH.md`, not yet built.

**No live demo for Ashby or HiBob, by design, not by omission.** There's nothing to point a browser at for either — see the honesty note above.

---

## Roadmap

1. **A queue worker.** `receiver/queue.py` has `next_queued()` ready to be polled; there's no long-running worker process consuming it yet, so messages wait in the queue and nothing starts the hire flow. A real worker loop is the natural next piece.
2. **The Remote pre-invite guard.** Check person-mapping status before attempting any post-creation update, and fail with a clear message rather than relying on Remote's error text.
3. **Finish the n8n workflows**, starting with the four missing pieces under Constraints, then run them and record it.
4. **A `jsonschema`-backed validator**, if this project ever needs to validate against a Remote schema with real composition or `$ref` — flagged here rather than added quietly, since it'd be the first external dependency in the receiver.

---

## Running it

### The receiver + tests (no external dependencies)

```bash
cd hr-webhook-integration-layer
cp .env.example .env   # fill in what you have; the receiver reads it when it starts

python3 -m unittest discover -s tests -v      # 35 tests, stdlib only
python3 -m receiver.failure_demo               # the centerpiece — run this first
python3 -m receiver.app                         # starts the receiver on :8787
```

The receiver and every platform wrapper are pure Python standard library — `http.server`, `hmac`, `hashlib`, `sqlite3`, `urllib` — the same "no external dependencies" choice made in `posthog-cs-health-intelligence/`. Nothing to `pip install`.

### The hire flow, live against the Remote sandbox

There's no command for this yet. It's the function `run_hire_flow` in `receiver/flows/hire_flow.py`, waiting for the queue worker on the roadmap.

It needs a real `REMOTE_CLIENT_ID` and `REMOTE_CLIENT_SECRET` from the Remote sandbox partner dashboard in your `.env`. With `DRY_RUN=true` (the default), it fetches the real schema and validates against it, then logs the employment payload it *would* send without sending it. Set `DRY_RUN=false` only once you're deliberately ready to write to the sandbox.

### n8n (self-hosted, Docker)

This opens n8n so you can look at the two workflows. They won't run through yet. Constraints says why.

```bash
export N8N_ENCRYPTION_KEY=$(openssl rand -hex 32)
docker compose up -d
# UI at http://localhost:5678 — import n8n/workflows/*.json
```

To register a webhook URL with any of the three platforms during development, point ngrok at the receiver (port 8787), and never at n8n. The receiver is the only part that checks a message is real. Set that platform's webhook secret first. **Free ngrok is fine for local development only.** Its URLs are unauthenticated by default and rotate on restart — pointing a real HR data flow at one, even briefly, is a real exposure, not a shortcut. Don't use it against anything production-adjacent.

### The JSON files, explained

JSON is a plain way to write lists and labels that programs can read. It can't hold comments, so here's what's inside.

**`fixtures/`** holds saved example messages, one per file. All the people in them are made up. Take `ashby_candidate_hire.json`:

- `action`: what happened. Here, someone was hired.
- `webhookId`: this message's own ID. The queue uses it to spot the same message sent twice.
- `createdAt`: when it was sent.
- `data.application.id`: the job application. All three of Ashby's messages about one hire share it, and that's how we know they belong together.
- `data.candidate`: the person.

The other systems say the same things with different labels:

| | What happened | The message's own ID | When | The details |
|---|---|---|---|---|
| Ashby | `action` | `webhookId` | `createdAt` | `data` |
| HiBob | `type` | `uuid` | `timestamp` | `payload` |
| Remote | `type` | `id` | `created_at` | `data` |

Files ending in `_ping.json` are test messages, sent when a webhook is first set up. The receiver answers them and does nothing else.

**`n8n/workflows/`** holds two flowcharts for n8n. Each has `nodes` (the boxes, with their settings and a note) and `connections` (the arrows between them).

- `hr-webhook-intake.json` takes a message that's already been checked, and sends it one of three ways, depending on where it came from.
- `hire-flow-manual-trigger.json` makes up a person and runs the hire steps when you press a button.

Neither has been run. Both call addresses on the receiver that don't exist yet.

### The empty `__init__.py` files

They tell Python "this folder holds code you can use". That's their whole job, so they stay empty.

### Fixtures

`fixtures/*.json` are static, synthetic copies of what `receiver/simulators/` generates — useful for manually posting a signed request with `curl` without writing Python, or for importing directly into an n8n workflow as test data. No real person, company, or job posting appears anywhere in this repository.

---

## Stack

- **Receiver + platform wrappers:** Python 3, standard library only.
- **Workflow layer:** n8n, self-hosted via Docker, workflow JSON committed to this repo.
- **Storage:** SQLite (durable queue, person-mapping table, idempotency ledger).
- **Local tunnelling:** ngrok, dev-only.
- **Remote:** written for its public sandbox, with no recorded live run. Ashby and HiBob are documented-payload simulators — see the honesty note above and `RESEARCH.md`.
