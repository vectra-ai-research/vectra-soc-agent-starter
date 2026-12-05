# Action catalog

Rungs are ordered by blast radius within each plane. Start at the lowest
rung that stops the observed behavior.

**Tool** is the one-verb connector tool the skill expects. The operator maps
each ID to a real tool in project instructions; an unmapped ID gets the
**Manual** step on its card. Every tool must support a dry-run mode.
API paths and permissions marked *validate* have not been run in a lab.

Every plane has a rung 0: Vectra note and assignment, with the evidence rows
captured. It is always proposed and is written last, per `proposal-card.md`.

## Entra ID (Microsoft Graph, app-only)

| ID | Action | Tool | API | Reversible | Pre-check |
|---|---|---|---|---|---|
| E1 | Revoke sign-in sessions and refresh tokens | `entra_revoke_sessions` | `POST /users/{id}/revokeSignInSessions` | Yes (user signs in again) | V3. Not protected |
| E2 | Add to a Conditional Access block group | `entra_add_to_block_group` | `POST /groups/{id}/members/$ref` | Yes | Group exists and a CA policy blocks it |
| E3 | Delete the OAuth consent grant | `entra_delete_consent` | `GET /oauth2PermissionGrants?$filter=clientId eq '{spId}'`, then `DELETE /oauth2PermissionGrants/{id}` | Yes (re-consent). Save grant first | V2 |
| E4 | Disable the service principal | `entra_disable_service_principal` | `PATCH /servicePrincipals/{id}` `accountEnabled=false` | Yes | Not Microsoft first-party; V2 for other users |
| E5 | Remove an authentication method added during the incident | `entra_remove_auth_method` *validate* | `DELETE /users/{id}/authentication/{method}/{id}` | Partly | Method added in the incident window (`entra.directoryaudits`) |
| E6 | Disable the account | `entra_disable_user` | `PATCH /users/{id}` `accountEnabled=false` | Yes | Not protected; E1 already done or proposed |
| E7 | Remove from a privileged role | `entra_remove_role` *validate* | `DELETE /roleManagement/directory/roleAssignments/{id}` | Yes (record first) | Role was added or abused in the incident |

Graph application permissions (*validate*): read `AuditLog.Read.All`,
`Directory.Read.All`; write `User.RevokeSessions.All`,
`User.EnableDisableAccount.All`, `DelegatedPermissionGrant.ReadWrite.All`,
`Application.ReadWrite.All`, `GroupMember.ReadWrite.All`.

Token lifetime: E1 revokes refresh tokens. Access tokens already issued stay
valid until expiry (up to about an hour) unless Continuous Access Evaluation
covers the resource. Say so on the card.

## Microsoft 365 mailbox

| ID | Action | Tool | API | Reversible | Pre-check |
|---|---|---|---|---|---|
| M1 | List inbox rules (read-only) | `m365_list_inbox_rules` | `GET /users/{id}/mailFolders/inbox/messageRules` | n/a | None |
| M2 | Delete a rule that forwards, deletes or hides mail | `m365_delete_inbox_rule` | `DELETE /users/{id}/mailFolders/inbox/messageRules/{ruleId}` | Yes (re-create). Capture first. One call takes all of a mailbox's malicious rule IDs; check `matches_all_mail` in M1 | V4 and M1 |
| M3 | Report SharePoint and OneDrive files accessed in the window (read-only) | Vectra Investigate `m365.sharepoint` | n/a | n/a | None |

Permissions (*validate*): `MailboxSettings.Read`, `MailboxSettings.ReadWrite`.
Mailbox-level forwarding (`Set-Mailbox -ForwardingSmtpAddress`) is an
Exchange Online setting, not an inbox rule. Clearing it needs Exchange
Online app-only access, a separate setup; propose it as a manual step.

## Azure control plane (ARM)

| ID | Action | Tool | API | Reversible | Pre-check |
|---|---|---|---|---|---|
| Z1 | Remove a role assignment | `azure_remove_role_assignment` | `DELETE .../roleAssignments/{id}` | Yes (record first) | V1 result row is a success |
| Z4 | Assign an Azure Policy deny for the technique | Manual | Policy | Yes | Technique repeated |
| Z5 | Restore a deleted diagnostic setting | `azure_restore_diagnostic_setting` | `PUT .../diagnosticSettings/{name}` | Yes | V1: delete result is a success |
| Z7 | Disable shared-key access on a storage account | `azure_disable_shared_key` | `PATCH` storage account `allowSharedKeyAccess=false` | Yes | Callers use Entra auth |
| Z8 | Restrict Key Vault network (default deny, allow list) | `azure_restrict_vault_network` | `PATCH` vault `networkAcls` | Yes | Legitimate callers known |
| Z6 | Regenerate storage account keys | `azure_regenerate_storage_key` | `POST .../storageAccounts/{name}/regenerateKey` | **No.** Breaks callers on the old key | V1: `LISTKEYS` success; apps using keys listed |
| Z9 | Rotate Key Vault secrets | Manual | Key Vault data plane | **No** | V1: `SecretGet` exists (not just `SecretList`) |

Offer Z7 beside Z6 as the reversible option. Azure custom role (*validate*):
`Microsoft.Storage/storageAccounts/read` and `write`,
`Microsoft.KeyVault/vaults/read` and `write`,
`Microsoft.Insights/diagnosticSettings/read` and `write`,
`Microsoft.Authorization/roleAssignments/read`. Put
`roleAssignments/delete` and `regenerateKey/action` in a separate
approval-only role.

## AWS (IAM)

| ID | Action | Tool | Reversible | Pre-check |
|---|---|---|---|---|
| W1 | Deactivate a specific access key | `aws_deactivate_access_key` | Yes | V5: key still exists |
| W2 | Revoke sessions of an assumed role (inline deny where `aws:TokenIssueTime` is before now) | `aws_revoke_role_sessions` | Yes (remove policy) | E1 on the federated user first |
| W2b | Deny the attacker's `aws:SourceIp` on a shared role | `aws_deny_source_ip` | Yes | W2 would sign out legitimate admins |
| W3 | Delete an attacker-created user or key | Manual | **No** | V5; snapshot first |
| W5 | Tag the principal `soc:contained` | `aws_tag_principal` | Yes | Alongside any rung |
| W6 | Check whether the attacker IP is the customer's own Elastic IP (read-only) | `ec2 describe-network-interfaces` | n/a | Source IP is a cloud address |

A role assumed through Entra SAML can be re-assumed while the Entra session
lives: cut the identity provider (E1) before W2.

## Endpoint

| ID | Action | Tool | Reversible | Pre-check |
|---|---|---|---|---|
| H0 | Process and connection context (read-only) | `get_detection_context`, RTR `ps` and `netstat` | n/a | RTR enabled in the response policy |
| H1 | Block the SHA-256 on one host (IOC prevent, one-host group) | Falcon IOC and host group | Yes | Hash, not name or path |
| H2s | Kill one PID with a path guard (EC2 hosts) | AWS SSM `AWS-RunPowerShellScript` | **No**, and not durable alone | Same PID and path confirmed read-only first |
| H2 | Kill the process tree or quarantine the file | RTR Active Responder or a Fusion workflow *validate* | Kill no; quarantine yes | H0 |
| H4 | Network containment | Falcon | Yes | H1 to H2 insufficient, or spread |

A kill without H1 does not hold if the process restarts itself. Propose H1
with any kill. With SSM, build the script from structured values (PID, path
pattern), escape double quotes inside the JSON parameters, and verify with
`get-command-invocation` and a second source.

## Never agent-executed

`krbtgt` or service-account password resets for ticket forgery, and any
action on a protected object. Flag the need and route to a human.
