# The case file

One JSON document, passed to the `render_investigation_report` MCP tool as
text. The tool validates it and refuses anything it cannot render faithfully —
a report that renders wrong is worse than one that does not render, because
nobody notices.

A rejection comes back as `rendered: false` with the offending field named,
not as an error. Fix that field and call again.

Only five fields are required. Everything else is omitted from the output when
absent, so a thin investigation produces a short report rather than a padded
one.

## Required

| Field | Type | Notes |
|---|---|---|
| `schema` | int | Must be `1` |
| `entity.name` | string | The entity the report is about |
| `tenant.label` | string | e.g. `109796245472.ew1`. **Refused if missing** — see below |
| `verdict.code` | string | `TP-High`, `TP-Low`, `BTP`, `Need-more-data` (`NMD` accepted) |
| `answer` | string | One sentence. Warns above ~90 words |
| `next_action` | string | What to do now |

`tenant.label` is required rather than optional because entity and detection
IDs are tenant-scoped, and the ID ranges overlap between tenants. A report
citing `account 3553` with no tenant recorded does not fail when read against
the wrong tenant — it resolves to a different real account and reads as
correct. That is the one failure mode worth blocking at the schema level.

## Expected: `decisions` — the reviewable tree

Not in the required list only because case files predate it, and omitting it
warns rather than refuses. **Write it on every report.** It is the difference
between a conclusion and an argument.

The problem it solves: an analyst reading a report can reject the verdict, and
nothing else. There is nowhere to say *"I disagree with the third step."*
Node IDs give disagreement an address that survives into a ticket.

```jsonc
"decisions": [
  {
    "id": "D1",                          // unique; how a reviewer cites it
    "question": "Is the Hidden HTTPS Tunnel real C2, or a sanctioned tunnel?",
    "concluded": "Real C2",
    "confidence": "high",                // high | moderate | low
    "load_bearing": true,                // remove it and the verdict changes

    "because": ["121 sessions to one external IP inside 2.5 hours",
                "653 KB in against 29 KB out — asymmetry consistent with tasking"],
    "rests_on": ["19768", "get_detection_history"],

    "considered": [
      { "alternative": "Sanctioned VPN or update service",
        "rejected_because": "the domain has no corporate association and the destination is in no known vendor range" }
    ],

    "would_change_if": "The destination resolves into a sanctioned SaaS or CDN range, or IT confirms an approved tunnel",

    "depends_on": [],                    // parent IDs — makes it a tree
    "satisfies": ["R2"]                  // workflow rule IDs, for coverage
  }
]
```

### The floor

Four things are **refused**, not warned. Together they are the minimum a
report has to clear before it can be written at all.

| # | Requirement | Because |
|---|---|---|
| 1 | `would_change_if` on **every** node, non-blank | A judgement whose author cannot name what would overturn it was an assumption. It is also what turns "I disagree" into "go and check this specific thing" |
| 2 | `rests_on` non-empty on **every** node | A judgement a reader cannot trace to a detection or a tool call is an opinion |
| 3 | At least one node marked `load_bearing` | Otherwise the verdict never says what it rests on, which is the first thing a reviewer needs |
| 4 | **Every** rule `R1`–`R7` carrying a status | An undeclared rule is indistinguishable from a skipped one |

**Why these are refusals and not advice.** One entity, two reasoning layers,
identical prompt. One layer produced a two-node tree and satisfied
`would_change_if` on 2 of 2 nodes — the only field that was refused — and 0 of
2 on `rests_on`, `load_bearing` and `satisfies`, all of which merely warned.

> **Refusals get complied with. Warnings get ignored.**

That is not a criticism of a model. A refusal blocks the task, so the agent
fixes the named field and calls again; advisory text costs nothing to skip. It
does mean a *guarantee* has to be a refusal. A customer picks their own
reasoning layer, and two customers on two layers must not get reports of
incomparable quality — so the minimum is enforced in the server, where no
reasoning layer can negotiate with it.

Each refusal names one thing to fix and fixing it advances to the next, so the
repair loop converges: four named fixes take a bare node to a renderable one.

**None of this requires the investigation to be good.** Depth of insight stays
variable across layers and no schema changes that. The floor guarantees
something narrower and still worth having: every report is decomposed,
traceable, and explicit about its own gaps.

### Also refused (structural)

| Refused | Because |
|---|---|
| a node with no `id`, `question` or `concluded` | |
| a duplicate `id` | two judgements cannot answer to one name |
| `confidence` outside `high`/`moderate`/`low` | |
| `depends_on` naming an unknown node, or itself | |
| a dependency **cycle** | a reviewer following `depends_on` must reach a start |
| a `considered` entry with no `rejected_because` | an alternative with no rejection reason is decoration |
| `satisfies` naming something outside `R1`–`R7` | |
| `because` / `rests_on` / `depends_on` / `satisfies` given as anything but a list | |

### Warned

| Warned | Because |
|---|---|
| more than four `load_bearing` nodes | if most of the tree is load-bearing the grading says nothing |
| a `load_bearing` node at `low` confidence | the verdict rests on something soft, and that belongs in front of the reader |
| no `decisions` block at all | every pre-tree case file still renders — but a report with no tree states a verdict without showing the judgements behind it |

Confidence is three values rather than a percentage on purpose: a model asked
for a number will produce one, and it will mean nothing. The useful question a
reviewer asks is *"should I spend my attention here"*, which has three answers.

> **R8 (peer comparison) and the renderer.** The server's rule set is still
> R1 to R7: a `satisfies` or `coverage` key of `R8` is refused as unknown.
> Until the server lists R8, record the peer comparison in a decision node (in
> `rests_on`, as evidence rows) and name it in the `answer` or `sweep`, without
> tagging `R8`.

## Expected: `coverage` — which workflow rules ran

The seven numbered rules in
[`workflow-entity-deep-dive.md`](../../vectra-investigator/references/workflow-entity-deep-dive.md)
are the ones that separate a thorough investigation from a shallow one. The
report accounts for **every one**, because *"I followed the workflow"* is
unverifiable and *"R3 not run"* is a fact a reviewing analyst can act on.

The table is **derived**, not written twice: tag decision nodes with
`satisfies`, and use `coverage` only for rules that produced no node — which
is how a rule you deliberately skipped gets to say so.

```jsonc
"coverage": {
  "R3": { "status": "done",    "detail": "1 of 1 negative findings has a control query" },
  "R4": { "status": "partial", "detail": "3 gaps attempted, 0 closed" },
  "R2": "not run"                        // a bare string is accepted
}
```

`status` is `done`, `partial`, `not run` or `n/a`. **A rule with neither a
`satisfies` tag nor a `coverage` entry is refused** — the case file will not
render until every rule carries one. `not run` and `n/a` are perfectly good
answers; silence is not, because silence is indistinguishable from a rule that
ran and found nothing.

An explicit `coverage` entry outranks a `satisfies` tag for the same rule, so
use `coverage` to correct or qualify what the tags imply.

**A rule you did not run is reported, not omitted.** A report saying
*"R2 — not run"* is more trustworthy than a better-researched one that stays
quiet about what it skipped.

## Optional

```jsonc
{
  "entity": {
    "kind": "host",              // host | account
    "id": 107074,                // tenant-scoped, hence tenant.label above
    "ip": "192.168.150.100",
    "note": "10 detections"      // free text for the subtitle line
  },
  "tenant": { "url": "https://109796245472.ew1.portal.vectra.ai" },
  "generated": "2026-09-02T18:00Z",   // full UTC timestamp: when the data was read, not just the date

  "headline": [                  // three works well; more crowds
    { "value": "4", "label": "hosts in the chain",
      "detail": "two found only by sweeping" }
  ],

  "composition": "Prose. Why the detections together mean more than separately.",

  "diagram": {
    "nodes": [
      { "id": "piper",           // unique; referenced by edges
        "label": "Piper-desktop",
        "sublabel": "192.168.150.100",
        "role": "subject",       // subject|attacker|victim|external|identity|infra
        "column": 1 }            // optional override; normally omit
    ],
    "edges": [
      { "from": "piper", "to": "deacon",
        "label": "SMB stage 16:01",
        "kind": "dashed",        // dashed = inferred or unproven
        "back": true }           // return path; routed below the diagram
    ]
  },

  "identities": [
    { "name": "adam_admin@fictotech.com",
      "id": 3575,
      "surfaces": ["kerberos", "o365", "entra_principal", "aws"],
      "privilege": "Low (2)",    // free text; quote the level and category
      "home": "fictotech.com",   // probable_home, or the forest/tenant
      "role": "compromised",     // compromised|used|targeted|owner
      "note": "One credential, four control planes." }
  ],

  "persistence": [
    { "mechanism": "OAuth application grant",
      "surface": "entra_principal",
      "provenance": "19839",
      "survives": ["password reset", "session revocation"],
      "removal": "Revoke the application grant in Entra ID." }
  ],

  "timeline": [
    { "time": "28 Aug 16:05",    // any string; displayed as given
      "title": "Reverse shell back from Deacon-desktop",
      "lane": "Lateral movement",
      "provenance": "19794",     // detection id or tool name
      "detail": "Longer explanation.",
      "grade": "decisive",       // decisive|supporting|context|ambiguous
      "also_seen_as": "detection 19834 on account 3575" }
  ],

  "established":  [ { "claim": "...", "evidence": "..." } ],
  "sweep":        [ { "claim": "...", "evidence": "..." } ],
  "ruled_out":    [ { "claim": "...", "evidence": "..." } ],

  "gaps": [
    { "question": "Is Deacon-desktop compromised, or only targeted?",
      "outcome": "CLOSED",       // CLOSED|NO DATA|BLOCKED|OUT OF REACH
      "detail": "One entity lookup. Urgency 100, eight detections." }
  ],

  "next_steps": [ { "title": "Deep-dive dc2-aws-us-west-01", "why": "..." } ],

  "evidence": [
    { "id": "19794", "what": "4444 session direction Deacon to Piper",
      "source": "get_detection_details", "grade": "decisive" }
  ]
}
```

Any key beginning `_` is ignored, so `_comment` is a safe place for a note to
the next reader of the case file.

## Optional: connecting cases, completeness, and leads

Three additions for investigations that span more than one case. All are
optional, and a case file without them renders as before.

> **Server version.** These fields ship in server 1.0.1. Earlier builds,
> including the `1.0.1-rc.1` tag, ignore unknown fields without a warning, so a
> case file using them renders *without* them rather than failing. The internal
> channel does not change its version string, so confirm by rendering
> `examples/connected-credential-replay.json` and checking that the sections
> appear.

### `completeness` on evidence rows

How much of a query's answer the investigation actually saw. It is a different
axis from a gap `outcome` (what was done about a question) and from `coverage`
(which workflow rules ran).

```jsonc
"evidence": [
  { "id": "E1", "what": "...", "grade": "decisive",
    "completeness": { "state": "complete", "returned": 62, "total": 62 } },
  { "id": "E2", "what": "...", "grade": "supporting",
    "completeness": { "state": "partial", "reason": "row_cap", "returned": 1000 } },
  { "id": "E3", "what": "...",
    "completeness": { "state": "unknown", "reason": "timeout" } }
]
```

`state` is `complete`, `partial` or `unknown`. `reason` is required unless the
state is `complete`: `row_cap`, `timeout`, `lookup_error`, `wrong_time_slice`,
`outcome_conflict` or `other`. `returned`, `total` and `detail` are optional;
`total` is often unknown because a cap hid it. Gaps may carry an `evidence`
list of the evidence ids they rest on.

A Completeness column appears in the evidence table only when at least one row
carries the field.

### `connections`

Which other cases this one is linked to, and the facts that link them. The case
file's own `verdict` is the **combined** verdict for the connected set.

```jsonc
"connections": {
  "basis": "Linked by shared infrastructure and client behavior, not by time.",
  "related": [
    { "entity": "Second instance key", "tenant": { "label": "example-tenant.us1" },
      "verdict": "TP-High", "reference": "investigation_1000002" }
  ],
  "bridge": [
    { "kind": "infrastructure", "fact": "Same external source `203.0.113.50`", "provenance": ["E1", "E2"] },
    { "kind": "behavior", "fact": "Same client fingerprint", "provenance": ["E2"] },
    { "kind": "temporal", "fact": "Same 48 hours", "provenance": ["E1"] }
  ]
}
```

`kind` is `infrastructure`, `identity`, `account`, `behavior` or `temporal`.
**Time proximity alone does not link two cases.** A `temporal` fact may be
recorded, but it never counts toward the minimum of two distinct non-temporal
kinds.

Renders as "Why these cases belong together", above the decision tree.

### `leads`

Something seen during the work and deliberately **not** attached to the chain.
`ruled_out` holds rejected hypotheses; a lead is still open. It is the guard
against merging two cases because they sit near each other.

```jsonc
"leads": [
  { "id": "L1", "title": "Snapshot discovery denied from a second address",
    "time": "13 Mar 03:48", "provenance": ["9000003"],
    "why_separated": "No matching key, source IP or corroborating row.",
    "would_link_if": "A re-run for the right time slice shows a matching key." }
]
```

`would_link_if` is the sibling of `would_change_if`: a lead with no stated link
condition is a loose end. Leads render after the sequence and are excluded from
the diagram and the headline figures.

## Optional: `response` — the response plan

> **Server version.** The `response` block needs a server build that includes
> the response renderer (the `internal` channel after 1.1.0-rc.2; not rc.2).
> A build without it renders the report *without* the section. Builds with the
> unknown-key warning say so in `warnings`; older ones say nothing, so after
> rendering confirm "Response plan" is in the output, or render
> `examples/oauth-mailbox-response.json` as a canary.


Written by `vectra-investigator` on a TP verdict, from steps 0 to 4 of
`vectra-response`. It renders directly after the persistence table. **Nothing
in it executes**: a report is handed to people who were not in the session, so
no card carries a live approve control.

The field that makes the section portable is `execution.state`. Not every
deployment has response connectors, and a plan that silently assumes one is
wrong for the reader who has none. Each action says whether *this*
environment could carry it out:

| `execution.state` | When | Renders |
|---|---|---|
| `ready` | The connector tool is present and writes are enabled | "Approve in chat" and the tool name |
| `plan-only` | The tool is present, writes are off | A disabled Approve, the reason, and the dry-run `request` |
| `manual` | No connector for that plane | A disabled Approve, "No connector", and the `manual_step` |

```jsonc
"response": {
  "mode": "plan-only",                       // plan-only | execute; optional
  "connectors": [                            // what was checked; empty means none found
    { "name": "soc-response-mcp", "planes": ["Entra ID", "M365", "Azure CP"],
      "writes": "disabled", "detail": "read-only mode, kill switch on" }
  ],
  "actions": [
    { "id": "E3", "action": "Remove consent grant", "target": "Example App, for one user",
      "why": "Consent success 15:12:59Z, ConsentType Principal", "rests_on": ["11905"],
      "live_state": "Grant present, one consenting user",
      "state_source": "live",                // live | history | not verified
      "blast_radius": "One user", "instead_of": "Blocking user consent tenant-wide",
      "reversible": "yes",                   // yes | no | partly
      "undo": "Re-create the grant from the captured record",
      "execution": { "state": "plan-only", "tool": "entra_delete_consent",
                     "reason": "read-only mode", "request": "DELETE /oauth2PermissionGrants/..." } },
    { "id": "Z7", "action": "Disable shared-key access", "target": "examplestore",
      "rests_on": ["11913"], "state_source": "history",
      "execution": { "state": "manual",
                     "manual_step": "Portal > Storage account > Configuration > Allow storage account key access: Disabled" } }
  ],
  "not_proposed": [
    { "id": "Z1", "action": "Remove Key Vault role assignment",
      "reason": "The role write was denied by Azure Policy. Nothing was granted.", "rests_on": ["11910"] }
  ]
}
```

`instead_of` names the blunt action the card replaces. It is what makes the
plan read as surgical rather than timid, so write it on every card.

`not_proposed` is as important as the actions. It is what stops a responder
from undoing something that never happened.

**Refused:** an action without `id`, `action`, `target` or `execution.state`;
a state, `state_source` or `reversible` outside its set; a `manual` action
with no `manual_step`; a `ready` or `plan-only` action with no `tool`; a
`not_proposed` entry with no `reason`.

**Warned:** an action with no `rests_on`; a `ready` action whose state was not
read live; a `ready` action under `mode: plan-only`; an irreversible action
with no `undo`; actions on a BTP or NMD verdict; a block with no actions and
nothing not proposed.

Worked example: [`../examples/oauth-mailbox-response.json`](../examples/oauth-mailbox-response.json).

## Text

Every string is HTML-escaped, then three markup tokens are applied:

| Write | Renders as |
|---|---|
| `` `text` `` | inline code |
| `**text**` | bold |
| `_text_` | italic |

Nothing else. A `<div>` in a case file appears as the literal characters
`<div>`. This is deliberate: an agent emitting raw HTML will eventually emit
something unbalanced, and the page will render wrong in a way that survives
review.

Backslashes follow JSON rules, so a Windows path needs doubling twice —
`\\\\host\\share` in the JSON source produces `\\host\share` on the page.

## What is refused, and what only warns

**Refused** (exit 1, nothing written):

- `schema` other than `1`
- missing `entity.name`, `tenant.label`, `verdict`, `answer`, `next_action`
- a `verdict.code` outside the four
- a `grade` or gap `outcome` outside its set — a typo silently downgrading an
  item to "context" would quietly change what a reader reads first
- duplicate diagram node ids, or an edge naming a node that does not exist
- a `role` outside the six
- any two diagram nodes whose boxes overlap. The layout is computed, but an
  earlier hand-drawn report shipped with an identity banner sitting on top of a
  DCSync box, so the geometry is asserted rather than assumed

- an identity `role` outside `compromised`, `used`, `targeted`, `owner`
- `surfaces` or `survives` given as anything but a list. `surfaces` being a
  list is the entire point of the field: one credential holding four control
  planes is what makes an incident an identity incident
- an evidence `completeness` with a `state` or `reason` outside its set, a
  `partial` or `unknown` state with no `reason`, `returned` greater than
  `total`, or `complete` with `returned` not equal to `total`
- a gap whose `evidence` names an id that is not an evidence row
- `connections` with no `related` or no `bridge`, a related case with no
  `tenant.label` (R6 applied to the link), a bridge fact with no `provenance`,
  or fewer than two distinct non-temporal bridge kinds
- a lead with no `id` (or a duplicate), `title`, `why_separated`,
  `would_link_if` or `provenance`

**Warns** (renders, prints to stderr, and shows the warnings in the report
itself so they cannot be missed):

- empty `timeline` or `evidence`
- an `answer` longer than about 90 words
- no diagram node with `role: "subject"` — the reader cannot tell which entity
  the report is about
- a `persistence` entry that does not say what it `survives` — that field is
  what makes the section change the operator's action
- an `entity.kind` of `account` with no `identities` block, which is almost
  always an oversight: the subject of the report is a credential
- a `decisive` evidence row that is not `complete`, a `NO DATA` gap citing
  non-complete evidence, or a `load_bearing` decision resting on non-complete
  evidence: an absence is only a finding when the query was complete
- a related case in a different tenant: IDs are not comparable across tenants,
  so the bridge has to rest on addresses, fingerprints or names
- a related case with a more severe verdict than this case: the verdict on a
  connected case is the combined one, and a decision should say why it is milder

## Notes on the identity fields

`identities` renders **above the narrative**, for the same reason the diagram
does. "One account, four control planes" is a table row; as a sentence in a
findings list it gets skimmed. The renderer shows the *count* of surfaces
before listing them, because the count is usually the finding.

`persistence` renders **immediately after the recommended action**, because it
is the reason the action is what it is. Across the six investigations that
produced this format, "reset the password" was insufficient or actively wrong
most of the time — an OAuth grant, an access key minted for a different
principal, and a set of Kerberoasted service principals all survive it. A
column headed *Survives* cannot be skimmed past the way a sentence can.

`also_seen_as` on a timeline row is for one event recorded twice. A host
detection and an account detection sharing a timestamp and a description are a
single observation seen from both sides — which is stronger evidence than two
rows that merely look like corroboration, and only if the report says so.

## Verified behaviour

The renderer is exercised against degenerate cases on purpose: a single node,
no diagram at all, a nine-host chain, a twelve-leaf fan, a three-node cycle, a
pure cycle with no source node, hostnames long enough to wrap, non-Latin and
right-to-left entity names, and an entity name containing
`<script>alert(1)</script>` — which appears as visible text, with no script
element and no event-handler attribute in the parsed output.
