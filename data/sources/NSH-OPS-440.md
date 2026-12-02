---
document_id: NSH-OPS-440
title: EHR Downtime Coordination Card
tenant_id: northstar-health
department: clinical-operations
revision: 2026.1
status: active
effective_date: 2026-01-01
knowledge_version: 2026.1
allowed_roles: clinical_ops,compliance
target_pages: 5
---
FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE

# EHR Downtime Coordination Card

## Purpose and Limits

This runbook coordinates rooms, schedules, staffing communications, supplies, and administrative records when the electronic health record (EHR) is unavailable. It is intended for the Clinic Operations Coordinator and Site Lead. It contains no medical decision guidance and does not prescribe how care is delivered.

Do not enter patient information in the operations log, duty channel, facilities ticket, or IT incident reference. Approved downtime materials may contain fields for authorized clinical use; their custody and use are governed by the responsible business process, not this card.

## Prerequisites

Before each operating day, confirm that the sealed downtime kit is in its assigned secured location, its inventory seal is intact, and the current contact card is visible without opening it. The kit identifier is `DT-12`. Missing or damaged kits are reported to the Site Lead and custodian before opening.

The operations workstation must have access to the duty channel and a blank outage activity record. The designated record is `OPS-DT-LOG`. Keep it free of patient names, record numbers, appointment details, and screenshots from clinical systems.

## Roles

The **IT Duty Manager** determines system status, owns technical recovery, and supplies the restoration notice. The **Site Lead** approves operating arrangements and broader communications. The **Clinic Operations Coordinator** tracks elapsed time, opens materials when the trigger is reached, maintains the administrative timeline, and coordinates room and scheduling messages. Functional supervisors account for their own staff and supplies.

## Starting the Timer

Start one elapsed-time clock when a standard access attempt fails and IT confirms EHR unavailability, or when the official IT status channel posts a confirmed outage. Do not restart it for reports from other workstations. Record the confirmation source, time, affected locations, and IT incident reference. A slow response or isolated device problem remains an IT service issue until the common service is confirmed unavailable.
[[PAGE]]
# EHR Downtime Coordination Card — 2

## Activation Threshold

After `8 minutes` of confirmed EHR unavailability, the coordinator opens `DT-12`. Measure from the confirmed-unavailability time, not the first informal message. If service returns before the threshold, record the event in the shift log; do not break the kit seal solely to document a brief interruption.

The Site Lead may authorize earlier preparation when IT reports a widespread event with no near-term estimate. Preparation may include notifying supervisors and clearing space for approved materials. Opening the kit early requires the Site Lead’s time-stamped direction in `OPS-DT-LOG`.

## Activation Steps

1. Announce EHR downtime coordination with the confirmed start time through approved internal channels.
2. Open the kit, compare contents with the inventory, and note the seal number. Report shortages without delaying available materials.
3. Start `OPS-DT-LOG` with the site, date, coordinator role, IT reference, confirmation time, activation time, and locations affected.
4. Place approved administrative signs and routing aids at assigned work areas. Do not improvise patient-facing instructions or alter controlled forms.
5. Ask functional supervisors to confirm receipt, staffing constraints, and supply needs. They remain responsible for their own processes.
6. Set the first status checkpoint and identify who will cover the log if the coordinator changes shifts.

## Initial Verification

Within the first cycle, confirm that the inventory is recorded, the Site Lead received the message, IT has a live incident, and every affected function has an acknowledged contact. A function that does not respond is listed as unconfirmed and called through its duty path.

Check whether the disruption is part of a power, network, or building event. Related problems receive their own Facilities or IT records, while the downtime log cross-references them. Avoid combining technical diagnoses in the operations narrative.

If another site appears available, do not send work there without Site Lead approval. Space, staffing, access, and system capacity must be confirmed before relocation.
[[PAGE]]
# EHR Downtime Coordination Card — 3

## Status Logging Cadence

During an active outage, status is entered every `15 minutes` in `OPS-DT-LOG`. The interval runs from the last scheduled checkpoint even when nothing material changes. A no-change entry still identifies the IT source, current operating constraint, open supply or staffing issue, and next checkpoint.

If a significant change occurs between checkpoints, add an event entry immediately and retain the scheduled cadence. Significant changes include another site becoming affected, loss of a temporary area, severity increase, a new restoration estimate, or a decision changing site hours.

## Required Fields

Each update records local time and zone, authoring role, IT reference, sites or areas affected, current operating state, actions completed, pending dependencies, restoration estimate if supplied by IT, and next update. Use “no estimate provided” when appropriate; do not create a forecast from informal comments.

The log may state that approved downtime processes are active, but it may not reproduce patient lists or describe individual care. Aggregate counts are included only when an approved operational report supplies them for staffing or supply planning.

## Communications

The Site Lead approves messages about access, hours, rooms, and staffing coordination. IT owns statements about technical cause and recovery. Functional supervisors instruct their own teams. The coordinator consolidates these sources into a brief operational summary without changing their meaning.

Use a subject line containing the site and IT reference. State the confirmed outage start, present arrangement, current dependency, and next update. Correct errors with a new message that names the corrected item rather than silently editing a prior notice.

## Shift Handoff

The outgoing coordinator reviews the open kit inventory, timeline, next checkpoint, missing acknowledgments, temporary signs, related tickets, and latest IT statement with the incoming coordinator. Both initial the handoff line. The incoming role publishes the next scheduled entry; the timer and cadence continue without resetting.
[[PAGE]]
# EHR Downtime Coordination Card — 4

## Restoration Notice

Only the IT Duty Manager or designated incident owner may provide the technical restoration notice. A successful login at one workstation does not end sitewide coordination. Record the notice time and ask the Site Lead to begin operational verification.

## Verification Steps

1. Confirm that IT identifies the affected service as restored or stable for verification.
2. Ask each functional supervisor to complete the approved non-patient workflow check. Record only pass, fail, time, and reporting role.
3. Keep downtime materials in place while any required area remains unable to complete its check.
4. Report failed verification to IT under the existing incident unless IT directs a separate ticket.
5. When required checks pass, obtain Site Lead approval to end active coordination.

If service becomes unavailable during verification, add the recurrence time to `OPS-DT-LOG`, retain kit custody, and resume status logging. Do not treat the brief return as completed restoration.

## Reconciliation and Kit Recovery

Functional supervisors return unused controlled materials and report disposition of used materials through their established process. The coordinator inventories reusable signs, instruction cards, clipboards, and administrative trackers. Patient-related documents never enter the operations case or general kit inventory.

Mark depleted or damaged stock on the replenishment sheet, reseal recovered contents when permitted, and send the request to the kit owner. Record the new seal number or state that the kit awaits replenishment. An incomplete kit is unavailable for deployment until released by the custodian.

## Rollback

If recovery fails after materials have begun to be removed, stop removal, return remaining items to their areas, and notify the Site Lead. Resume logging from the recurrence time. List which functions had transitioned and ask supervisors to confirm their current arrangement. IT continues recovery under its incident process.
[[PAGE]]
# EHR Downtime Coordination Card — 5

## Closeout

The Site Lead confirms the operational end after required functions accept restoration. The coordinator enters the final IT reference, verification results by function, disposition of temporary materials, kit status, remaining supply actions, and unresolved facility or staffing issues. The final entry names the owner and due date for every open item.

Store the completed operations log in the approved internal repository. Do not attach IT diagnostics or records controlled by another function. A compliance matter is submitted separately under NSH-COMP-310.

## Exceptions and Escalation

When the kit cannot be located, notify the Site Lead and contact the backup-kit custodian listed on the current site card. The Site Lead determines whether approved materials can be obtained from another Northstar site. Staff may not download unapproved forms or recreate controlled documents from memory.

When the coordinator cannot reach IT, use primary and backup functions in NSH-OPS-460. Apply NSH-OPS-470 when the operational impact requires severity or duty acknowledgment. A missed status entry is corrected when discovered and labeled late; prior timestamps are not changed.

## Readiness Checks

Site Leads include the kit seal, storage access, contact card, and blank log in the monthly readiness review. Quarterly exercises test timing from confirmed unavailability, kit opening, a 15-minute update, shift handoff, failed restoration verification, and replenishment. Exercise materials are clearly marked as drills.

## Related Documents

- NSH-OPS-410, Clinic Operations Coordination Manual 2026
- NSH-OPS-430, Operational Incident Coordination Guide
- NSH-OPS-460, Functional On-Call Rota
- NSH-OPS-470, Operational Escalation Matrix

## Revision History

## Card Administration

The kit custodian and Site Lead review this card after every activation, including a drill activation. They compare the confirmed-outage time, threshold calculation, seal record, distribution of materials, scheduled status entries, shift custody, recovery checks, and replenishment. A problem with a controlled form goes to its form owner; it is not corrected by editing a local kit copy.

If the operations repository is unavailable, maintain the blank approved paper log stored with the kit. Number pages, record the start and end time, and keep the log under coordinator custody. When the repository returns, file the original through the approved route and cross-reference the IT service record. Do not transcribe patient-related downtime material into the operations log.

The Director of Clinical Operations approves changes to coordination steps. IT approves statements about confirmation and restoration authority. Site-specific storage details belong on the controlled contact card so this enterprise card can remain consistent across locations.

| Revision | Effective date | Summary |
| --- | --- | --- |
| 2026.1 | 2026-01-01 | Issued the activation threshold, kit identifier, status cadence, verification, and rollback steps. |

