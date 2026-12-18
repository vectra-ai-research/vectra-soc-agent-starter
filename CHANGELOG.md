# Changelog

Pairs with the `vectra-ai-mcp-server` changelog. 1.1.0-rc.2 is the last release handed to a customer; everything below accumulates for the next one.

## Unreleased

- Investigation method (new `vectra-investigator/references/investigation-method.md`): fixed baseline sweep over the entity's full observed window before detection pivots; one recorded answer per kill-chain stage, with `list_triage_rules` under defence evasion; outward pivot from every identity; test a lead when one query can settle it; working ledger that the case is built from; prior-work check with timestamped report names and a what-changed list; second-agent verification pass; coverage self-check before render.
- New rule R8 in the deep-dive workflow: peer comparison before any volume or tunnel claim; general knowledge is not evidence. Renderer enforcement (R8 as a known rule; refusing undispositioned detections, uncited headline figures and unanswered stages) is a server change, not yet done.
- Context durability (method §10 and §11): heavy queries run in subagents that return a fixed shape (finding, queries with row count and cap, facts, controls, unverified) into the ledger; the case is checkpointed at each stage; after a compaction the ledger is re-read before anything else.
- `evals/golden-web01.md`: golden regression case with eight required findings.

### Added
- `vectra-note-writing` skill: formats notes written to Vectra hosts and accounts so they read cleanly in the Vectra UI (layout, length, and the spacing rules the panel needs). Registered in `AGENTS.md`, the README, the skills README, and both bundle scripts.

- `vectra-response` skill: human-in-the-loop response after a TP verdict. Verifies each foothold with read-only Investigate queries before proposing (Azure `Start` versus result rows, Policy denies, `SecretList` versus `SecretGet`, consent scope and type, every sign-in source, inbox rule history), shows one proposal card per action, executes only approved cards through operator-mapped connector tools, verifies, and records a Vectra note. Phase 1: no write connector ships; unmapped actions get a manual step. Registered in `AGENTS.md`, the README, the skills README, and both bundle scripts.

### Changed
- `vectra-investigator` deep-dive: new steps 5b and 6b. The report and brief state the data horizon (`generated` is a full UTC timestamp), the entity is re-checked for newer activity just before cards are shown, and repeated runs are counted in the headline with per-run markers. `vectra-response` step 4b re-checks currency of AWS users, keys and rules before cards. `brief-format.md` allows stated patterns with counts and bans "no activity" without a horizon.
- `vectra-investigator` deep-dive: ends with a brief in the reply (new `references/brief-format.md`): Situation, Timeline, What stands out, How to resolve, Likely benign if. Verdict wording must match the evidence on authorization (an unconfirmed exercise is not a reason to soften the response), and a detection title is never described as an event the operation rows did not confirm.
- `vectra-investigation-report`: states that the rendered HTML outranks a saved "default to Markdown" preference when the user asks for a report; adds a post-render check (warnings, Response plan present) and a delivery step for sessions that cannot open the server's file path. `case-schema.md` documents which server builds render `response`.
- `vectra-investigator` deep-dive: new step 9 loads the report skill when a report is asked for.
- `vectra-response`: step 0 reports the connector's `server_status` and explains plan-only cards before showing them.
- `scripts/update-internal.sh` also installs `soc-response-mcp` from the `internal` branch (read-only until configured; a failure warns and does not block the server and skills update).
- `vectra-investigator`: an entity deep-dive that ends TP now carries response context into the report (step 7): `vectra-response` steps 0 to 4, read-only, with each card's execution state. `vectra-response` gains a connector check (step 0) and the `ready`, `plan-only` and `manual` states; `vectra-investigation-report` documents the `response` block, with a worked example in `examples/oauth-mailbox-response.json`.
- `vectra-investigator`: the `create_entity_note` step now points at `vectra-note-writing`.
- `vectra-investigator`: hands a TP verdict to `vectra-response` when the user asks what to do next.
- `vectra-note-writing`: the example note no longer claims the Key Vault role was granted, secrets were read and logging was disabled. The events show those operations were denied by Azure Policy or listed names only.
