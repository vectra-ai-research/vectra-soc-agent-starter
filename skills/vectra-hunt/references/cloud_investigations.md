# Cloud Investigation Recipes
Covers: AWS CloudTrail, Entra ID (Sign-ins + Directory Audits), M365, Azure CP

## AWS CloudTrail — `aws.cloudtrail._all`

**Key:** user_identity is a struct (.arn, .type, .account_id). `vectra.entity.resolved_identity` is **also a struct**, not a VARCHAR — leaves are `.arn`, `.user_name`, `.account_id`, `.principal_id`, `.identity_type`, `.canonical_name`, `.invoked_by`, `.aws_region`. `LOWER()` on the bare struct is a `FUNCTION_NOT_FOUND` (probed live 2026-08-24). Prefer `.user_name`: on assumed-role events `.arn` is frequently null while `.user_name` carries the human identity.

Two structs can share a leaf name, and **the result serialisation keys by leaf, so a duplicate silently overwrites**. `SELECT user_identity.arn, vectra.entity.resolved_identity.arn` returns one `arn` field, not two — the populated value can vanish behind the null. Alias both: `user_identity.arn AS user_arn, vectra.entity.resolved_identity.arn AS resolved_arn`. Aliases must be bare identifiers with no quotes.

error_code non-null = failed. `read_only` is stored as a lowercase **string** (`'true'`/`'false'`), not a boolean — always quote the value.

### 1. Principal CloudTrail Events
**When to use:** What did a compromised credential do?
```sql
SELECT timestamp, event_name, event_source,
       user_identity.arn AS user_arn, user_identity.type, user_identity.account_id,
       vectra.entity.resolved_identity.user_name AS resolved_user,
       source_ip_address, error_code, read_only, management_event, aws_region
FROM aws.cloudtrail._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND (LOWER(user_identity.arn) LIKE LOWER('%{identity}%')
       OR LOWER(vectra.entity.resolved_identity.user_name) LIKE LOWER('%{identity}%'))
ORDER BY timestamp DESC LIMIT {limit}
```

### 2. Access Denied — Permission enumeration
**When to use:** error_code values: AccessDenied, UnauthorizedAccess, NoCredentialsError.
```sql
SELECT timestamp, event_name, event_source,
       user_identity.arn, user_identity.type,
       source_ip_address, error_code, management_event, aws_region
FROM aws.cloudtrail._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND error_code IS NOT NULL
ORDER BY timestamp DESC LIMIT {limit}
```

**Optional filters** — add inside the `WHERE` clause as needed:

- `AND LOWER(user_identity.arn) LIKE LOWER('%{identity}%')`
- `AND source_ip_address = '{src_ip}'`

### 3. Hunt by Event Name
**High-value:** GetSecretValue, CreateUser, CreateAccessKey, PutRolePolicy, AttachRolePolicy, AssumeRole, GetObject.
```sql
SELECT timestamp, event_name, event_source,
       user_identity.arn, user_identity.type, user_identity.account_id,
       source_ip_address, error_code, read_only, management_event, aws_region
FROM aws.cloudtrail._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND LOWER(event_name) LIKE LOWER('%{event_name}%')
ORDER BY timestamp DESC LIMIT {limit}
```

### 4. Hunt from IP
```sql
SELECT timestamp, event_name, event_source,
       user_identity.arn, user_identity.type, user_identity.account_id,
       source_ip_address, error_code, read_only, management_event, aws_region
FROM aws.cloudtrail._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND source_ip_address = '{src_ip}'
ORDER BY timestamp DESC LIMIT {limit}
```

### 5. IAM Changes — Persistence/privilege escalation (default 168h)
```sql
SELECT timestamp, event_name, event_source,
       user_identity.arn, user_identity.type, user_identity.account_id,
       source_ip_address, error_code, aws_region
FROM aws.cloudtrail._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND event_source = 'iam.amazonaws.com' AND read_only = 'false'
ORDER BY timestamp DESC LIMIT {limit}
```

**Optional filters** — add inside the `WHERE` clause as needed:

- `AND LOWER(user_identity.arn) LIKE LOWER('%{identity}%')`


### Credential replay (recipes 6 to 10)

Temporary credentials (`ASIA` keys) stolen from a workload and replayed from
elsewhere. Run these together: first sighting per key, the client behind it,
role probing, a secret sweep, and use from outside AWS. A replayed key has a
public source that precedes its first on-host use and a client fingerprint the
workload never produces. Report a sweep as *probable access, disclosure not
proven* unless response data confirms values were returned.

### 6. First sighting of a temporary key, per source

**When to use:** A key was used somewhere it should not have been. For each
`ASIA` key, find the earliest sighting from each source. A public address that
precedes the key's first appearance on its own host is the replay signature:
the credential was used before the workload it was issued to used it.
```sql
SELECT user_identity.access_key_id AS key_id, source_ip_address AS src_ip,
       min(timestamp) AS first_seen, max(timestamp) AS last_seen, count(*) AS events
FROM aws.cloudtrail._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND user_identity.access_key_id LIKE 'ASIA%'
GROUP BY user_identity.access_key_id, source_ip_address
ORDER BY key_id, first_seen
LIMIT {limit}
```
**Reading it:** Per key, read the rows in `first_seen` order. Compare the
earliest source with where the key's role normally runs. Add
`AND user_identity.access_key_id = '{key_id}'` to follow one key.

### 7. Client fingerprint per temporary key

**When to use:** Two sources claim the same credential. Workload credentials
have a stable client signature (a platform agent or SDK from a private
address). A different SDK, language runtime or operating system from a public
address is a different operator.
```sql
SELECT user_identity.access_key_id AS key_id, user_agent,
       source_ip_address AS src_ip, count(*) AS events
FROM aws.cloudtrail._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND user_identity.access_key_id LIKE 'ASIA%'
GROUP BY user_identity.access_key_id, user_agent, source_ip_address
ORDER BY key_id, events DESC
LIMIT {limit}
```
**Reading it:** The `user_agent` string is also the cleanest cross-case link:
the same client fingerprint on two cases is a `behavior` bridge fact in a
connected case file.

### 8. Denied AssumeRole burst

**When to use:** Role enumeration or attempted privilege expansion. Volume and
cadence are the signal: hundreds of denials inside a couple of minutes from one
source is automation.
```sql
SELECT source_ip_address AS src_ip, user_identity.arn AS principal,
       date_trunc('minute', timestamp) AS minute, count(*) AS denied
FROM aws.cloudtrail._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND event_name = 'AssumeRole' AND error_code IS NOT NULL
  AND source_ip_address NOT LIKE '%.amazonaws.com'
GROUP BY source_ip_address, user_identity.arn, date_trunc('minute', timestamp)
HAVING count(*) > {threshold}
ORDER BY denied DESC
LIMIT {limit}
```
**Reading it:** The `NOT LIKE '%.amazonaws.com'` line matters. Without it, AWS
services calling on a customer's behalf (their `source_ip_address` is a service
hostname) dominate the top rows. Choose `{threshold}` above the tenant's normal
automation; 20 per minute is a starting point, not a rule.

**Known gap:** on the live run `principal` came back empty for the top rows, so
`user_identity.arn` does not identify the caller on denied AssumeRole events.
Add `user_identity.access_key_id` to the select and group by to attribute the
burst. That variant has not been run.

### 9. Decrypting parameter sweep

**When to use:** Secret discovery. Many distinct parameter reads that request
decryption, from one source in a short window, is a sweep.
```sql
SELECT source_ip_address AS src_ip, user_identity.arn AS principal,
       count(DISTINCT request_parameters) AS distinct_requests,
       min(timestamp) AS first_seen, max(timestamp) AS last_seen
FROM aws.cloudtrail._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND event_source = 'ssm.amazonaws.com'
  AND event_name IN ('GetParameter', 'GetParameters', 'GetParametersByPath')
  AND request_parameters LIKE '%withDecryption%true%'
GROUP BY source_ip_address, user_identity.arn
HAVING count(DISTINCT request_parameters) > {threshold}
ORDER BY distinct_requests DESC
LIMIT {limit}
```
**Reading it, and what it cannot tell you:**

- **Confirm the pattern before trusting an empty result.** Run the control
  below once per tenant. The `request_parameters` text format (and so the
  `LIKE` pattern) is unverified; CloudTrail records the flag as `withDecryption: true`,
  but the exact serialization in this table has not been confirmed against
  real rows. The pattern avoids double quotes because the Investigate tool
  forbids them.
- **An empty `error_code` is not proof that values were returned.** In a
  documented case, `response_elements` was not retrievable, so the sweep was
  "probable access, disclosure not proven". Report it as exactly that, and
  contain as if disclosed.

Control query (does this data class exist at all?):
```sql
SELECT event_name, event_source, request_parameters, error_code
FROM aws.cloudtrail._all
WHERE dt > date_add('day', -7, now())
  AND timestamp BETWEEN date_add('day', -7, now()) AND now()
  AND event_source = 'ssm.amazonaws.com' AND event_name LIKE 'GetParameter%'
LIMIT 5
```

### 10. Temporary credentials used from outside AWS

**When to use:** Candidate list of workload credentials used from addresses
that are neither private nor AWS service hosts. This finds the replay; it does
not decide it.
```sql
SELECT user_identity.arn AS principal, source_ip_address AS src_ip, user_agent,
       count(*) AS events, min(timestamp) AS first_seen
FROM aws.cloudtrail._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND user_identity.type = 'AssumedRole'
  AND user_identity.access_key_id LIKE 'ASIA%'
  AND source_ip_address NOT LIKE '%.amazonaws.com'
  AND source_ip_address NOT LIKE '10.%'
  AND source_ip_address NOT LIKE '192.168.%'
GROUP BY user_identity.arn, source_ip_address, user_agent
ORDER BY events DESC
LIMIT {limit}
```
**Reading it:** Expect legitimate noise. On a live tenant the top rows were
vendor audit and posture roles assumed from the vendor's own addresses, at
thousands of events each. Volume is the wrong sort: a replayed workload role
usually has *few* events from a source and a client fingerprint that differs
from the role's normal one. Re-sort by `first_seen`, or exclude known vendor
roles by name, before reading it. Private ranges `172.16.0.0/12` are not
excluded above; add them if the tenant uses them.

---

## Entra ID Sign-ins — `entra.signins._all`

**Key:** ip_address (not client_ip). status.error_code (0=success). risk_level_aggregated: none/low/medium/high. location: .city/.state/.country_or_region.

### 1. User Sign-ins (default 168h)
```sql
SELECT timestamp, user_principal_name, ip_address,
       app_display_name, client_app_used,
       status.error_code, status.failure_reason,
       location.city, location.state, location.country_or_region,
       risk_level_aggregated, risk_level_during_sign_in,
       device_detail.is_compliant, device_detail.is_managed,
       conditional_access_status
FROM entra.signins._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND LOWER(user_principal_name) LIKE LOWER('%{upn}%')
ORDER BY timestamp DESC LIMIT {limit}
```

### 2. Failed Sign-ins — Password spraying/brute force
```sql
SELECT timestamp, user_principal_name, ip_address,
       app_display_name, client_app_used,
       status.error_code, status.failure_reason,
       location.city, location.country_or_region
FROM entra.signins._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND status.error_code != 0
ORDER BY timestamp DESC LIMIT {limit}
```

**Optional filters** — add inside the `WHERE` clause as needed:

- `AND LOWER(user_principal_name) LIKE LOWER('%{upn}%')`
- `AND ip_address = '{src_ip}'`

### 3. Risky Sign-ins — Identity Protection anomalies
```sql
SELECT timestamp, user_principal_name, ip_address,
       app_display_name, client_app_used,
       status.error_code, status.failure_reason,
       location.city, location.country_or_region,
       risk_level_aggregated, risk_level_during_sign_in,
       conditional_access_status
FROM entra.signins._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND (risk_level_aggregated = 'high' OR risk_level_aggregated = 'medium')
ORDER BY risk_level_aggregated DESC, timestamp DESC LIMIT {limit}
```

**Optional filters** — add inside the `WHERE` clause as needed:

- `AND LOWER(user_principal_name) LIKE LOWER('%{upn}%')`

### 4. Sign-ins from Country
```sql
SELECT timestamp, user_principal_name, ip_address,
       app_display_name, client_app_used,
       status.error_code, status.failure_reason,
       location.city, location.state, location.country_or_region,
       risk_level_aggregated, conditional_access_status
FROM entra.signins._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND UPPER(location.country_or_region) LIKE UPPER('%{country}%')
ORDER BY timestamp DESC LIMIT {limit}
```

---

## Entra ID Directory Audits — `entra.directoryaudits._all`

**Key:** initiated_by.user.user_principal_name, initiated_by.app.display_name. `initiated_by_flat` is a JSON-string companion field. `target_resources` has **no** flat companion — it's an ARRAY of structs; use `ANY_MATCH`/dot-notation on a resolved element, not a `_flat` field (that field doesn't exist and will fail with `COLUMN_NOT_FOUND`).

### 1. User Directory Activity (default 168h)
```sql
SELECT timestamp, activity_display_name, category, operation_type,
       initiated_by.user.user_principal_name,
       initiated_by.app.display_name,
       target_resources, result
FROM entra.directoryaudits._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND LOWER(initiated_by.user.user_principal_name) LIKE LOWER('%{upn}%')
ORDER BY timestamp DESC LIMIT {limit}
```

### 2. Privileged Role Changes
```sql
SELECT timestamp, activity_display_name, category, operation_type,
       initiated_by.user.user_principal_name,
       initiated_by.app.display_name,
       target_resources, result
FROM entra.directoryaudits._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND (category = 'RoleManagement'
       OR UPPER(activity_display_name) LIKE '%ROLE%'
       OR UPPER(activity_display_name) LIKE '%ADMIN%')
ORDER BY timestamp DESC LIMIT {limit}
```

---

## M365 SharePoint — `m365.sharepoint._all`

### 1. User SharePoint Activity (default 168h)
```sql
SELECT timestamp, user_id, operation, workload,
       source_file_name, site_url, sharing_type, target_user_or_group_type
FROM m365.sharepoint._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND LOWER(user_id) LIKE LOWER('%{user_id}%')
ORDER BY timestamp DESC LIMIT {limit}
```

### 2. Bulk File Downloads (operation = 'FileDownloaded')
```sql
SELECT timestamp, user_id, operation, workload, source_file_name, site_url
FROM m365.sharepoint._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND operation = 'FileDownloaded'
ORDER BY timestamp DESC LIMIT {limit}
```

**Optional filters** — add inside the `WHERE` clause as needed:

- `AND LOWER(user_id) LIKE LOWER('%{user_id}%')`

### 3. External Sharing
```sql
SELECT timestamp, user_id, operation, workload,
       source_file_name, site_url, sharing_type, target_user_or_group_type
FROM m365.sharepoint._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND (operation = 'SharingInvitationCreated' OR operation = 'AnonymousLinkCreated'
       OR operation = 'AddedToSecureLink' OR LOWER(operation) LIKE '%sharing%')
ORDER BY timestamp DESC LIMIT {limit}
```

**Optional filters** — add inside the `WHERE` clause as needed:

- `AND LOWER(user_id) LIKE LOWER('%{user_id}%')`

## M365 Exchange — `m365.exchange._all`

### 1. User Exchange Activity (default 168h)
```sql
SELECT timestamp, user_id, mailbox_owner_upn, operation,
       logon_type, external_access, item_flat, parameters_flat
FROM m365.exchange._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND (LOWER(user_id) LIKE LOWER('%{user_id}%')
       OR LOWER(mailbox_owner_upn) LIKE LOWER('%{user_id}%'))
ORDER BY timestamp DESC LIMIT {limit}
```

### 2. Mailbox Forwarding Rules — Email exfiltration
```sql
SELECT timestamp, user_id, mailbox_owner_upn, operation,
       logon_type, external_access, parameters_flat
FROM m365.exchange._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND (operation = 'New-InboxRule' OR operation = 'Set-InboxRule'
       OR operation = 'UpdateInboxRules'
       OR UPPER(parameters_flat) LIKE '%FORWARDTO%'
       OR UPPER(parameters_flat) LIKE '%REDIRECTTO%')
ORDER BY timestamp DESC LIMIT {limit}
```

**Optional filters** — add inside the `WHERE` clause as needed:

- `AND LOWER(user_id) LIKE LOWER('%{user_id}%')`

## M365 General — `m365.general._all`

### 1. User General M365 Activity — Teams, Power Automate, Copilot (default 168h)
```sql
SELECT timestamp, user_id, operation, workload,
       team_name, flow_connector_names, copilot_event_data
FROM m365.general._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND LOWER(user_id) LIKE LOWER('%{user_id}%')
ORDER BY timestamp DESC LIMIT {limit}
```

## M365 Active Directory — `m365.active_directory._all`

### 1. User AAD Activity — Auth, MFA, device registration (default 168h)
```sql
SELECT timestamp, user_id, operation, actor_ip_address,
       error_number, logon_error, device_properties_flat
FROM m365.active_directory._all
WHERE dt > date_add('hour', -{hours_back}, now())
  AND timestamp BETWEEN date_add('hour', -{hours_back}, now()) AND now()
  AND LOWER(user_id) LIKE LOWER('%{user_id}%')
ORDER BY timestamp DESC LIMIT {limit}
```

---

## Azure Control Plane — `azurecp.operations._all`

**Important:** Day-level dt — use `date_add('day', -N, now())`. **Not
`current_date`**, which the parser rejects outright (`SYNTAX_ERROR`,
"mismatched input 'current_date'"); this note previously said `current_date`
and all five recipes below copied it, so none of them ran. Verified live
2026-09-04 against `azurecp.operations._all` with data returned.
identity/properties are JSON blobs.

**`resulttype` is not a three-value enum.** Thirteen distinct values were
observed in a single 7-day window (2026-09-04, `azurecp.operations._all`):

| Value | Rows | | Value | Rows |
|---|---|---|---|---|
| `Success` | 98,710 | | `Resolved` | 1,445 |
| `Updated` | 4,791 | | `In Progress` | 421 |
| `Start` | 3,108 | | `Failure` | 75 |
| `Accept` | 1,752 | | `Started` | 59 |
| `Unknown` | 1,602 | | `Failed` | 58 |
| `Active` | 1,491 | | `Succeeded` | 4 |
| | | | `Accepted` | 1 |

**`Failed` and `Failure` are both present and distinct**, as are
`Start`/`Started` and `Success`/`Succeeded` — Azure emits different vocabulary
per resource provider. An earlier version of this note claimed the values were
"Success/Failure/Start (not Failed)", which is wrong in both directions, and
the failure recipe below filtered on `Failed` alone and so returned 58 of 133
actual failures without erroring. **Always match failures as a set:**

```sql
AND resulttype IN ('Failed', 'Failure')
```

Treat the table above as observed-here, not as the complete domain: a provider
this tenant does not use may emit another spelling. Prefer an `IN` list or a
`NOT IN ('Success', 'Succeeded')` complement over equality on one value.

### 1. Actor Azure Operations
```sql
SELECT timestamp, operationname, actor.name, actor.objectid,
       resulttype, calleripaddress, resourceid,
       rolename, rolescope, applicationname
FROM azurecp.operations._all
WHERE dt > date_add('day', -{days_back}, now())
  AND timestamp BETWEEN date_add('day', -{days_back}, now()) AND now()
  AND (LOWER(actor.name) LIKE LOWER('%{actor}%')
       OR LOWER(actor.objectid) LIKE LOWER('%{actor}%'))
ORDER BY timestamp DESC LIMIT {limit}
```

### 2. Failed Azure Operations
```sql
SELECT timestamp, operationname, actor.name, actor.objectid,
       resulttype, calleripaddress, resourceid, applicationname
FROM azurecp.operations._all
WHERE dt > date_add('day', -{days_back}, now())
  AND timestamp BETWEEN date_add('day', -{days_back}, now()) AND now()
  AND resulttype IN ('Failed', 'Failure')
ORDER BY timestamp DESC LIMIT {limit}
```

**Optional filters** — add inside the `WHERE` clause as needed:

- `AND LOWER(actor.name) LIKE LOWER('%{actor}%')`
- `AND calleripaddress = '{src_ip}'`

### 3. Hunt by Operation
**High-value:** roleAssignments/write, roleAssignments/delete, virtualMachines/delete, storageAccounts/write, vaults/secrets/get, networkSecurityGroups/write.
```sql
SELECT timestamp, operationname, actor.name, actor.objectid,
       resulttype, calleripaddress, resourceid,
       rolename, rolescope, applicationname
FROM azurecp.operations._all
WHERE dt > date_add('day', -{days_back}, now())
  AND timestamp BETWEEN date_add('day', -{days_back}, now()) AND now()
  AND LOWER(operationname) LIKE LOWER('%{operation}%')
ORDER BY timestamp DESC LIMIT {limit}
```

### 4. Hunt from IP
```sql
SELECT timestamp, operationname, actor.name, actor.objectid,
       resulttype, calleripaddress, resourceid,
       rolename, rolescope, applicationname
FROM azurecp.operations._all
WHERE dt > date_add('day', -{days_back}, now())
  AND timestamp BETWEEN date_add('day', -{days_back}, now()) AND now()
  AND calleripaddress = '{src_ip}'
ORDER BY timestamp DESC LIMIT {limit}
```

### 5. Role Assignment Changes — Azure RBAC persistence
```sql
SELECT timestamp, operationname, actor.name, actor.objectid,
       resulttype, calleripaddress, resourceid,
       rolename, rolescope, applicationname
FROM azurecp.operations._all
WHERE dt > date_add('day', -{days_back}, now())
  AND timestamp BETWEEN date_add('day', -{days_back}, now()) AND now()
  AND (LOWER(operationname) LIKE '%roleassignments/write%'
       OR LOWER(operationname) LIKE '%roleassignments/delete%')
ORDER BY timestamp DESC LIMIT {limit}
```

**Optional filters** — add inside the `WHERE` clause as needed:

- `AND LOWER(actor.name) LIKE LOWER('%{actor}%')`
