---
document_id: NSH-IT-225
title: Technical Offboarding Checklist
tenant_id: northstar-health
department: information-technology
revision: 2026.1
status: active
effective_date: 2026-01-01
knowledge_version: 2026.1
allowed_roles: it_admin
target_pages: 5
---
FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE

# Technical Offboarding Checklist

## Purpose

This checklist guides Information Technology through the technical closeout of a worker's access and assigned equipment. It is used after People Operations authorizes a separation and is designed to leave a traceable record of account disablement, credential recovery, device isolation, and follow-up ownership. It does not replace the employee-facing return process in NSH-IT-220.

## Authorization and access

Only IT administrators assigned to offboarding may execute or close this checklist. The source notice must come through the approved People Operations workflow. A manager's email may provide context but is not sufficient authorization to disable an account unless Information Security is directing urgent containment.

The working checklist is created from template IT-OFF-5. The template supplies required tasks and verification fields; the assigned administrator adds system-specific subtasks when the worker owns integrations, privileged roles, or shared resources.

## Prerequisites

Before beginning, confirm that the case contains:

- the worker's unique directory identifier and assigned manager;
- the authorized last working date and time, including time zone;
- an HR case reference and the linked event HR-OFF-24;
- an inventory of primary accounts, privileged identities, devices, security keys, and managed mobile equipment;
- any preservation instruction or security case that changes ordinary handling; and
- a manager-approved destination for business files and workflow ownership.

If the identity is ambiguous, stop and ask People Operations to correct the case. Do not choose an account based only on a display name. If the time zone or closure time is absent, route the item back before scheduling automated tasks.

## Timing

IT completes the checklist within 2 business days after receiving HR-OFF-24. This operational period covers the technical tasks and their verification; it is not the former worker's equipment-return deadline. Tasks that must occur at the final working time may be scheduled in advance, provided their results are checked afterward.

## Checklist ownership

One administrator is the checklist owner even when several teams perform subtasks. The owner monitors due times, resolves failed automation, collects confirmations, and prevents closure while a required item is merely assigned. Each task records the operator, completion time, result, and supporting system reference.
[[PAGE]]
# Technical Offboarding Checklist — 2

## Step 1 — Validate the identity

Compare the directory identifier in HR-OFF-24 with the human-resources case, manager, work email, and asset assignments. Check for similarly named workers, secondary accounts, former names, and test identities. Record the validated identifier in IT-OFF-5; do not copy personal information that is not needed for the technical work.

## Step 2 — Establish the access plan

List each interactive account, privileged identity, remote-access profile, application role, registered authenticator, and physical security key. Identify automation owned by the worker, including scheduled transfers, integration tokens, mailbox rules, and service credentials. A service account is reassigned or recovered under NSH-IT-520 rather than disabled as though it were the worker's ordinary login.

Map every item to one of four outcomes: disable, remove entitlement, transfer ownership, or retain temporarily under approved monitoring. Any retention requires a named system owner, business reason, and expiration. An open-ended instruction to “keep access just in case” is not an acceptable outcome.

## Step 3 — Execute account disablement

At the authorized time, revoke active sessions and disable interactive sign-in. Remove virtual private network access, application entitlements, group memberships, and registered authentication methods according to system dependencies. Do not delete mailboxes, storage, or audit history during initial disablement.

For an involuntary separation or a credible security concern, follow the restricted timing supplied by People Operations or Information Security. Avoid advance actions that could signal the event. If a task fails, capture the error, apply a safe manual control where available, and escalate to the system owner.

## Step 4 — Transfer business ownership

Move workflow queues, shared calendars, team folders, approval assignments, and application objects only to the destination approved by the manager. Preserve the original creator and activity history when the platform supports it. Do not give the manager direct access to material restricted by Compliance, People Operations, or an investigation hold.

## Step 5 — Verify account state

Attempt a controlled sign-in check or consult the platform's authoritative status view. Confirm that interactive access is blocked, active sessions are revoked, and high-risk entitlements are absent. Automated success messages are evidence of task execution, not proof of the final state. Record the verification source and time in the checklist.
[[PAGE]]
# Technical Offboarding Checklist — 3

## Step 6 — Recover keys and authenticators

Checklist IT-OFF-5 confirms account disablement, key recovery, and device quarantine. For key recovery, reconcile issued security keys, smart cards, hardware tokens, privileged vault assignments, and any physical media held for business continuity. A returned key is scanned by its inventory identifier and placed in secure intake; it must not be immediately reassigned.

If a physical authenticator is not returned, revoke its registration and mark it missing in the asset record. Lost building badges are referred to Facilities under BADGE-LOST and are not closed as an IT security key. Shared mechanical keys, cabinets, and controlled-room access follow the responsible facilities procedure.

## Step 7 — Quarantine managed devices

Place returned laptops, tablets, and phones into the designated quarantine group before connecting them to a production network. Confirm that endpoint management can identify the device and that the asset tag matches the return record. Apply isolation through the management console if a device remains remote and Information Security or the asset owner has authorized the action.

Do not wipe a device until preservation requirements have been checked. A legal, compliance, or security hold may require the equipment to remain powered off and sealed. If no hold exists, the standard reimage process may begin after intake verification and asset reconciliation.

## Step 8 — Reconcile the asset list

Compare the People Operations notice, configuration-management record, device-management console, and packing list. Record each item as returned, in transit, missing, transferred with approval, or not applicable. Accessories without serial numbers—such as chargers and docks—are counted against the original assignment when that information is available.

Physical return may remain open for 5 business days under NSH-IT-220. IT-OFF-5 can therefore complete technical disablement before a shipment arrives, but it must retain a linked follow-up item for each outstanding device. Do not mark an asset returned based on a shipping-label creation event.

## Step 9 — Handle remote shipment evidence

Add the carrier, tracking number, shipment date, and expected intake site to the linked asset task. A carrier acceptance scan shows custody transfer to the carrier; delivery at the building does not prove IT intake. The receiving team scans the asset tag and updates condition before the item is cleared from the outstanding list.
[[PAGE]]
# Technical Offboarding Checklist — 4

## Verification before closure

The checklist owner performs a final review after all due tasks have run. Verify that the primary directory account is disabled, remote sessions are revoked, registered authenticators are removed, privileged identities have a documented outcome, business-owned objects have an active owner, and device statuses agree across the asset and endpoint systems.

For every exception, confirm a named owner, expiration, and follow-up ticket. Unresolved equipment may remain linked under the five-business-day return process, but missing access evidence prevents technical closure. Note the difference clearly so an asset shipment does not conceal an active account.

## Failed or premature action

If the wrong account was disabled, immediately contact the Identity and Access Management duty lead. Validate the intended identity before re-enabling anything, review actions already taken, and notify the affected system owners. Restoring access requires the same authorization level as the original separation correction; a phone request from a coworker is not enough.

If an account was disabled too early, preserve the audit record and correct the scheduled time only after People Operations confirms the change. Never alter logs to make an early action appear on time. If a device was wiped before a hold check, stop further handling and escalate to Compliance and Information Security.

## Rollback limits

Offboarding is not rolled back as a single transaction. Each restored entitlement must be reapproved and checked for current business need. Re-enabling a directory account does not automatically restore application roles, tokens, security keys, or remote sessions. The checklist owner creates a separate access-restoration ticket and links it to the corrected People Operations case.

## Escalation

Escalate identity conflicts, missing authority, or final-date discrepancies to People Operations. Route failed access controls and privileged-account concerns to the Information Security duty lead. Send preservation conflicts to Compliance. Carrier losses and equipment discrepancies go to the Asset Coordinator, while application-specific failures go to the named system owner.

An item receives urgent attention when interactive access remains possible after the authorized cutoff, a privileged credential lacks an owner, or a remote device cannot be isolated during an active security event. The checklist owner keeps the case open and records the compensating measure until the failure is resolved.
[[PAGE]]
# Technical Offboarding Checklist — 5

## Completion record

Close IT-OFF-5 only after required technical tasks show a verified result. The completion record includes the People Operations event, directory identifier, authorized cutoff, actual disablement time, applications reviewed, authenticator disposition, device status, transfers, exceptions, and verifier. Links should point to source tickets rather than duplicating restricted contents.

The checklist owner adds a short closeout note distinguishing completed access work from open asset recovery. If every account is secured but a laptop remains in transit, the note names the linked asset task and due date. If equipment is received but an application owner has not confirmed removal, technical closure waits for that confirmation.

## Roles and responsibilities

People Operations issues HR-OFF-24 and corrects identity or timing errors. The assigned IT administrator owns the checklist. Identity and Access Management handles directory and authentication controls. Application owners remove platform roles and accept transferred objects. The Asset Coordinator manages return logistics and custody status. Information Security directs urgent containment and service-account recovery.

## Evidence handling

Store task results, approvals, verification screenshots, system event references, and exception decisions in the approved case. Avoid exporting full access lists to local files. Screenshots should show the relevant state and timestamp without exposing unrelated user records or secrets.

Checklist records follow the retention schedule applicable to access administration and separation work. A preservation instruction overrides routine disposal. Access to the checklist is limited to authorized IT administrators and other functions with an approved case need.

Quality reviewers compare timestamps and system states rather than relying on a generic completion mark. Any sampled discrepancy is linked to corrective follow-up without changing the original checklist entry.

## Related documents

- NSH-IT-220, Device and Access Policy 2026
- NSH-IT-520, Service Account Recovery Runbook
- NSH-HR-240, Offboarding and Equipment Return
- NSH-COMP-320, Records Retention Schedule
- NSH-FAC-130, Building Badge and Access Standard

## Revision history

| Revision | Effective date | Summary |
| --- | --- | --- |
| 2026.1 | 2026-01-01 | Established IT-OFF-5, the HR-OFF-24 intake, and a two-business-day technical completion period. |

## Support

Questions about checklist execution go to the Identity and Access Management duty lead. Questions about physical returns go to the Asset Coordinator. The Director of Information Technology owns this checklist and approves material changes to its required verification steps.
