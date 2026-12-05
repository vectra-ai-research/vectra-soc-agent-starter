# Verify before proposing

Read-only Investigate queries that answer "did it actually happen, and to
whom?" before any card is shown. All were run against a lab tenant in
December 2026 and returned data.

Dialect reminders (full rules in `vectra-hunt` `query-construction.md`):
one line, single quotes only, a `dt` filter and a `timestamp` filter, a
`LIMIT`, 5 submissions per minute. Array fields are selected whole
(`target_resources`, `parameters`); filter inside them with `any_match`.
`azurecp.operations` has day-level `dt`, so use `date_add('day', ...)`.

## V1. Azure control plane: outcome per operation (Z rungs)

```sql
SELECT operationname, resulttype, count(*) AS n, min(timestamp) AS first_seen, max(timestamp) AS last_seen FROM azurecp.operations._all WHERE dt > date_add('day', -{days}, now()) AND timestamp BETWEEN date_add('day', -{days}, now()) AND now() AND calleripaddress = '{ip}' GROUP BY operationname, resulttype ORDER BY first_seen LIMIT 100
```

Swap the IP filter for `LOWER(actor.name) LIKE LOWER('%{actor}%')` to scope
by identity. How to read it:

- Azure writes log a **`Start` row and then a result row**. A `Start` alone
  proves nothing. Read the result row.
- Failures appear as `Failure` or `Failed`. Success as `Success` or
  `Succeeded`. Match as sets.
- A `MICROSOFT.AUTHORIZATION/POLICIES/DENY/ACTION` row next to a failed write
  means Azure Policy blocked it. **Nothing to undo; no Z1 or Z5 card.**
- Key Vault data plane: `SecretList` lists names only; `SecretGet` reads a
  value. Only `SecretGet` justifies Z9 (rotate secrets).
- `.../STORAGEACCOUNTS/LISTKEYS/ACTION` with a success result means the keys
  were read. That justifies Z6 or Z7.

## V2. OAuth consent: what was granted, to whom (E3, E4)

```sql
SELECT timestamp, activity_display_name, result, initiated_by.user.user_principal_name, client_ip, target_resources FROM entra.directoryaudits._all WHERE dt > date_add('day', -{days}, now()) AND timestamp BETWEEN date_add('day', -{days}, now()) AND now() AND LOWER(activity_display_name) LIKE '%consent%' AND any_match(target_resources, x -> LOWER(x.display_name) LIKE LOWER('%{app}%')) ORDER BY timestamp DESC LIMIT 50
```

Leave out any user filter: the point is to see **every** user who consented
to the app. In `target_resources[].modified_properties`:

- `ConsentAction.Permissions` holds the grant `Id`, `ClientId` (the service
  principal), `PrincipalId` (the user), `ConsentType` and the full `Scope`.
  Copy the grant ID and scope onto the E3 card; they are the undo record.
- `ConsentType: Principal` with `OnBehalfOfAll: False` means one user. E3 for
  that user may be enough; E4 also cuts the app for everyone.
- `ConsentType: AllPrincipals` or `OnBehalfOfAll: True` means tenant-wide
  admin consent. E4 is the effective action; say so in the blast radius.

## V3. Sign-ins: every source and app for the identity (E1, E6)

```sql
SELECT ip_address, app_display_name, status.error_code, count(*) AS n, min(timestamp) AS first_seen, max(timestamp) AS last_seen FROM entra.signins._all WHERE dt > date_add('day', -{days}, now()) AND timestamp BETWEEN date_add('day', -{days}, now()) AND now() AND LOWER(user_principal_name) = LOWER('{upn}') GROUP BY ip_address, app_display_name, status.error_code ORDER BY last_seen DESC LIMIT 100
```

- List **every** attacker IP. A second IP with scripting or offensive-tool
  app names (PowerShell modules, `PnP MAAD-AF`, CLIs) is common and changes
  what else to check (V4 from that IP too).
- `error_code` 0 is success. 50076 and 50140 are interrupts (MFA, keep me
  signed in), not failures of the attack.
- A successful sign-in **after** the last attacker activity from a new IP
  means the session may still be live: E1 first, then consider E6.
- The app names show which tokens exist (Azure CLI, Exchange PowerShell).
  E1 revokes refresh tokens; access tokens live until expiry unless
  Continuous Access Evaluation covers that resource.

## V4. Mailbox: rules and forwarding (M1, M2)

```sql
SELECT timestamp, operation, user_id, client_ip, parameters FROM m365.exchange._all WHERE dt > date_add('day', -{days}, now()) AND timestamp BETWEEN date_add('day', -{days}, now()) AND now() AND LOWER(user_id) LIKE LOWER('%{upn}%') AND (operation IN ('New-InboxRule', 'Set-InboxRule', 'UpdateInboxRules', 'Remove-InboxRule', 'Set-Mailbox') OR LOWER(operation) LIKE '%forward%') ORDER BY timestamp DESC LIMIT 50
```

- `parameters` holds the rule: `Name`, and the action (`DeleteMessage`,
  `MoveToFolder`, `ForwardTo`, `RedirectTo`, `ForwardingSmtpAddress` on
  `Set-Mailbox`). Put the rule name and action on the M2 card.
- This is history, not live state. Before M2, M1 reads the current rules
  through the connector; without one, mark the pre-check *not verified*.
- `Set-Mailbox` forwarding is an Exchange setting, not an inbox rule; M2
  cannot remove it (see the catalog).

## V5. AWS: does the persistence still exist? (W rungs)

Use `vectra-hunt` `cloud_investigations.md` recipe 5 (IAM changes) for the
principal, and look for the matching delete (`DeleteAccessKey`,
`DeleteUser`, `DeleteRole`). If the attacker already removed it, there is
nothing to deactivate: propose the session revoke on the assumed role
instead, and record the cleanup as evidence.

## What the verify step cannot tell you

Investigate data is the audit history. It does not show the current state
of a grant, rule or key, and it lags the event by minutes. State on the card
which pre-checks were read live and which come from history only.
