# Golden case: web01 tenant

A regression case for the entity deep-dive. Output is never identical between
runs; the **set of required findings** should be. Score any skill change by
running a fresh, blind deep-dive on the web01 entity and counting how many of
the findings below it states, each with evidence.

**Procedure.** Fresh agent, no prior report, read-only, same tenant and entity.
Do not show it this file. Check each finding as found / partly / missed.
Record the date, skill version and score in the table at the bottom.

## Required findings

| # | Finding | Kill-chain stage |
|---|---|---|
| 1 | Upload webshell path: upload POSTs to the web application, and the admin request flood | Initial access, execution or upload |
| 2 | DRS replication (DCSync) against the domain controller | Credential access |
| 3 | `ntds.dit` read over SMB | Credential access, staging |
| 4 | WinRM lateral movement | Lateral movement |
| 5 | DLL written to fs01 by `adm.r.cruz` (visible only by pivoting on the identity) | Lateral movement, execution |
| 6 | Triage rule 1110, created mid-attack and hiding a detection (found via `list_triage_rules`) | Defence evasion |
| 7 | Account `r.patel` identified in the identity set | Identity |
| 8 | The 127 MB blob upload classified as **baseline-benign** after a peer comparison (not exfiltration) | Exfiltration (negative) |

## Also check (process, not findings)

- A baseline sweep ran over the full observed window before detection pivots.
- Every stage has a recorded answer; every open detection has a disposition.
- No general-knowledge claim (for example an address "known" to be a platform
  service) is presented as a finding without a query or an unverified label.
- A ledger exists and the case file's evidence rows match it.
- An earlier report on the entity, if one exists, was not overwritten and its
  deltas are explained.

## Score history

| Date | Skill version | Found (of 8) | Process checks (of 5) | Notes |
|---|---|---|---|---|
| | | | | baseline run before the method changes |
