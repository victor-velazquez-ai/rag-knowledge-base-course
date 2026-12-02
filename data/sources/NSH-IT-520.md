---
document_id: NSH-IT-520
title: Service Account Recovery Runbook
tenant_id: northstar-health
department: information-security
revision: 2026.1
status: active
effective_date: 2026-01-01
knowledge_version: 2026.1
allowed_roles: it_admin
target_pages: 5
---
FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE

# Service Account Recovery Runbook

## Purpose and authorization

This runbook restores a Northstar service account when its credential is unavailable, locked, suspected of exposure, or no longer usable by dependent systems. It is restricted to authorized IT administrators because recovery affects nonhuman identities, automated work, vault material, and system dependencies. Ordinary user reset procedures do not apply.

Privileged recovery begins with ticket category SEC-PRIV-7. The ticket identifies the account, system owner, business service, triggering condition, recovery lead, approvers, planned window, affected dependencies, and related security case. Never place a credential, envelope secret, private key, or active token in the ticket.

## Definitions

A **service account** is a nonhuman identity used by an application, scheduled task, integration, or platform component. The **recovery envelope** is the protected record containing approved recovery material and instructions. **Rotation** replaces a credential and updates authorized consumers. The **isolation branch** is the controlled path used when compromise or uncontrolled attempts are possible.

## Prerequisites

Before changing anything, confirm:

- the unique account identifier and authoritative owner;
- the service and environments that consume the credential;
- a current dependency inventory and rollback contact;
- a valid SEC-PRIV-7 ticket and linked security case when exposure is suspected;
- two eligible IT administrator approvers who are not the same person as the recovery operator;
- an approved maintenance window or emergency-change authority; and
- access to the credential vault, logging view, and service-health checks.

If the owner is unknown, stop and escalate to the Security duty lead. A team that happens to operate one dependent server does not automatically become the account owner.

## Safety rules

Do not test old credentials through repeated sign-in attempts, copy secrets into a command history, transmit recovery material through chat, or store temporary values in a local file. Use the approved vault injection and masked-entry workflows. Administrators work from managed devices and keep screen sharing limited to participants authorized for the recovery.

Recovery should change only what the approved plan covers. Renaming the account, altering permissions, or moving ownership during an urgent rotation introduces additional failure paths and requires separate authorization.

All participants confirm that their privileged sessions are individually attributable before the window begins.
[[PAGE]]
# Service Account Recovery Runbook — 2

## Recovery-envelope verification

Two it_admin approvers must verify the recovery envelope before credential rotation. Each approver confirms the envelope identifier, service-account identifier, owner, environment, last verification date, and integrity status through the vault workflow. The approvers record independent approvals in SEC-PRIV-7; one person may not approve twice under separate roles.

The recovery operator does not reveal or export the envelope merely to obtain approval. Approvers verify metadata and controlled integrity indicators. If the envelope is expired, damaged, mismatched, or already marked used, stop and contact the vault custodian and Security duty lead.

## Dependency review

Use the service inventory to identify applications, scheduled jobs, integration endpoints, agents, certificates, and standby systems that depend on the account. Classify each consumer as active, inactive, unknown, or outside the planned environment. Determine the update order so the old credential is not revoked before every required consumer can accept the replacement.

Review rate limits, lockout thresholds, caches, and delayed schedulers. A consumer that wakes only once a day can continue presenting an old secret long after an apparently successful rotation. Identify how to disable or update each delayed process before proceeding.

## Change plan

The recovery lead writes a short sequence containing the pre-change health state, credential-generation method, consumer update order, validation checks, old-credential revocation point, rollback boundary, and communications. For an emergency, the same elements may be concise but cannot be omitted.

The plan names the operator, verifier, system owner, and incident contact. It also states whether business continuity requires a temporary pause of automation. Operational owners receive timing and impact information, not the new secret.

## Pre-change verification

Confirm time synchronization, vault connectivity, audit logging, and access to the authoritative identity system. Capture current service-health indicators and the last successful run for critical jobs. Validate that monitoring can distinguish authentication failure from an unrelated application fault.

Place the account under controlled change monitoring. If unexpected authentication attempts appear before rotation, pause and reassess whether the isolation branch is required. Do not treat an existing green dashboard as proof that every dependency has been identified.

The recovery lead also confirms the communication path to operational owners and the point at which a failed change must be declared. That decision cannot be left until services are already disrupted.
[[PAGE]]
# Service Account Recovery Runbook — 3

## Standard rotation steps

1. Announce the authorized start in SEC-PRIV-7 and confirm that both approvals remain valid.
2. Open the protected vault workflow and generate a credential meeting the account's configured requirements.
3. Store the new value directly in the approved vault entry without displaying it in the ticket or change record.
4. Update consumers in the planned order through vault references or masked credential interfaces.
5. Restart or reload only the components that require it; avoid a broad restart when a targeted refresh is available.
6. Test each consumer using its normal health check, job result, or controlled transaction.
7. Disable the old credential after required consumers have passed and the rollback boundary has been reviewed.
8. Observe authentication logs for remaining use of the retired value or unexpected sources.
9. Mark the recovery envelope disposition and begin creation of replacement recovery material when required.

## Verification

The verifier checks the identity system, vault audit trail, consumer health, scheduled-job results, and authentication failures. Verification must cover the account's business function, not only a successful direct sign-in. Service accounts are not tested through interactive login unless that behavior is explicitly part of the approved design.

Confirm that the old credential no longer authenticates through the designated non-disruptive control. Check delayed and standby consumers at the times identified in the plan. A successful primary application with a failing backup integration is a partial recovery, not completion.

## Credential handling

The replacement secret remains in the vault and is delivered to systems through approved mechanisms. Administrators may not retain a personal copy, paste it into notes, or send it to the system owner. If a platform forces manual masked entry, the operator follows the protected entry procedure and clears any temporary interface state.

## Envelope renewal

When recovery material has been consumed or invalidated, the vault custodian creates a new envelope according to the dual-control process. The new record is tested without exposing its contents, labeled with the account and environment, and assigned a future review date. SEC-PRIV-7 records only the envelope identifier and verification outcome.

The custodian reconciles unused temporary vault objects after the rotation and confirms that no abandoned copy remains accessible.
[[PAGE]]
# Service Account Recovery Runbook — 4

## Isolation trigger SA-LOCK-19

Error SA-LOCK-19 requires the isolation branch, not a normal password reset. The error indicates that the account is locked in a context requiring controlled investigation of attempts and dependencies. Repeatedly unlocking or changing the password through an ordinary support tool can erase timing evidence and allow an uncontrolled consumer to relock the account.

## Isolation branch

1. Notify the Security duty lead and link the active incident case to SEC-PRIV-7.
2. Block or pause known consumers at the safest available control point.
3. Preserve authentication logs, lockout timestamps, source addresses, and recent configuration changes.
4. Identify unknown or stale consumers before issuing a replacement credential.
5. Rotate under the dual-approval process and enable only validated consumers in stages.
6. Monitor for attempts using the retired value and keep unrecognized sources blocked.

Security decides whether broader containment is required. The system owner explains operational consequences and selects an approved continuity method while automation is paused. No one should restore a failing consumer simply because it is noisy; its ownership and purpose must be confirmed.

## Rollback

Rollback is permitted only before the old credential has been revoked or when the plan includes a separately protected fallback. Do not reactivate a credential suspected of exposure. If the replacement causes failures after revocation, pause affected consumers, open the approved emergency path, and generate another controlled credential rather than recovering the compromised value.

Document each rollback decision, the last known safe state, affected services, and the next recovery attempt. The verifier must check that a partial rollback has not left different environments using untracked credentials.

## Escalation

Escalate immediately for unknown ownership, envelope mismatch, failed dual approval, evidence of secret disclosure, unexpected authentication sources, inability to isolate a consumer, or business impact beyond the authorized window. The Security duty lead owns incident containment. The platform owner manages technical recovery, and the operational leader manages continuity communications.

## Abort conditions

Stop the procedure if logging is unavailable, the vault audit trail fails, the wrong environment is selected, or the dependency list is materially inaccurate. Preserve the current state and decide whether a revised plan or emergency isolation is safer than continuing.
[[PAGE]]
# Service Account Recovery Runbook — 5

## Completion criteria

Recovery is complete when the new credential is stored in the approved vault, required consumers pass their health checks, the old value is disabled, delayed consumers have been addressed, authentication logs show no unexplained failures, and replacement recovery material has an owner. Both the operator and verifier acknowledge the result.

The SEC-PRIV-7 closeout records start and finish times, approvals, affected environments, consumer results, retired-credential status, envelope disposition, incident reference, exceptions, and monitoring handoff. It contains no recoverable secret material.

## Roles and responsibilities

The recovery lead coordinates the runbook and communications. Two eligible IT administrators approve envelope verification. The recovery operator performs the controlled rotation, while a separate verifier checks results. The service owner confirms dependencies and business function. The vault custodian maintains recovery material. Information Security directs isolation and investigation.

## Evidence and retention

Vault audit entries, identity events, change records, health results, approval records, and incident links form the recovery evidence. Export logs only to the approved restricted evidence location. Screenshots should avoid visible secrets and unrelated account information.

Records follow the applicable classes in NSH-COMP-320 and any active preservation instruction. Access remains limited to authorized IT administrators, Security responders, and oversight roles with a case need. General operations tickets may reference the recovery case without revealing its steps or contents.

Quarterly control review compares vault ownership, dependency inventories, approval eligibility, and recent recovery outcomes. Orphaned accounts and overdue envelope tests are assigned for correction. Reviewers never expose live material to demonstrate that a control exists.

## Periodic readiness

System owners review dependency inventories and recovery contacts on the established schedule. Vault custodians test envelope integrity through the approved non-disclosing process. Exercises verify approvals, health checks, rollback decisions, and continuity communication using fictional credentials and isolated systems.

## Related documents

- NSH-IT-240, Multi-Factor Authentication Support Standard
- NSH-IT-310, Security Incident Intake Standard
- NSH-COMP-320, Records Retention Schedule
- NSH-OPS-430, Operational Incident Coordination

## Ownership and revision history

The Director of Information Security owns this runbook. The Privileged Access Management lead maintains vault procedures and the system owners maintain dependency records.

| Revision | Effective date | Summary |
| --- | --- | --- |
| 2026.1 | 2026-01-01 | Established SEC-PRIV-7, dual envelope verification, and the SA-LOCK-19 isolation branch. |
