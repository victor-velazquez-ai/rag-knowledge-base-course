---
document_id: NSH-OPS-470
title: Operational Escalation Matrix
tenant_id: northstar-health
department: clinical-operations
revision: 2026.1
status: active
effective_date: 2026-01-01
knowledge_version: 2026.1
allowed_roles: clinical_ops,compliance,facilities,it_admin
target_pages: 5
---
FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE

# Operational Escalation Matrix

## Purpose and Scope

This standard classifies non-clinical operational disruptions and sets acknowledgment and leadership-update timing. It gives Site Leads, Clinic Operations Coordinators, and duty functions a common language without altering the authority of Facilities, IT, Compliance, or local management.

Apply the matrix to disruptions involving site access, utilities, rooms, scheduling infrastructure, supplies, staffing coordination, vendor logistics, shared administrative systems, or simultaneous failures across functions. Use the most serious current operational effect, not likely cost or the seniority of the reporter.

The matrix does not classify emergencies, privacy reports, information-security incidents, or clinical matters. Follow the controlling process for those subjects. Operational coordination may run alongside another response when one event affects site functions.

## Severity Families

Operational severity uses `OPS-S1` through `OPS-S4`. Security codes SEC-P1 through SEC-P4 remain separate from OPS severity. When an IT security event disrupts site operations, retain the `SEC-P` code in the IT record and assign an `OPS-S` level only to operational coordination.

## Definitions

**Acknowledgment** is a time-stamped response from the scheduled duty function accepting coordination or explicitly transferring it to another qualified function. Automated receipt and message-delivery indicators are not acknowledgment.

**Executive update** is a concise operational summary sent to the leadership distribution. The interval begins at classification and repeats at the listed cadence while that requirement is active. **Business day** means a Northstar administrative business day at the affected site. **Immediate** means the duty lead responds without waiting for routine review.

## Classification Rule

The Site Lead or designated coordination lead assigns the initial level and records observable effect. The level may rise or fall as conditions change. A lower classification does not erase a missed acknowledgment or update that became due under an earlier level.
[[PAGE]]
# Operational Escalation Matrix — 2

## Controlling Severity Table

| Severity | Acknowledge | Executive update | Coordination code |
| --- | --- | --- | --- |
| OPS-S1 | Immediate | 15 minutes | OPS-WAR-1 |
| OPS-S2 | 30 minutes | 60 minutes | OPS-WAR-2 |
| OPS-S3 | 2 hours | Next business review | OPS-LOG-3 |
| OPS-S4 | 1 business day | Not required | OPS-LOG-4 |

The acknowledgment column gives the maximum response time for the primary on-call function. The executive-update column states the first deadline and, for minute-based entries, the continuing cadence until the Site Lead changes classification or ends leadership reporting.

## Applying the Table

Record classification time, severity, reason, primary function, send time, and required acknowledgment in `OPS-INC-3` or the approved log. Put the coordination code in the subject line so the receiver can distinguish command traffic from routine requests.

For `OPS-S1`, contact the duty function synchronously as well as through the recorded channel. For `OPS-S2`, actively monitor through the 30-minute window. `OPS-S3` and `OPS-S4` may use the ordinary duty route unless conditions worsen.

If the primary acknowledges and transfers responsibility, the transfer must be accepted before the original interval expires. A transfer message without acceptance does not stop the clock. The primary remains accountable for obtaining coverage or escalating to backup.

## Starting and Stopping Timers

The acknowledgment timer starts when a qualifying request reaches the approved primary channel. If the channel is unavailable, it starts at the first attempt through the documented alternate route. Record the method and time.

Executive timing begins when severity is assigned. A higher level starts its shorter cadence immediately. A lower level takes effect after the lead records support and informs the distribution. A final restoration summary is still required under the incident guide even when the table says no executive update.
[[PAGE]]
# Operational Escalation Matrix — 3

## OPS-S1 — Critical Operational Disruption

Use `OPS-S1` for a widespread or rapidly expanding loss of essential site operations requiring continuous cross-functional direction. Examples include loss of safe building access across an occupied site, concurrent utility and network failures, or a multi-site administrative-system outage without a workable arrangement.

The duty lead gives an `Immediate` acknowledgment. The coordination lead opens `OPS-WAR-1`, confirms Site Lead authority, assigns workstream owners, and issues the first executive update within `15 minutes`. Updates continue at that interval until leadership approves another cadence or the event is reclassified.

This label does not authorize an unqualified role to direct technical recovery, vendor work, or compliance decisions. It accelerates coordination; each subject-matter owner keeps control within its function.

## OPS-S2 — Major Operational Disruption

Use `OPS-S2` when a significant site function is unavailable or constrained and coordinated action is needed, but an approved temporary arrangement can sustain operations. It also applies when a significant facilities alert misses two required acknowledgments.

The primary acknowledges within `30 minutes`. The lead uses `OPS-WAR-2` and provides the first executive update within `60 minutes`. Further updates follow that interval while the level remains active unless the Site Lead documents a shorter cadence.

Examples include a prolonged room-area closure, an unaccepted building alert, a critical supply delivery failure affecting the day’s plan, or an outage requiring coordinated downtime at one site.

## S1 and S2 Update Content

Leadership updates contain event start, affected sites and functions, present arrangement, severity basis, completed actions, limiting dependency, workstream owner, and next update. Exclude patient details, employee medical information, unverified cause, and restricted technical evidence.

If no restoration estimate exists, say so. Attribute estimates to the vendor or service owner. Correct changed estimates in the next update and retain the earlier statement in the timeline.
[[PAGE]]
# Operational Escalation Matrix — 4

## OPS-S3 — Managed Operational Constraint

Use `OPS-S3` for a contained disruption requiring ownership across shifts or functions but not materially threatening the current operating plan. Examples include a restricted area with an approved alternate route, delayed vendor repair with adequate temporary capacity, or a noncritical shared tool with an accepted workaround.

The primary acknowledges within `2 hours`. The lead uses `OPS-LOG-3`. A separate timed executive message is not required; summarize the event at the `Next business review`. The Site Lead may request an earlier update when a site transition or vendor decision makes ordinary review too late.

## OPS-S4 — Routine Tracked Issue

Use `OPS-S4` for an issue needing a visible owner and due date that can be handled within planned work. Examples include minor signage replacement, a future access-list correction, or replenishment of nonurgent coordination supplies.

The owner acknowledges within `1 business day` and records `OPS-LOG-4`. An executive update is `Not required`. Routine status stays in the normal work system unless the issue becomes part of a larger case.

## Reclassification

Reassess when the affected footprint changes, an arrangement fails, acknowledgment is missed, a new dependency appears, or restoration is confirmed. Record former level, new level, effective time, reason, and approving role. Notifications use the new requirements from that time forward.

A late S3 or S4 response may justify escalation, but lateness alone does not determine severity. Consider the resulting operational effect. If delay creates a major constraint, move to S1 or S2 and contact backup.

## Multiple Sites

Classify the combined effect when sites share one cause and recovery plan. A location with a different condition may receive a child case and separate severity. The master record states which timer governs each site so acknowledgment and updates are not assumed from another location’s response.
[[PAGE]]
# Operational Escalation Matrix — 5

## Missed Acknowledgment Procedure

1. Preserve the original contact time and channel in the operations record.
2. Contact the backup function in NSH-OPS-460 and give the original elapsed time.
3. Inform the Site Lead that ownership is pending; do not postpone an executive update while searching for a lead.
4. For S1 or S2, ask the backup to establish the coordination channel and accept interim ownership.
5. Record eventual acknowledgment, reason for delay if supplied, and resulting reclassification.

The timer never restarts because a message was forwarded or resent. If primary and backup routes fail, the Site Lead contacts the department manager and Director of Clinical Operations.

## Roles and Responsibilities

The **Site Lead** approves classification and site changes. The **coordination lead** maintains timers, decisions, and executive messages. The **primary duty function** acknowledges and establishes qualified ownership. The **backup function** provides continuity after a missed contact. Department owners verify facts and control recovery within their authority.

## Training and Review

Authorized coordinators complete an annual exercise distinguishing operational severity from `SEC-P` security priority. Quarterly drills include a severity change, backup transfer, and executive update based on incomplete vendor information.

Clinical Operations reviews S1 and S2 cases after closeout for classification times, met or missed acknowledgments, update cadence, and transfer acceptance. The review assigns a role owner to each corrective action.

## Related Documents

- NSH-OPS-410, Clinic Operations Coordination Manual 2026
- NSH-OPS-430, Operational Incident Coordination Guide
- NSH-OPS-460, Functional On-Call Rota
- NSH-IT-310, Security Incident Response
- NSH-FAC-210, Maintenance Service Levels

## Revision History

## Matrix Administration

The Director of Clinical Operations owns this matrix. Facilities, IT, and Compliance review proposed changes for conflicts with their own priorities and notification duties. A change to one timing cell requires a new published revision; a local message or event decision cannot permanently amend the table.

Site Leads keep a current matrix link in the duty channel and remove obsolete printed job aids. During exercises, evaluators calculate deadlines from a stated classification time and verify that forwarding, backup activation, and reclassification are handled without resetting elapsed obligations.

After each S1 or S2 event, the owner reviews whether the chosen level reflected observable impact, whether primary and backup contacts were used correctly, and whether leadership received usable statements on time. Findings are recorded as process improvements. They do not retroactively change the event’s classification or erase a late response.

Questions about security priority remain with IT Security. Questions about a facilities service priority remain with Facilities. The OPS matrix governs only the cross-functional operational layer described here.

| Revision | Effective date | Summary |
| --- | --- | --- |
| 2026.1 | 2026-01-01 | Issued the four-level matrix, coordination codes, and response intervals. |

