# Proposal card

One card per action. Show the cards in execution order, then stop and wait.

## Template

```
[n] <ID>  <action name>
Target:        <object name and ID>
Why:           Detection <ID>; <table or source> <UTC time>: <the field that proves it>
Verified:      <what the verify step found, e.g. "consent result success, ConsentType Principal, 1 user">
Pre-check:     <live state check, or "not verified: no read connector">
Blast radius:  <who or what else loses access>
Instead of:    <the blunt action this replaces, and what it would have cost>
Reversible:    Yes | No | Partly. <how>
Undo:          <exact step; what was saved first>
Execution:     Ready: <tool> | Plan only: <tool>, <why writes are off> | Manual: <console path or CLI command>
Approve?       yes / skip / dry-run   (Ready only; Plan only offers dry-run; Manual asks the user to confirm when done)
```

Keep each field to one line. "Why" cites evidence, never a conclusion.

### Many identical objects

When one foothold is many identical objects (for example dozens of inbox
rules with the same name, actions and conditions), show **one card** with the
count and the shared shape, not one card per object:

```
Target:        56 inbox rules on <mailbox>, identical: "<name>", delete + stop processing, no conditions
```

Name any object that differs from the group on its own card. The per-object
undo records stay in the connector's output or audit log; say where on the
Undo line.

## Approval rules

| Case | Rule |
|---|---|
| Reversible card | Approve one at a time, or as a numbered batch the user lists ("approve 1, 2, 4") |
| Irreversible card | Approve individually. Capture the pre-action state first and show it |
| Dry-run | Call the connector tool in plan mode, or describe the request it would send. Change nothing |
| Plan only card | No approve option. Offer the dry run; say what would enable writes and who controls it |
| Manual card | No approve option. Give the manual step; record it as taken only after the user confirms it is done |
| Skip | Record it under "Proposed, not taken" with the user's reason if given |
| Protected target | Do not show an approve option. Say it is protected and who to escalate to |
| Entity assigned to someone else | Name the assignee on the card; default to a note, not an action |
| Silence or an ambiguous reply | Treat as not approved. Ask again |

## After each executed card

Report on one line: action, result, verification. For example:

```
[2] E3 done. Grant {grantId} removed at 16:04:11Z. Verified: grants for client {spId} now return 0.
```

A failed or partial result is stated as such, with the error, and the next
card is not run until the user decides.

## Response plan summary

In plan-only mode, close with one table instead of the note:

| # | Action | Target | Instead of | Reversible | Dry-run result |
|---|---|---|---|---|---|
| 1 | E1 Revoke sessions | <user> | Disable the account | Yes | Planned: `POST .../revokeSignInSessions` |

Then one line: "Plan only. No change was made to any tenant." Do not write
that line unless every call this cycle was a dry run or a read.

## Note after the cycle

One note per entity, per `vectra-note-writing`, with two lists:

- **Actions taken:** ID, target, approved by, UTC time, verification result, undo step.
- **Proposed, not taken:** ID and the reason (skipped, no connector, protected).

Never let a proposed action read as a taken one.
