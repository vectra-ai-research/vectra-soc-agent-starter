---
name: vectra-response
description: Turns a Vectra investigation verdict into surgical, human-approved response actions for Entra ID, Microsoft 365, Azure control plane, AWS and endpoint. Verifies what actually happened before proposing anything (an Azure write that Policy denied needs no undo), shows one proposal card per action ranked smallest-first, waits for approve / skip / dry-run on each, executes only through a configured connector tool, re-reads the target to verify, and records the outcome as a Vectra note. Use after a TP verdict when the user asks what to do, how to contain, remediate or respond, or asks to revoke sessions, remove a consent, delete an inbox rule, rotate keys or kill a process. Does not decide the verdict (vectra-investigator does) and never acts without explicit approval.
---

# Vectra response

The investigation found something real. This skill proposes the **smallest
effective action** for each foothold, asks before each one, and proves the
result. It replaces "isolate the host" and "disable the account" as reflexes.

Status: **phase 1.** The verify steps and proposal cards work today with the
Vectra MCP alone. Execution needs a write connector per plane; until the
operator configures one, a card carries the manual step instead of a tool
call. Permission names and API paths in the catalog are marked *validate*
where they have not been run in a lab.

| Need | Reference |
|---|---|
| Proposal card template and approval rules | [`references/proposal-card.md`](references/proposal-card.md) |
| Read-only verify queries (run before every card) | [`references/verify-queries.md`](references/verify-queries.md) |
| Action catalog (E, M, Z, W, H rungs) and connector mapping | [`references/action-catalog.md`](references/action-catalog.md) |
| Detection type to proposed actions | [`references/detection-map.md`](references/detection-map.md) |

## Preconditions

1. A verdict exists: TP-Low or TP-High from `vectra-investigator`. With
   Need-more-data, go back and close the gap; do not propose containment.
2. `get_active_profile` names the tenant you investigated. Vectra IDs are
   tenant-scoped; a stale ID resolves to a different entity.
3. Read the entity's existing notes and assignment. If an analyst or MDR
   holds the assignment, say so on every card and propose a note, not an
   action, unless the user confirms they own the response.

## The cycle

Run once per entity. Steps 0 to 4 are read-only.

0. **Check what can execute.** Before any card, record which response
   connectors this session has, per plane (Entra, M365, Azure CP, AWS,
   endpoint): look for the mapped tool names (operator context) in the tool
   list, and call the connector's status tool where it has one
   (`server_status` reports read-only mode and the kill switch). That gives
   every card one **execution state**:

   | State | When | Card shows |
   |---|---|---|
   | `ready` | The mapped tool is present and writes are enabled | The tool; approval in chat executes it |
   | `plan-only` | The tool is present but writes are off, or Response mode is plan-only | The dry-run request and live state; no approve |
   | `manual` | No tool for that plane | The exact manual step; live state marked `history` or `not verified` |

   **Tell the user the connector's state before the cards.** Call the
   connector's `server_status` first and say what it returned in one
   line: mode, whether writes are enabled, kill switch. If every card is
   `plan-only`, say why (for example "connector mode is read-only, kill
   switch on") and who changes it: it is a setting on the connector
   (`SOCR_MODE`, `SOCR_KILL_SWITCH` in its client config), not on the
   user's Vectra or tenant account. A user with respond access who sees
   no live approve control otherwise assumes something is broken. In a
   report, cards never carry a live approve control; approval happens in
   this chat.

   A missing connector is never a reason to drop a card. The card still says
   what to do, with the manual step.
1. **Collect footholds.** From the entity's detections, list each concrete
   thing the attacker holds or changed: a session, a consented app, an inbox
   rule, a key, a role, a process. Note every source IP, not only the one the
   first detection names.
2. **Verify the outcome** with [`verify-queries.md`](references/verify-queries.md).
   A detection can fire on an attempt. For each foothold record: did the
   operation succeed (the terminal result row, never the `Start` row), what
   exactly was touched (`SecretList` is names, `SecretGet` is values), and who
   else is affected. **Drop any foothold the evidence does not support** and
   say why.
3. **Pick the rung.** Map each surviving foothold to an action with
   [`detection-map.md`](references/detection-map.md) and
   [`action-catalog.md`](references/action-catalog.md). Smallest effective
   action first; offer the reversible alternative next to any irreversible one.
4. **Order the cards.** Cut the identity provider first (sessions, consent),
   then the persistence (rules, apps, roles), then the data-plane secrets
   (keys). Revoking a cloud role while the Entra session is live lets the
   attacker re-assume it.
4b. **Re-check currency.** Live state ages in hours. Immediately before the
   cards, re-read the newest detection time for the entity and the state of
   every AWS user, key, role session and rule your plan depends on. A foothold
   created after your first read (a second IAM user and key from a later run)
   gets its own card; a card whose target has changed is re-verified, not
   shown from memory. State the data horizon on the card list.
5. **Show the cards** ([`proposal-card.md`](references/proposal-card.md)) and
   **stop**. Wait for an answer per card: approve, skip, or dry-run.
6. **Execute** an approved card with exactly one connector tool call. No
   connector configured: give the manual step and wait for the user to
   confirm it is done.
7. **Verify** by re-reading the target's live state (grant gone, rule gone,
   key `Inactive`, process absent). A failed verification is reported as
   failed, never retried silently.
8. **Record** one Vectra note per entity, formatted per `vectra-note-writing`,
   listing **Actions taken** (who approved, when, tool, verification result,
   undo step) separately from **Proposed, not taken**.

## Called from an investigation

When `vectra-investigator` reaches a TP verdict on an entity deep-dive, it runs
steps 0 to 4 here and stops. The result goes into the investigation report's
`response` block (see the report skill's `case-schema.md`), one entry per card
with its execution state, plus every **Not proposed** line with its evidence.
Dry runs are allowed for live state; nothing executes. Execution only starts
when the user asks for it, in this skill's own cycle, one card at a time.

## Plan-only mode

When the operator sets **Response mode: plan-only** (a demo, a tabletop, a
tenant you must not change), run the whole cycle but never execute:

- Steps 1 to 5 run as normal. Every card's pre-check comes from the
  connector tool called with `dry_run: true`, so the card shows the exact
  request and the live state, not a description.
- An approval runs the dry-run again and reports it as **planned**, never as
  done. Do not call any tool with `dry_run: false`, even if the user insists;
  say the mode is plan-only and who can change it.
- Make no Vectra writes: no notes, no assignments, no workflow changes. An
  assignment starts metrics timers.
- End with the response plan summary from
  [`proposal-card.md`](references/proposal-card.md#response-plan-summary)
  instead of the note.

The connector's own guards (read-only mode, kill switch, protected list)
still apply. A refusal from one of them is shown as it came back; it is
evidence that the guard works.

## Hard rules

- **No approval, no action.** A yes to one card is not a yes to the next.
  A numbered batch is allowed only for reversible cards the user lists.
- **Irreversible actions** (key regeneration, deletion, process kill) are
  approved individually, after the pre-action state is captured in the chat
  and in the note.
- **Protected objects.** If the target is on the operator's protected list
  (break-glass accounts, the response app itself, Microsoft first-party
  service principals, domain controllers, crown-jewel resources), refuse
  the card and escalate.
- **Evidence on every card.** A detection ID plus the event field and time
  that justify it. No evidence, no card.
- **Scope cap.** At most three targets per entity per run without an extra
  confirmation.
- **No generic tools.** Never execute a response through a "run any API" or
  shell tool when a one-verb connector tool is configured. Where only a
  general tool exists (AWS SSM, a CLI MCP), show the exact command on the
  card and get approval for that command.
- **A report never executes.** A card in a rendered report has no live
  approve control; approval happens in the session.
- **Say what you could not check.** Live state you cannot read without a
  connector (current grants, current rules) is a pre-check marked
  *not verified*, not an assumption.

## Operator context this skill reads

From the request or the host's project instructions (see `AGENTS.md`,
Operator context). Never inferred.

- **Connector mapping:** which tool executes each action ID, for example
  `E1: entra_revoke_sessions`. Unmapped actions get a manual step.
- **Protected objects:** names or IDs the skill must refuse.
- **Response mode:** `execute` (default) or `plan-only`. See Plan-only mode.
- **Approval policy:** default is per-card approval. Any auto-approve rule
  must be stated by the operator and named on the card it applies to.

## Hand-offs

- Verdict and evidence: `vectra-investigator`.
- New SQL beyond the verify recipes: `vectra-hunt`.
- Note formatting: `vectra-note-writing`.
