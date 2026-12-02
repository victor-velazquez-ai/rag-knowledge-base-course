## FICTION - INTERNAL OPERATIONS ONLY - NO PATIENT DATA - NOT MEDICAL ADVICE

## Operational Incident Coordination Guide

## Purpose and Scope

This guide establishes one coordination method for disruptions that affect more than one Northstar Health operating function. It applies to site access failures, utility interruptions, supply shortages, unavailable shared systems, vendor delays, and other events that require a common operating picture. It does not replace emergency instructions, information-security response, or compliance reporting.

The guide is used by Clinic Operations Coordinators, Site Leads, Facilities Duty Leads, IT Duty Managers, and Compliance Duty staff. Routine work orders and ordinary service tickets remain in their normal queues unless their combined effect disrupts site operations. No entry in a coordination record may contain patient information.

## Coordination Record

The Site Lead opens OPS-INC-3 when a cross-team operational disruption needs an assigned lead, shared timeline, restoration dependency, or recurring status. The case is the operating record for decisions, owners, dependencies, and summaries. It is not the reporting form for a privacy, compliance, safety, or security obligation.

The initial entry identifies the affected site or service, discovery time, reporting function, present operational effect, lead role, and next review. Confirmed observations are separated from estimates. If the event began before the case was created, note both discovery and case-opening times.

## Key Terms

Coordination lead means the role accountable for the common operating picture. Workstream owner means the function responsible for one recovery activity. Operational effect describes a constraint on rooms, scheduling, supplies, staffing coordination, facilities, or shared business systems. Restoration means the affected function has returned to an accepted operating condition; it does not mean every follow-up task is complete.

## Authority

The Site Lead approves local operating changes. Facilities and IT control work within their technical areas. Compliance decides reporting obligations. The coordination lead may request updates and expose dependencies but may not accept a task for another function or distribute its restricted evidence.

## Operational Incident Coordination Guide - 2

## Incident Intake Procedure

1. Receive the report through the operations duty channel, service desk, facilities dispatch, or a direct Site Lead notification. Ask for the site, affected function, onset time, and observable impact.
2. Determine whether immediate emergency action is underway. Do not delay that response to create a coordination case.
3. Check active operations cases for the same occurrence. Add the report to an existing case when location, cause, and time window indicate one disruption.
4. Open OPS-INC-3 if two functions must work together, a duty role must be engaged, or a restoration dependency exists.
5. Assign a coordination lead and at least one workstream owner. Each function accepts and manages its own work.
6. Set initial severity under NSH-OPS-470. Record the rationale and next assessment time.

## Initial Operating Picture

The first summary should be useful to someone who has not read the message thread. It states what is unavailable, what remains available, which locations are involved, what temporary arrangement has been approved, and which function owns the limiting dependency. Use clock times with the applicable time zone.

Do not present an unverified cause as fact. Phrases such as "under Facilities review" distinguish ownership from diagnosis. When reports conflict, record both observations and name the role that will verify them.

## Separate Reporting Duties

Compliance reporting follows NSH-COMP-310 and its deadline of 24 hours. Opening an operations case does not submit, pause, or satisfy that report. A person who identifies a potentially reportable matter sends it through the compliance channel even if the operational effect has ended.

Information-security events keep their SEC-P severity code and IT incident record. The operations lead may cross-reference the IT ticket, but does not convert SEC-P to an OPS-S classification. Access to technical evidence remains controlled by IT.

## Early Review

Within the first cycle, confirm the case distribution, duty contacts, temporary arrangement, related ticket numbers, and next update. If the event crosses a shift, schedule a direct handoff rather than expecting the next coordinator to infer state from messages.

## Operational Incident Coordination Guide - 3

## Active Coordination Cycle

The lead runs a short cycle of assess, assign, confirm, and publish. At each review, workstream owners report completed actions, current constraints, expected decision points, and the next reliable update. "No change" is useful only when it includes the owner and next checkpoint.

For a multi-site event, maintain one master case when cause and recovery plan are shared. Add a location table showing open, constrained, or restored state for each site. A child case is appropriate when a location has a distinct cause, local vendor, or different restoration authority.

## Status Message Format

Each distributed update contains:

- the case number and severity;
- the timestamp and reporting role;
- the present operational effect;
- actions completed since the prior update;
- open workstreams and role owners;
- the next decision or dependency; and
- the next scheduled update.

Messages describe changes rather than reproduce the full case history. Distribution is limited to functions that need the status for operational work; broader leadership updates follow NSH-OPS-470.

## Handoffs Between Leads

Before a shift change, the outgoing lead reviews the timeline with the incoming lead. They confirm severity, open workstreams, vendor references, temporary arrangements, next update time, and any approaching reporting deadline. The incoming lead adds an acceptance entry; the outgoing lead remains responsible until that entry appears.

If a lead becomes unexpectedly unavailable, the Site Lead assigns a replacement. The replacement reconstructs the state from the case, calls each active owner, and publishes a corrected summary if the record is incomplete. Missing history is identified as a gap rather than filled with assumptions.

## Decision Log

Record decisions that change site hours, room availability, vendor access, supply allocation, or update cadence. Each entry includes the approving role, effective time, basis, and reversal condition. Technical remediation stays in the Facilities or IT system; the operations case captures the dependency and outcome needed for coordination.

When severity changes, preserve the earlier classification and time. Add the new level, reason, accepting role, and next required notification.

## Operational Incident Coordination Guide - 4

## Restoration Verification

Do not close the case on the first report that service has returned. The responsible owner confirms restoration, and a site role verifies that the operational effect has ended. For shared applications, verification may include a standard non-patient workflow. For facilities, it may include an occupied-area check, access-panel confirmation, or vendor completion notice.

Remove temporary workarounds deliberately. The owner states what signs, routing messages, materials, or trackers were deployed and who will retrieve or reconcile them. If an arrangement continues after service returns, it becomes an open closeout action with a due date.

## Case Closeout Procedure

1. Confirm every affected location has accepted restoration or has a separately approved constraint.
2. Record restoration time and the roles that supplied and verified confirmation.
3. Reconcile action items, related tickets, vendor references, and temporary materials.
4. Confirm required compliance or security records were routed to their owners. Do not attach restricted evidence.
5. Publish a final summary stating duration, operational effect, resolved dependencies, and remaining work.
6. Assign one owner and date for each unfinished improvement before closing the case.

## Reopening and Recurrence

Reopen OPS-INC-3 when the same disruption returns before closeout is complete and the service, location, and likely cause remain connected. Add a recurrence timestamp and reassess severity. Start a new case when the prior event was closed and the new occurrence needs a distinct timeline. Cross-reference the earlier case for trend review.

## Record Quality

Use role titles rather than employee names in broadly distributed summaries. Corrections are entered as new timestamped notes that identify the superseded statement. Attachments may include operational artifacts such as facility maps, vendor work confirmations, or blank downtime inventories; patient data is prohibited.

The Clinical Operations Manager samples closed cases monthly for missing owners, unexplained severity changes, overdue actions, and incomplete handoffs. Repeated findings become quarterly drill scenarios.

## Operational Incident Coordination Guide - 5

## Roles and Responsibilities

| Role                 | Responsibilities                                                                                     |
|----------------------|------------------------------------------------------------------------------------------------------|
| Site Lead            | Opens or authorizes the case, confirms local impact, approves site changes, and accepts restoration. |
| Coordination Lead    | Maintains the timeline, conducts review cycles, and publishes summaries.                             |
| Facilities Duty Lead | Owns facilities diagnosis, dispatch, vendor direction, and facilities restoration.                   |
| IT Duty Manager      | Owns technology diagnosis, technical ticketing, recovery, and system restoration.                    |
| Compliance Duty      | Advises on reporting obligations and manages compliance records.                                     |
| Workstream Owner     | Accepts a defined action, reports constraints, and supplies completion evidence.                     |

## Escalation and Support

Use NSH-OPS-470 for operational severity and acknowledgment timing. Use NSH-OPS-460 to locate primary and backup functions for the current week. A missed acknowledgment is escalated to the backup while the original request and elapsed time remain visible.

Facilities requests continue in the facilities work-order system; technology requests stay in IT service channels. A vendor may provide information to a Northstar owner but does not direct site operations or publish internal status updates.

## Training and Review

New leads review one completed case and observe one active or simulated cycle before leading independently. Quarterly drills include case creation, classification, a mid-event handoff, conflicting reports, restoration verification, and closeout.

The Director of Clinical Operations owns this guide and reviews it annually and after an event that exposes unclear authority, failed handoff, or conflict with another policy. Changes are reviewed with Facilities, IT, and Compliance.

## Related Documents

- NSH-OPS-410, Clinic Operations Coordination Manual 2026
- NSH-OPS-460, Functional On-Call Rota
- NSH-OPS-470, Operational Escalation Matrix
- NSH-COMP-310, Incident Reporting 2026
- NSH-IT-310, Security Incident Response

## Revision History

## Guide Administration

Site Leads keep the current guide accessible from the operations repository and remove printed copies when a revision changes. A locally printed job aid may summarize contact routes, but it may not change case criteria, reporting boundaries, or severity rules. Questions received during an event are recorded with the decision they affected and reviewed after restoration.

An annual review samples events from different sites and disruption types. Reviewers compare discovery, case opening, ownership acceptance, status quality, handoff, restoration evidence, and follow-up. They also confirm that separate compliance and security work remained in the proper systems. Findings that concern another policy are sent to that document owner instead of being resolved through an informal edit to this guide.

When the case platform is unavailable, the lead uses the approved continuity worksheet and maintains the same required fields. After service returns, the worksheet is entered or attached according to repository instructions, and the original is handled under the operations record schedule. The temporary method does not relax the prohibition on patient information.

|   Revision | Effective date   | Summary                                                                                   |
|------------|------------------|-------------------------------------------------------------------------------------------|
|     2026.1 | 2026-01-01       | Established the active cross-team incident guide and clarified separate reporting duties. |