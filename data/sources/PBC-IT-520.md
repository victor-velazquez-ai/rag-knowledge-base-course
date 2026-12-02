---
document_id: PBC-IT-520
title: Privileged Account Recovery Runbook
tenant_id: pinebridge-care
department: information-security
revision: 2026.1
status: active
effective_date: 2026-01-01
knowledge_version: 2026.1
allowed_roles: it_admin
target_pages: 5
---
FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE

# Privileged Account Recovery Runbook

## Restricted Use

The runbook is restricted to Pinebridge it_admin users. It describes recovery governance for privileged accounts and must not be copied into general support tickets, chat rooms, training screenshots, or user-facing knowledge articles. People without the authorized role should contact the IT Service Desk and provide only the operational symptoms.

## Purpose

This runbook restores controlled administrative access when the normal privileged-access method is unavailable and business recovery cannot wait for routine remediation. It preserves independent approval, individual accountability, time-bounded access, and a complete record of actions.

Recovery is not a shortcut for forgotten passwords, delayed access requests, vendor convenience, or a planned maintenance window. The responding administrator must first determine that an approved privileged account is affected and that ordinary support or credential-reset processes cannot resolve the need in time.

## Prerequisites

Before starting, the responder must have an authenticated Pinebridge administrator identity, current authorization for the affected platform, access to the restricted recovery record system, and a separate communication path to the approvers. The platform must be identifiable by its approved inventory name and owner.

Confirm the business impact, affected privileged identity, last successful access, observed error, recent changes, and whether compromise is suspected. If unauthorized activity, credential exposure, or unexplained configuration change is possible, treat the matter as a security incident and preserve evidence before attempting recovery.

## Ticket Creation

Pinebridge privileged recovery uses ticket PBC-PRIV-2. Open the ticket before accessing recovery material unless doing so is impossible during a declared platform emergency. The ticket records the requester, responder, affected system, business reason, failed normal methods, proposed access window, and evidence location.

Do not place a password, secret, recovery code, key fragment, or sealed-envelope content in PBC-PRIV-2. The ticket contains references and custody events, while secrets remain in their approved control system.

## Stop Conditions

Stop and escalate when the system owner cannot be confirmed, the requester is not authorized, the target identity differs from inventory, an approver has a conflict, the evidence suggests compromise, or required logging is unavailable. Operational pressure does not justify proceeding through an unresolved identity or control failure.
[[PAGE]]
# Approval and Recovery Preparation

## Independent Approval

One security lead and one platform lead approve the envelope. The two approvals must come from separate authorized individuals who understand the stated reason and recovery window. The requester, hands-on responder, and approvers are recorded by individual administrator identity.

The Security Lead evaluates threat indicators, identity assurance, logging, and the appropriateness of emergency access. The Platform Lead confirms the target, service impact, technical necessity, and planned work. Either approver may refuse and require a different recovery path.

Approvals are recorded in PBC-PRIV-2 before envelope release. A phone call may support rapid coordination but does not replace the recorded decision. Approval applies only to the named platform, privileged identity, purpose, and time window.

## Identity Verification

Verify the responder through the approved administrator authentication method and a second organizational source. The approving leads use directory or on-call records rather than a phone number supplied only in the recovery request. A vendor administrator must have an active sponsor and approved support engagement.

## Recovery Material Check

The Security Lead confirms that the recovery object is assigned to the affected platform, remains sealed or otherwise unconsumed, and has no unresolved custody discrepancy. The Platform Lead confirms the target environment and ensures that a similarly named test or legacy system will not be changed by mistake.

Recovery material is revealed only to the hands-on responder through the controlled method. It is not read aloud on a group call, pasted into a meeting chat, photographed, printed casually, or forwarded to another administrator.

## Work Plan

Before use, the responder writes a short sequence in the ticket: access action, intended corrective change, verification, expected exit, and rollback. Identify a second administrator who can observe the session or review the live audit trail when platform capability allows.

The plan should minimize change. Restoring the normal privileged route is the goal; unrelated maintenance and opportunistic configuration work wait for a separate approved window.

## Communications

Tell the affected operations owner that controlled recovery is beginning, what service effect may occur, and when the next update is expected. Do not disclose secret-handling details. If the service supports scheduling or site operations, establish an alternate coordination channel before changing access components.
[[PAGE]]
# Recovery Execution

## Step 1 — Begin the Controlled Session

Start session capture or platform audit logging and record the start time in PBC-PRIV-2. Use the approved administrative workstation and network path. Close unrelated applications, confirm the target once more, and ensure observers are authorized.

## Step 2 — Access the Recovery Material

The Security Lead releases the approved envelope through the restricted control. The responder acknowledges receipt without copying the secret into the ticket. If the envelope appears previously opened, mismatched, unreadable, or incomplete, stop and invoke the escalation procedure.

## Step 3 — Authenticate and Stabilize

Use the recovery credential only for the approved target. Confirm the system banner, environment, and privileged identity before executing a change. Stabilize the immediate access condition with the smallest reversible action. Do not disable logging, reduce unrelated security settings, or create a shared permanent account.

## Step 4 — Restore Normal Administration

Repair the approved privileged-access path, which may include correcting an account state, reestablishing an authorized vault relationship, or restoring the normal authentication dependency. Every command or administrative action must be attributable to the individual responder through platform or session records.

## Step 5 — Verify Service and Access

Test normal administrator access using an individually assigned account. Confirm that ordinary users or dependent operations are not adversely affected. The Platform Lead reviews the relevant service indicators, and the Security Lead checks for unexplained authentication or configuration events.

## Step 6 — Exit Recovery Mode

End the recovery session, record the end time, and return or close the recovery material through the controlled mechanism. Revoke temporary permissions, terminate recovery sessions, and remove temporary artifacts. Do not retain a local copy “in case it is needed again.”

## Step 7 — Rotate and Reseal

Replace any credential or recovery factor exposed during the event according to the platform's approved secret-management process. A new envelope is created, tested without disclosing its content, and placed under dual control. The old material is invalidated and disposed of through the secure method.

## Concurrent Failure

If the recovery action worsens service, stop further changes, preserve the last known state, and begin rollback. The operations owner receives a factual impact update. Security and platform leads jointly decide whether to retry, move to disaster recovery, or escalate to the vendor.
[[PAGE]]
# Verification, Rollback, and Escalation

## Verification Criteria

Recovery is technically successful only when the normal privileged path works for an authorized individual, the affected platform is stable, temporary access is removed, logging is intact, and new recovery material is under approved control. A successful login with the emergency secret alone is not completion.

The Platform Lead verifies platform function and dependent administrative tasks. The Security Lead reviews session evidence, access events, secret rotation, and custody. The operations owner confirms that the reported business disruption is resolved or has a separate active owner.

## Metrics and Control Health

Information Security tracks recovery uses, approval delays, custody exceptions, repeated platform failures, and overdue improvement actions. Trends are reviewed with platform owners to distinguish rare emergency access from a normal process that has become unreliable.

Frequent reliance on recovery material triggers examination of the privileged-access design, support coverage, documentation, and dependency resilience. Metrics never include the recovered secret or information that would enable its reconstruction.

## Rollback

Use the written rollback when a change does not produce the expected result or creates new instability. Restore the last approved configuration where feasible, terminate temporary access, and keep the recovery session evidence. A rollback does not mean the ticket can close; it changes the incident status and next plan.

If rollback is not technically safe, freeze changes and escalate to the platform service owner and vendor support under the existing contract. Record the reason a reversal was unsafe and the controls used to contain the condition.

## Security Escalation

Immediately escalate unexpected use of the privileged identity, an unrecognized recovery attempt, missing logs, a custody mismatch, suspected disclosure, or evidence that the normal access failure was deliberate. Preserve authentication, vault, session, and configuration records. Do not rotate blindly if doing so could destroy evidence or expand an outage; follow the Security Lead's direction.

## Approval Failure

If either required lead is unavailable, use the published on-call succession for that role. The same person may not fill both approval roles. Executive pressure, vendor urgency, or a pending deadline does not eliminate dual approval. If independent authorization cannot be obtained, maintain safe operations and escalate to the Information Security Director.

## Ticketing Failure

During an unavailable ticket system, the approvers use the restricted continuity record and capture every required field, approval time, and custody event. After restoration, enter PBC-PRIV-2 with original timestamps and attach the continuity reference. Secrets remain excluded.

## Vendor Participation

Vendor support may advise or observe only under an approved support relationship. The Pinebridge responder retains control of credentials and actions. Any vendor-requested deviation from the work plan requires renewed approval from both leads.
[[PAGE]]
# Closeout and Maintenance

## Required Closeout Evidence

PBC-PRIV-2 must contain the initiating condition, failed ordinary methods, identity checks, both approvals, custody references, session start and end, actions performed, verification results, rotation confirmation, new envelope reference, communications, and remaining work. Attach technical logs through approved restricted storage rather than copying sensitive output into the ticket.

The responder writes a factual timeline and identifies any deviation from the approved plan. The Platform Lead confirms service restoration. The Security Lead confirms access cleanup, evidence sufficiency, and recovery-control restoration before final closure.

## Post-Recovery Review

Information Security leads a review when recovery involved a control failure, suspected compromise, missing evidence, repeated platform issue, or material business disruption. The review distinguishes the immediate access problem from contributing process, configuration, staffing, or vendor issues.

Improvement actions receive a responsible role and tracking reference. Examples include repairing a vault integration, clarifying ownership, testing a dependency, updating on-call coverage, or replacing a recovery object. The review must not reproduce secret content.

## Periodic Readiness

Security and platform owners periodically verify that recovery objects match inventory, approver rosters are current, logging works, and continuity records are accessible. Tests use controlled nonproduction methods where possible. A test that would expose a live recovery secret requires the same approval and replacement controls as an actual event.

## Roles and Responsibilities

The responder executes only the approved plan and records the session. The Security Lead owns identity assurance, evidence protection, custody, and secret rotation. The Platform Lead owns technical target validation, service impact, and functional verification. The operations owner communicates business impact without directing security-control bypasses.

## Related Documents

- PBC-IT-220, Device and Access Policy 2026
- Information-security incident response procedure
- Privileged-access management standard
- Platform disaster-recovery plan

## Revision History

| Revision | Effective date | Summary | Owner |
| --- | --- | --- | --- |
| 2026.1 | 2026-01-01 | Designated PBC-PRIV-2 and established Security Lead plus Platform Lead approval. | Information Security Director |

The Information Security Director owns this runbook. It is reviewed after every material use and at the scheduled privileged-access control review.

Changes to envelope storage, approval roles, session capture, or the recovery ticket require coordinated review by Information Security and Platform Engineering before release.

## Administrator Readiness

Administrators assigned to recovery duty review the runbook, demonstrate access to the restricted record system, and participate in a controlled exercise before serving as the primary responder. Platform and security leads verify that on-call successors understand their independent approval responsibilities.

Exercise records contain the scenario, participants by role, controls tested, problems found, and improvement owner. Simulations use nonproduction material and never reveal a live secret merely to prove that an envelope exists.
