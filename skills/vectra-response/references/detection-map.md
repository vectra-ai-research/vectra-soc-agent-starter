# Detection to proposed actions

Starting rungs per detection type. Every row assumes the verify step
(`verify-queries.md`) confirmed the foothold; a row whose condition fails
gets no card, and the reason goes in the note.

| Detection type | Verify | Propose, in order | Only if |
|---|---|---|---|
| Azure AD Suspicious Sign-On; Unusual Scripting Engine Usage | V3 | E1, M1; E6 if activity continues | |
| Azure AD Suspicious OAuth Application | V2 | E3, E4; E1 on each consenting user | E4 alone when consent is tenant-wide |
| Mail-scoped OAuth grant (`Mail.Read`, `Mail.ReadWrite`) | V2, V4 | E3, M1, M2 | M2 only for a rule V4 or M1 shows |
| M365 Suspicious Mail Forwarding; inbox rule created | V4 | M1, M2; manual Exchange step for mailbox forwarding | |
| Azure Suspect Credential Dump | V1 | Z7 or Z6, Z9, Z8, E1 | Z6/Z7 if `LISTKEYS` succeeded; Z9 if `SecretGet` exists |
| Azure Suspect Key Vault Privilege Granted | V1 | Z1, E1 | Z1 if the role write result is a success |
| Azure Diagnostic Logging Disabled | V1 | Z5, Z4 | Z5 if the delete result is a success |
| Azure Suspicious Access from AWS Cloud | V3, V1 | E1, E6, then the AWS rungs | |
| AWS rogue user or key creation | V5 | W1, W5; W3 after snapshot | W1/W3 if the key or user still exists |
| AWS assumed-role abuse | V5, V3 | E1 on the federated user, W2 or W2b, W5 | |
| Malicious process on host | H0 | H1, H2s or H2 | |
| Lateral movement with an admin tool | H0, V3 | H1 on the tool, E1 on the account | |

## When the evidence shows nothing happened

Say so on its own line in the reply and in the note, with the field that
shows it:

> Not proposed: Z1. The role assignment write at 15:52:42Z was denied by
> Azure Policy (`resulttype` Failure, policy deny row at the same time).

This line is as important as the cards. It is what stops a responder from
"undoing" something that never happened.
