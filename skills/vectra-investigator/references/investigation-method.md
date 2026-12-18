# Investigation Method — scope, stages, ledger

Read with [`workflow-entity-deep-dive.md`](workflow-entity-deep-dive.md). That
file says which rules a deep-dive must satisfy. This one says how to scope the
queries and keep the record, because two runs on the same entity diverged
mainly where the skill left query scope to the agent and assumed one
uninterrupted run.

Sections: 1 baseline sweep · 2 kill-chain stages · 3 peer comparison and
evidence rules · 4 identity pivot · 5 test a lead · 6 working ledger · 7 prior
work · 8 verification pass.

---

## 1. Baseline sweep: the whole entity, before any hypothesis

Before any query narrowed by a detection (a URI pattern, a destination, a
detection's time window), run a fixed pass over the entity's **full observed
window**: first to last observed event, found with an unfiltered
`min(timestamp)` / `max(timestamp)` query on the entity's sessions. Record
that window in the ledger.

| Surface | Baseline query | Look for |
|---|---|---|
| HTTP | Requests by URI pattern and method, all of them | Upload POSTs, admin paths, floods, unusual methods |
| SMB | Reads **and** writes, all users, all shares, **both directions** (entity as source and as destination) | Writes to remote shares, executable or DLL writes, reads of sensitive files |
| Kerberos | Tickets by service and cipher | Service tickets for remote services, weak ciphers |
| DCE-RPC | Operations by endpoint | Replication, remote service or scheduled-task creation |
| RDP, WinRM | Sessions by source, destination and account | Admin sessions the detections did not flag |
| Outbound | Destinations **ranked by bytes** | Large or one-off destinations; compare per section 3 |

Recipes are in [`vectra-hunt`](../../vectra-hunt/SKILL.md). Run these first,
read the results, and only then pivot on the detections.

Why: a run that filtered HTTP to SQL-injection URIs and SMB to one domain
controller over one 65-minute window missed the upload POSTs, an admin flood
and a DLL write to a file server. The detections described part of the chain;
the sweep is what shows the rest.

A baseline query that is capped (row limit reached) or times out is recorded
as such in the ledger, with the cap, and not treated as complete.

## 2. Walk the kill chain stage by stage

Record **one answer per stage**. An answer is a finding with its evidence, an
empty result proved by a control query (R3), or a named gap with its outcome
(R4). A stage with no answer is itself a gap, and it appears in the report as
one.

| Stage | Question |
|---|---|
| Initial access | How did it get in? Entity as destination (R2) |
| Execution or upload | What ran or was placed? |
| Recon | What did it enumerate? |
| Credential access | Which credentials were read, cracked, replicated or minted? |
| Lateral movement | Where did it go, as which identity? |
| Staging | What was collected or copied, and where? |
| Exfiltration | What left, to where, how much (peer-compared, section 3)? |
| Defence evasion | Logs cleared, tools disabled, detections hidden? **Always run `list_triage_rules`** and read any rule created or changed during the attack window: a triage rule created mid-attack that hides a detection is evasion and is easy to miss |

## 3. Compare against peers; state what each claim rests on

**Peer comparison (rule R8).** Any claim about volume (exfiltration, large
upload or download) or a tunnel or beacon (C2) needs a **same-window
comparison against peer hosts** before it is stated as a finding or put in the
headline. Peers are hosts with the same role, subnet or software, or the
tenant's other hosts if none match. Report the comparison next to the claim:
"127 MB to this destination; peers in the same window: median X, max Y."
A volume that peers match is a baseline, not an incident, and the claim is
downgraded to benign or context with the comparison as its evidence.

**General knowledge is not evidence.** "That address is a cloud platform
service" or "that port is used by tool X" may be true, and it is not a
finding. Either run the query that shows it (ownership in the data, other
hosts talking to the same address, a certificate or name) or label the claim
**unverified** wherever it appears, and do not let a headline depend on it.

## 4. Pivot outward from every identity

For **each** account in the identity set (R1), query what it did on **every**
host and service, not only what it did from the subject entity. Authentication
tables, SMB, RDP and Kerberos queries keyed on the account name with no host
filter. A write by one identity to a different host is invisible from the
subject's own telemetry.

## 5. Test a lead if one query can settle it

A lead is filed as unresolved only when its link condition **cannot be checked
with the tools at hand**. If a `would_link_if` condition is one query away, or
is already satisfied by evidence you hold, run the query and resolve the lead
(link it, or rule it out with the result). Re-read the ledger before filing a
lead: the evidence that satisfies it may already be there.

## 6. Keep a working ledger and build the case from it

Context can be compacted mid-investigation, and a case file written from a
summary drops details. So the ledger, not memory, is the source.

**Where.** A file in the reports folder, one per investigation run:
`Ledger-<entity>-<tenant>-<YYYYMMDDTHHMMZ>.md` (the same folder the report goes
to). If you cannot write files, keep it in the conversation as a table you
re-print when the investigation passes a checkpoint.

**What.** Append one row per query or tool call, as it completes:

| # | Time (UTC) | Tool / table | Window | Rows (cap) | Finding or "none" | Stage |
|---|---|---|---|---|---|---|

- *Rows (cap)*: rows returned and the limit used, for example `60 (cap 60)`.
  Rows equal to the cap means possibly truncated.
- *Finding*: one line, with the detection ID or the row facts it rests on.
- *Stage*: the section 2 stage it answers.

Also keep in the ledger: the entity's observed window (section 1), the list of
open detection IDs and the disposition of each, each lead and its status, and
the identities (R1).

**Build the case from the ledger.** The `evidence` rows, their `completeness`
fields (rows, cap, truncated or not) and every headline figure come from
ledger rows, never from recollection. After any context compaction, re-read the
ledger before writing anything further.

## 7. Prior work on this entity

Before starting, look in the reports folder for an earlier report, ledger or
note on the same entity and tenant, and read the entity's notes in Vectra.
If one exists:

1. Say so at the top of the new report or reply: what it was, when.
2. Do not overwrite it. Reports and ledgers are written with a UTC timestamp in
   the name (`Investigation-Report-<entity>-<YYYYMMDDTHHMMZ>.html`; pass it as
   the `filename` argument of `render_investigation_report`).
3. Add a **What changed since the earlier report** list to the brief and the
   report: new findings, findings that dropped out, verdict changes, each with
   the evidence. Do this without being asked.

## 8. Verification pass before delivery

When subagents are available, hand a **second agent that has not seen the
work** the draft (brief or case JSON), the ledger, the stage checklist
(section 2), the list of open detections and any prior report. Ask it for
what is missing only:

- stages with no answer;
- open detection IDs with no disposition;
- headline figures with no evidence row;
- volume or tunnel claims with no peer comparison;
- general-knowledge claims presented as findings;
- findings in the prior report that are absent or unexplained.

Fold the gaps into the investigation (run the missing queries) and re-run the
pass once. Deliver after that, and say in the report that the pass ran and what
it changed. If subagents are unavailable, do the same checklist yourself
against the ledger and say that it was a self-check.

## 9. Before you render: the coverage self-check

The renderer's floor refuses a missing R1 to R7 and a missing falsifier. It
does not yet refuse any of the following, so a report with no warnings can
still miss half the chain. Check these yourself and say what you found:

- Every open detection ID on the entity (and on its linked accounts or hosts)
  has a disposition: **verdict-bearing**, **benign** or **context**. List them.
- Every headline figure cites an evidence row.
- Every stage in section 2 has an answer.
- Every claim of volume or tunnel has its R8 comparison.

"No warnings" from the renderer is not a coverage statement.
