---
document_id: NSH-OPS-410
title: Clinic Operations Coordination Manual 2026
tenant_id: northstar-health
department: clinical-operations
revision: 2026.1
status: active
effective_date: 2026-01-01
knowledge_version: 2026.1
allowed_roles: clinical_ops,compliance
target_pages: 45
---
FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE

# Clinic Operations Coordination Manual 2026

## Chapter 1 — Purpose and Operating Boundaries

This manual defines how Northstar Health site teams coordinate non-clinical operations. It covers opening and closing readiness, rooms and shared work areas, administrative systems, supplies, facilities, vendor access, staffing communications, downtime materials, and cross-functional disruptions. Intended readers are Clinic Operations Coordinators, Site Leads, Facilities and IT duty roles, Compliance staff, and managers supporting site continuity.

Nothing here directs clinical work, sets care priorities, or provides medical advice. Operational records must not contain patient names, record numbers, appointment details, or descriptions of care. When a business process uses controlled patient-related forms, the authorized function manages those forms; the operations coordinator manages only availability, custody, routing, and replenishment.

### Authority and Related Processes

The Site Lead has local authority for site hours, room availability, temporary arrangements, and acceptance of restoration. Facilities controls building systems and vendor work. IT owns technology diagnosis and recovery. Compliance determines reporting obligations. Operations connects those decisions into one timeline but does not assume another function’s authority.

Emergencies follow the posted emergency procedure. Security events follow the IT incident process. Potentially reportable matters follow NSH-COMP-310. One occurrence may require several records, each with its own owner and access controls. Cross-references connect records without copying restricted content into the operations log.

### Manual Use

Each chapter addresses one checkpoint and names the record, communication, or handoff expected from the coordinator. Use the active supporting document when a chapter points to a specialized card, rota, or matrix. If instructions conflict, stop the disputed activity, protect the site from further impact, and ask the document owners to resolve the issue.

The Director of Clinical Operations owns this manual. Interpretation questions go through Clinical Operations Duty. Improvements belong in the monthly readiness review or the closeout log for the event that exposed the issue.
[[PAGE]]
# Chapter 2 — Daily Ownership Handoff

## Beginning-of-Shift Review

The incoming coordinator begins with a structured review rather than relying on chat history. Open the shift log, active `OPS-INC-3` cases, facilities constraints, system notices, vendor schedule, supply exceptions, and room-status board. Compare the next six hours of planned activity with known limitations.

The outgoing coordinator identifies decisions still in effect, including closed rooms, alternate entrances, temporary work areas, manual trackers, or adjusted delivery points. Every open item states the owner, last confirmed status, next action, due time, and escalation point. A task without an accepted owner remains with the outgoing coordinator until settled.

## Acceptance Conversation

Use a direct conversation when an event is `OPS-S1` or `OPS-S2`, an EHR downtime kit is open, a utility interruption is active, or a vendor works in an occupied area. Routine handoffs may use the approved shift record when both coordinators are on site and no urgent dependency exists.

The incoming coordinator reads back the next time-sensitive checkpoint, such as a status update, vendor arrival, duty acknowledgment, supply cutoff, or facilities verification. The incoming role then enters an acceptance time. That entry transfers coordination responsibility; it does not transfer technical or compliance ownership.

## Unplanned Replacement

If the outgoing role becomes unavailable, the Site Lead appoints a replacement. The replacement reviews the last four hours of records, calls each active workstream owner, and publishes a reconstructed summary. Unverified details are labeled pending. The summary includes the time at which replacement coordination began.

When a gap is discovered later, add a correction with its source and discovery time. Do not rewrite the earlier timeline. A material gap affecting a decision is assigned for closeout review.

## Shift Record Minimums

Each shift record contains site, date, coordinator role, start and end time, readiness state, open cases, scheduled vendors, building constraints, system notices, supply risks, and accepted handoff. Use role titles and functional contacts, not personal phone numbers. Close the shift only after the next coordinator or Site Lead accepts responsibility.
[[PAGE]]
# Chapter 3 — Opening Readiness

## Opening Sequence

The opening coordinator completes `OPS-OPEN-7` before the public operating time. Work through the checklist in order so an early finding can change later preparations. Begin with exterior access and facility notices, then check the badge panel, occupied-area readiness, shared workstations, communication channels, supply staging, scheduled vendors, and room-status board.

The badge-panel check confirms the console is online, the expected opening schedule is loaded, and no unresolved overnight access alarm is displayed. The coordinator does not clear an alarm or change a schedule without Facilities authority. Record the panel state and contact the Facilities Duty Lead for exceptions.

## Readiness Decision

A site is ready when required entrances, shared work areas, administrative systems, communications, and core supplies support the planned opening. Cosmetic issues and nonurgent maintenance may remain open when they do not affect access, safe use of space, or the operating plan. The Site Lead decides whether a constraint is acceptable and notes the temporary arrangement.

If readiness cannot be confirmed, protect the area, contact the owning function, and give the Site Lead a statement of the finding, effect, available alternative, and next update. Do not mark an item complete merely because a work order exists.

## Posting the Result

After completing the checklist, post readiness in `OPS-READY`. Include the site, completion time, checklist result, constrained area, responsible workstream, and next review. “Ready with constraints” applies when the Site Lead accepts a limitation; “not ready” requires an explicit opening decision.

Link `OPS-OPEN-7` in the daily operations repository. Exclude technical screenshots, access logs, and personal information. Facilities and IT ticket numbers may be cross-referenced for listed exceptions.

## Late or Partial Opening

When the Site Lead changes opening time or limits access, update the entrance message, room board, duty channel, and vendor instructions. Each communication gives the approved effective time and avoids speculation. Complete remaining checklist items as areas become available, then add a final `OPS-READY` entry.
[[PAGE]]
# Chapter 4 — Badge-Panel Verification

## Routine Panel Check

The badge panel is an operational indicator, not a tool for granting access. At opening, confirm the display is powered, connected, showing the correct site, and free of unresolved priority alerts. Compare its schedule with current site hours. A mismatch is reported to Facilities; Operations may not edit the controller.

Check the primary staff entrance and one designated internal controlled door with the approved test badge. Never use another employee’s credential. Record only pass, fail, door identifier, and time. Do not copy access-history details into the checklist.

## Alarm or Schedule Exception

An overnight alarm remains unresolved until Facilities confirms disposition. Note alert identifier, displayed time, and affected door, then contact the Facilities Duty Lead. If the schedule would prevent opening, ask the Site Lead to establish an attended entrance while Facilities investigates.

Repeated unlock attempts, unknown credential activity, or forced-entry signs are not ordinary readiness issues. Protect the area, follow the building security procedure, and preserve the display for an authorized responder. Avoid broad operational discussion.

## Panel Unavailable

When the console is blank or offline, verify power to the approved workstation without opening equipment or changing connections. Tell Facilities the site, panel location, observed state, last known normal time, and whether doors follow schedule. IT is engaged when Facilities identifies a network or workstation dependency.

The Site Lead determines whether staffed access supports temporary operations. Document the entrance, assigned role, start time, and next review. Temporary access must not block exits or create an unsupervised route into controlled areas.

## End-of-Day Comparison

Before closing, compare the panel schedule with approved close time and after-hours vendor authorization. Record a mismatch for correction. A work order alone does not resolve a discrepancy; obtain an accepted temporary plan.

Badge additions, removals, and permission changes use NSH-FAC-130. The operations checklist points to that request without reproducing credential details.
[[PAGE]]
# Chapter 5 — Shared Workspace Readiness

## Workspace Standard

Shared reception, coordination, meeting, supply, and administrative areas must be usable for their scheduled purpose. Check lighting, unobstructed routes, furniture, shared equipment, visible notices, waste pickup, temperature concerns, and maintenance residue. The review concerns operational availability, not housekeeping preference.

Remove outdated internal signs and confirm temporary notices have an owner and expiration. Do not move regulated postings or building-safety signs. If a notice appears wrong but authority is unclear, cover it only when directed and preserve the original for review.

## Room-Status Board

The room board lists open, reserved, constrained, and unavailable spaces. Entries identify location, state, constraint, owner, next review, and approved alternate. Patient identifiers and appointment details are prohibited. Supervisors manage assignments within the availability shown.

A room stays unavailable until the function controlling closure confirms release and the Site Lead accepts it. Maintenance work may require a Facilities completion and local condition check. Restored equipment does not release the whole room if other constraints remain.

## Shared Equipment

Test only ordinary user functions on printers, label devices, displays, conference equipment, and operations workstations. Do not attempt administrator actions. Report device identity, location, error, and operational effect through the proper route. Label unavailable equipment with ticket and date when that label will not obstruct required information.

Where a second device can absorb demand, record its location and tell affected supervisors. A workaround states its capacity so the Site Lead can reassess if demand changes.

## Midday Reset

Review shared spaces after the morning peak. Update room states, collect expired signs, check vendor barriers, and confirm alternate areas remain adequate. Findings affecting the next shift belong in handoff.

At close, restore coordination materials unless an approved overnight arrangement is active. An exception names approving role, reason, affected area, removal time, and morning recheck owner.
[[PAGE]]
# Chapter 6 — Facilities Walk-Through

## Route and Observations

The opening walk follows the approved route from exterior approach to entrance, common corridors, shared rooms, supply areas, restrooms, staff areas, and designated utility-view points. Operations does not enter mechanical rooms, roofs, construction zones, or vendor-controlled areas.

Look for blocked routes, water, unusual odor, excessive heat or cold, damaged doors, failed lighting, ceiling damage, visible pests, unstable furniture, unsecured contractor materials, or building alerts. Record observable facts and location rather than guessing at cause.

## Immediate Area Control

When a condition could make an area unsuitable, prevent entry with approved barriers or close the room under the site plan. Keep exits and accessible routes clear. Contact Facilities and tell the Site Lead which space is affected, what was seen, when it was found, and what alternate exists.

Do not touch exposed wiring, standing water near power, unknown substances, ceiling debris, or vendor tools. Follow emergency procedure for an immediate threat. Coordination begins after emergency roles take control.

## Work-Order Information

A useful request includes site, area, room or asset label, discovery time, observable condition, effect, photos when permitted, and an access contact role. State whether the area is occupied, closed, or limited. Avoid calling something urgent without explaining the consequence.

Record the accepted work-order number on the checklist. Operations tracks impact and access; Facilities owns diagnosis, priority, dispatch, and completion. Vendor arrival is not restoration unless Facilities says so.

## Verification After Work

After completion, check the occupied area for the original condition, removed barriers, clear routes, and usable lighting or access. Technical verification remains with Facilities. The Site Lead accepts release and updates the room board.

Unresolved items enter daily handoff with work-order reference, limitation, next update, and alternate. Recurrent findings are linked for monthly review.
[[PAGE]]
# Chapter 7 — Supply Staging

## Daily Staging Plan

Compare scheduled activity with approved par levels for operations supplies, controlled blank forms, downtime materials, shipping stock, signage, and vendor consumables. Stage in designated areas so aisles, exits, electrical panels, and access equipment stay clear.

Count sealed packages where possible. Record lot or serial data only when the owning process requires it. Patient-specific items and clinical inventory are outside this manual and remain with their responsible department.

## Shortage Identification

A shortage entry states item, usable quantity, expected need, time window, location, source, and decision point. Avoid treating all low stock as critical. The Site Lead needs to know whether work can continue, an approved substitute exists, another site can transfer stock, or delivery will arrive before the limit.

When a controlled form or downtime item is missing, do not copy an outdated version or download from an informal source. Contact the owner for an approved replacement and mark storage so others do not assume availability.

## Transfers Between Sites

Transfers require sending and receiving acceptance. The record names item, quantity, package condition, departure, delivery method, expected arrival, and receiving function. Do not place patient information or restricted records in a general supply transfer.

The sending site updates its balance before dispatch. The receiving site confirms quantity and condition and reports discrepancy immediately. Transfer completes only after receipt is recorded.

## Delivery Staging

Deliveries use the approved entrance and holding area. Provide vendors with access times, loading instructions, contact role, and unattended-package restrictions. Inspect shipping condition without opening materials needing an authorized custodian.

At shift end, note shortages, transfers in transit, delays, and temporary storage. Supplies outside normal location receive an owner and removal time.
[[PAGE]]
# Chapter 8 — Operational Communication Channels

## Channel Purposes

Use `OPS-READY` for opening state, the duty channel for time-sensitive coordination, the shift log for continuity, and `OPS-INC-3` for cross-team timelines. Facilities work belongs in its system, technology work in IT records, and compliance reports in the approved route. Link records instead of copying contents.

Email suits planned vendor instructions, notices, and final summaries when distribution is approved. It is not the only route for urgent duty acknowledgment. Personal messaging services, private email, and unapproved group chats are not operational records.

## Message Construction

Lead with site and observable effect. State discovery or effective time, present arrangement, owner, next action, and next update. Identify estimates by source. A good message lets the receiver decide what it must do without reading the whole thread.

Use standard identifiers in subject lines: operations case, work order, IT incident, rota code, or `OPS-S` class. Do not invent codes. Spell out unfamiliar abbreviations when distribution extends beyond the owner.

## Corrections and Conflicts

Correct a material error with a new time-stamped message naming the earlier statement and replacement. Do not silently edit a status post after others may have acted. When reports conflict, preserve both, identify the validating role, and set a checkpoint.

The coordination lead chooses what appears in the current summary, but only the responsible owner confirms cause or restoration. “Under review” is more accurate than an unsupported conclusion.

## Distribution Control

Send updates to the smallest group able to act or needing continuity. Leadership receives summaries under NSH-OPS-470, not every workstream exchange. Vendors receive only access and work information needed for engagement.

At closeout, preserve decisions and final status in the designated record. Channel conversation supports but does not replace a complete handoff or summary.
[[PAGE]]
# Chapter 9 — Operational Incident Intake

## When to Open a Coordination Case

Cross-team operational incidents begin with `OPS-INC-3`. Open it when two functions must coordinate, duty acknowledgment or recurring status is required, a temporary arrangement needs approval, or one disruption affects several sites. A routine work order stays in its queue unless its effect needs wider management.

Compliance and security reports remain separate required records. Creating this case does not satisfy the `24 hours` deadline in NSH-COMP-310, and it does not replace an IT security incident. Cross-reference only the identifiers and status needed for operational continuity.

## Intake Questions

Ask for site, reporting function, discovery time, affected service or space, observable constraint, actions already taken, and follow-up role. Determine whether emergency action is active before ordinary coordination. Do not delay an emergency call to complete intake fields.

Check for an existing case covering the same time, location, and cause. Add the new area or report when one exists. Parallel cases are appropriate for different owners or independent restoration paths.

## Initial Record

The first entry contains title, discovery time, opening time, lead role, affected sites, present effect, severity if assigned, and next review. Separate direct observations from other functions’ statements. Attribute estimates to sources and retain “unknown” when none is reliable.

Assign each action to a role and obtain acceptance. Operations may request work but cannot accept a Facilities, IT, or Compliance task for that function. An unaccepted action stays visible as pending.

## Early Review

Within the first cycle, confirm distribution, duty contacts, room or site state, temporary arrangement, related tickets, and next update. If effect expands, reassess under NSH-OPS-470. If it crosses a shift, schedule direct handoff.

Keep patient information and restricted technical evidence out of the operations record. Store such material only in the system controlled by the responsible function.
[[PAGE]]
# Chapter 10 — Severity Classification

## Choosing an OPS Level

Events use `OPS-S1` through `OPS-S4` as defined in NSH-OPS-470. Classify present effect: breadth, available workaround, time sensitivity, functions involved, and likelihood the constraint expands. Cost, visibility, or an executive’s interest does not determine severity.

`OPS-S1` is critical, widespread, or rapidly expanding and needs immediate duty leadership. `OPS-S2` is a major effect temporarily sustained by a coordinated arrangement. `OPS-S3` is contained but needs managed ownership. `OPS-S4` is a routine tracked issue with a due date.

## Classification Entry

Record level, time, observable basis, approving role, primary function contacted, and next reassessment. Use the matching matrix code. If information is incomplete, classify confirmed effect and state what evidence could change it.

Security priorities `SEC-P1` through `SEC-P4` are not operational severities. A security event may have both an IT code and separate `OPS-S` level when site operations are affected. Neither converts into the other.

## Reassessment

Review severity when a workaround fails, a site becomes affected, a dependency changes, duty acknowledgment is missed, or restoration is verified. Preserve the earlier class and add the new level and time. Lowering severity does not erase an update due under the higher level.

Also reassess at shift handoff and before changing leadership-update cadence. When impact is stable but an estimate moves, document that change without automatically changing severity.

## Disagreement

If functions disagree, the Site Lead decides operational level while technical owners retain diagnosis authority. Summarize differing observations and the reason for the decision. Compliance or security classification disputes go to those functions.

After closeout, unusual classifications are reviewed for learning. The review does not rewrite the timeline; it assigns a future practice change.
[[PAGE]]
# Chapter 11 — Duty-Lead Notification

## Preparing the Contact

Gather site, discovery time, operational effect, `OPS-S` level, related case, actions underway, and decision needed. A concise first contact lets the duty role accept or redirect without repeating intake.

Use the primary function for the current week in NSH-OPS-460. Include the rota handoff code. Contact a subject-matter duty role directly when the event plainly needs its authority, such as Facilities for building failure or IT for a shared application outage.

## Acknowledgment

Acknowledgment names the accepting function, time, and intended action. Automatic receipts are not acceptance. If the primary transfers the event, the receiver explicitly accepts before the original interval expires.

For `OPS-S1`, make synchronous contact alongside the recorded message. For other levels, monitor the approved route through the interval in NSH-OPS-470. Record attempted channels without placing personal details in the log.

## Information After Acceptance

Give the lead the latest summary, workstream owners, temporary arrangement, dependencies, decision time, and distribution already notified. Identify unconfirmed reports. Link records but do not forward restricted attachments broadly.

Agree who maintains the timeline, publishes updates, and approves site changes. If the duty lead owns technical recovery, a separate operations coordinator may manage rooms, schedules, vendors, and cross-team messages.

## Unreachable Duty Role

When the primary does not acknowledge, preserve the first contact time and call the backup. Tell backup how much time elapsed and whether a leadership update approaches. The clock does not restart.

If neither function responds, the Site Lead contacts the department manager and Director of Clinical Operations. Interim actions stay within present roles’ authority. Record the ownership gap for closeout review.
[[PAGE]]
# Chapter 12 — Escalation Timing

## Timer Ownership

Operations keeps visible timers even when another role leads recovery. Timers include duty acknowledgment, leadership updates, vendor callbacks, status checkpoints, facilities responses, and reassessments. Each has a start event, due time, owner, and missed-time action.

Use local site time with zone on cross-site events. Avoid relative phrases such as “in half an hour” in case records. Write actual due time so the next shift continues without recalculation.

## Matrix Intervals

NSH-OPS-470 controls acknowledgment and update intervals. Acknowledgment starts when the request reaches the primary route. Executive timing starts when severity is assigned. Reclassification starts requirements of the new level at its effective time.

A forwarded request does not reset elapsed time. When a channel outage forces an alternate route, record the first attempt and the method that reached the duty function.

## Advance Reminders

Set reminders early enough to gather workstream updates. For a 15-minute cadence, begin collecting confirmed changes at minute ten. For longer intervals, agree on a cutoff allowing conflicts to be resolved. Never delay a required message solely to await a preferred estimate.

An update may say no material change, but still identifies impact, dependency, owner, and next time. Missing information is named, not assumed.

## Missed Deadline

Publish overdue items as soon as available and label them late. Preserve original due time and record reason, consequence, and corrective owner. Missed duty acknowledgment triggers backup. A missed executive update goes to the Site Lead while work continues.

Repeated lateness may justify a different lead, shorter collection points, or an added scribe. Closeout separates communication delay from restoration delay and assigns improvements accordingly.
[[PAGE]]
# Chapter 13 — Cross-Team Coordination

## Establishing Workstreams

Divide a complex disruption into workstreams with functional ownership. Common workstreams are site access, facilities repair, technology recovery, room availability, supply movement, vendor logistics, staffing communication, and compliance review. Each has one accepted owner, defined outcome, checkpoint, and dependencies.

Operations maintains the combined view without directing technical methods. Facilities decides how a building component is repaired; Operations records affected space, vendor window, temporary route, and verification time.

## Coordination Call

Use a short call when written exchange cannot settle dependencies. Begin with site state and severity, then ask each owner for completed actions, present constraint, next step, decision needed, and next reliable update. End by reading back owners and due times.

The call is not a forum for extended diagnosis. Move technical discussion to its workstream and return with the operational outcome. A scribe updates `OPS-INC-3` during or just after the call.

## Dependency Management

Make dependencies explicit. A vendor waits for access approval; a room waits for Facilities release; a site message may wait for a Site Lead hours decision. Record the blocked task, needed input, enabling owner, and escalation time.

When functions give incompatible requirements, pause the action and bring conflict to the Site Lead and department owners. Do not choose a technical or compliance interpretation merely to keep schedule.

## Shared Operating Picture

The current summary contains confirmed impact, temporary arrangements, workstream state, decisions, open dependencies, and next update. Keep it brief enough for shift change. Historical detail stays in timeline.

At restoration, each owner confirms outcome and follow-up. The Site Lead accepts combined operational state. Unfinished improvements move to closeout with owner and date.
[[PAGE]]
# Chapter 14 — Supply Exception Routing

## Exception Categories

Classify a supply exception as delayed delivery, short shipment, damaged stock, unavailable controlled form, kit depletion, incorrect item, or storage constraint. The category routes the issue without implying vendor fault. Record package condition and quantity rather than guessing cause.

General operations materials go to supply or procurement. Facilities consumables go through Facilities. IT equipment follows asset process. Controlled forms and downtime items go to their custodian. Clinical inventory remains under its department and is not tracked in the operations case.

## Triage Information

State item identifier, usable quantity, expected consumption, affected activity, approved substitute, delivery reference, and decision deadline. Include storage location and whether the issue is isolated. The Site Lead uses this to consider transfer or operating adjustment.

Do not substitute a look-alike form, unlabeled item, or historical stock. For an approved alternative, document the confirming authority and allowed period.

## Transfer or Expedite

For intersite transfer, confirm sending stock remains adequate, identify delivery method, and obtain receiving acceptance. Track departure, expected arrival, actual receipt, quantity, and condition. A courier receipt alone does not prove correct receipt.

An expedited purchase follows approval limits. Operational urgency does not bypass procurement or vendor review. Operations supplies deadline and impact; the authorized role approves the transaction.

## Closing the Exception

Close when the receiving function verifies quantity and usability, the temporary arrangement is removed, and balances or kit inventories are updated. A partial receipt remains open with remaining quantity and expected date.

Recurring shortages are summarized monthly by item, site, occurrence count, and planning point. Assign one owner to adjust par levels, delivery timing, storage, or vendor coordination.
[[PAGE]]
# Chapter 15 — Vendor Arrival Coordination

## Before Arrival

Every planned visit has a Northstar sponsor, service or purchase reference, site, work area, approved window, scope summary, and contact role. The sponsor confirms contracting and due diligence outside this manual. Operations coordinates arrival only after authorization.

Provide approved entrance, loading instructions, check-in method, prohibited areas, escort expectation, delivery restrictions, and departure process. Do not send floor plans or access details beyond need.

## Check-In

Compare company, work reference, time, and sponsor information with visitor authorization. Follow NSH-FAC-130 for building access. A vendor arriving early, outside scope, or without a reachable sponsor waits in the designated area or reschedules; Operations does not expand authority.

Record arrival time, company, work reference, sponsor role, destination, and visitor credential number when permitted. Do not record identity documents.

## Work-Area Coordination

Confirm barriers, routes, noise or interruptions, equipment staging, and expected completion match the operating plan. Facilities or IT directs the work. Operations manages room availability, messages, deliveries, and transitions affecting other functions.

When additional work is discovered, pause that portion until sponsor and authorized owner approve. An on-site observation does not authorize changed scope, cost, access, or schedule.

## Departure and Handoff

The vendor returns credentials and reports status to the Northstar owner. The owner gives a completion, partial-completion, or follow-up statement. Operations verifies clear routes, removed packaging, restored furniture, and continuing barriers; technical acceptance stays with the owner.

Record departure, area state, pending work, next visit if known, and accepting role. Vendor departure does not release a closed room. The Site Lead updates availability after the responsible owner confirms intended use.
[[PAGE]]
# Chapter 16 — Schedule Disruption Handling

## Confirming the Constraint

Schedule disruptions arise from unavailable rooms, shared-system failures, vendor overruns, delayed deliveries, changed site hours, or missing functional coverage. Operations manages space, timing, and communications; supervisors decide how their teams use revised capacity. Confirm the affected resource, earliest impacted block, expected duration, and next reliable decision time with the owner. Mark an unconfirmed limitation as provisional rather than moving work on an informal estimate.

Freeze new assignments to the affected resource while alternatives are evaluated. List approved alternate rooms, workstations, delivery points, or time windows with their capacity. The Site Lead selects options that change hours or cross functional boundaries. Supervisors receive the operational change and handle detailed work assignments through their controlled channels.

## Change Notice

The notice states what changed, effective time, approved alternative, expected review time, and next update owner. Patient-level schedule information is prohibited in operations channels. If external communication is required, the designated business function uses its approved process. When adjustments accumulate, publish one consolidated resource view and identify the superseded version.

## Returning to Plan

The responsible owner confirms restoration, and the Site Lead accepts the resource for ordinary scheduling. Remove temporary labels, update the room board, and tell supervisors when the original plan resumes. A staggered return may prevent congestion when several functions moved at once.

The handoff records changes still in effect, approval, capacity limit, and reassessment. After closeout, recurring disruptions are reviewed for space planning, vendor timing, preventive maintenance, or supply changes. An event is not considered resolved merely because the original calendar time has passed; temporary arrangements and messages must also be retired.
[[PAGE]]
# Chapter 17 — Power Interruption Coordination

## Initial Response

When normal power is lost or unstable, follow posted facilities emergency instructions and authorized building direction. Operations does not inspect panels, connect equipment to alternate outlets, or reset breakers. Move people away from damaged equipment or wet areas and keep exits clear. Record start time, areas affected, backup-lighting status, building notification, and observed impact on access, elevators, networks, or shared systems.

Contact the Facilities Duty Lead. IT is engaged for technology effects, but Facilities remains the building-power owner. The Site Lead determines usable areas and site hours after Facilities advises on conditions. Maintain a location table showing open, constrained, or closed state, approved route, responsible owner, and next check.

## Estimates and Vendors

Facilities communicates with the property manager, electrician, or utility provider and supplies confirmed estimates. Attribute every estimate. A crew arrival is not a restoration time. Suspend nonessential vendor arrivals when access, lighting, or elevators cannot support work; an on-site vendor follows its Northstar sponsor and Facilities.

## Restoration

Facilities confirms normal power or an accepted stable condition. IT verifies affected shared systems. Operations checks occupied areas for lighting, routes, room availability, removed signs, and restored delivery access. The Site Lead authorizes return to ordinary operations.

After power returns, note any equipment, room, or delivery still constrained and route it separately. Do not close the event until temporary arrangements have owners, time-based notices are withdrawn, and the next shift can locate related records. A recurrence during verification is added to the same timeline and triggers severity reassessment.
[[PAGE]]
# Chapter 18 — Network Interruption Coordination

## Confirmation

A network interruption may appear as loss of several applications, shared printers, conference devices, or administrative workstations. Before declaring a shared outage, confirm the effect on two standard devices or through the IT status channel. A single-device problem remains a service request unless IT identifies broader scope.

Do not reboot network equipment, move cables, or use personal hotspots for Northstar work. Record the observed error, tested locations, first known time, affected functions, and whether power is stable. IT owns diagnosis, incident classification, and technical recovery.

## Operational View

Operations tracks which rooms or functions cannot use administrative services, whether approved offline processes exist, what supplies or alternate areas are needed, and the next update. For several sites sharing one IT incident, use one `OPS-INC-3` case with a site table. A location with a different cause receives a child record.

Publish only IT-confirmed scope and estimates. State “under IT review” when cause is unknown. Supervisors activate approved continuity processes; Operations cannot invent a substitute or authorize consumer services. Equipment relocation records capacity and end time, and devices move to another network port only when IT directs it.

## Recovery

After IT announces restoration, affected functions complete a standard non-patient access test. Record pass or fail by role and location. A successful check at one site does not prove every location is restored. Failed verification returns to IT under the active incident.

Remove offline signs and temporary routes only after Site Lead acceptance. Keep printer, room, or device problems as follow-up items with owners and due times. A failed verification preserves both the restoration notice and recurrence time.
[[PAGE]]
# Chapter 19 — Application Availability Checks

## Standard User Test

Application checks use an ordinary authorized account and a non-patient workflow. Operations may verify that a sign-in page, dashboard, or approved blank workspace loads. Never search for a patient, open a clinical record, change permissions, or perform administrator diagnostics to test service.

Record application, time, location, device class, observed message, and whether another approved application works. This helps IT distinguish local workstation, network, authentication, and shared-service failures. Screenshots use an IT-approved route and must not expose patient information.

## Scope and Dependencies

Ask IT whether the issue is isolated, sitewide, multi-site, or under investigation. Reports from several users are observations, not a technical conclusion. Describe business effect in plain language without copying screen contents. When several tools fail from one dependency, use one case and cross-reference the IT incident.

The EHR has a specialized downtime process. Once IT confirms EHR unavailability, follow Chapters 20 through 25 and NSH-OPS-440. Other applications use their published continuity instructions. A lack of written continuity steps is raised to the application owner; it is not permission to improvise.

## Restoration and Recurrence

After IT reports restoration, repeat the same standard workflow used for confirmation. Record pass or fail, time, site, and reporting function. If service fails again, preserve restoration and recurrence times and notify IT under the active incident.

Continue temporary arrangements until the Site Lead accepts stable operation. Closeout separates application recovery from remaining room, staffing, supply, or vendor limitations so a technical resolution does not hide unfinished site work.
[[PAGE]]
# Chapter 20 — Downtime Confirmation

## Confirmation Standard

EHR downtime timing begins when the IT Duty Manager confirms service unavailability or the official status channel posts a confirmed outage. The first informal report, slow response, or isolated workstation error provides context but does not start the activation timer. Record confirmation time, source, affected sites if known, IT incident reference, and functions reporting an effect.

Use one clock for the confirmed event; additional reports do not restart it. While awaiting confirmation, test only the approved standard path from a normal workstation. Verify local power and network without changing equipment. Ask one other area whether it sees the same condition, then send observations to IT.

## Preparing Without Activating

Locate the downtime kit, confirm its seal, prepare the blank operations log, and identify the Site Lead. Preparation does not mean activation. Supervisors may be told that confirmation is pending so they can prepare to follow approved procedures.

If IT says service is available but several areas cannot connect, provide locations, device types, messages, and network state. Continue service escalation until IT confirms common EHR unavailability. If official status follows an earlier confirmation by an authorized IT role, retain the earliest confirmation and record both sources.

## Short Interruption

When IT confirms restoration before the activation threshold, document confirmation and restoration in the shift log. Ask affected functions to verify ordinary access. Do not open the kit solely to record a brief event.

Recurring short failures may justify a coordination case even when each episode stays below the kit threshold. The case tracks combined operational effect and IT references but does not change the rule for one continuous confirmed outage.
[[PAGE]]
# Chapter 21 — Downtime Kit Custody

## Assigned Kit

Each site stores its EHR downtime kit in a secured, accessible location shown on the current contact card. The designated kit is `DT-12`. Its custodian maintains inventory, controlled contents, contact card, seals, replenishment stock, and inspection schedule. Operations confirms availability but does not alter controlled forms.

At opening, verify label, location, seal integrity, and visible review indicator. Record the check on `OPS-OPEN-7`. A missing, damaged, expired, or unsealed kit is reported before opening, with the backup plan identified.

## Opening and Active Custody

Authorized roles open the kit under the activation rule or documented early Site Lead direction. Record opening time, trigger, seal number, and coordinator in `OPS-DT-LOG`. Two roles compare available contents with inventory as conditions permit. Do not delay distribution of available approved materials solely to complete a perfect count.

Track where administrative signs, routing cards, clipboards, and reusable items are deployed. Functional supervisors control forms used inside their processes. Operations does not collect completed patient-related documents into the kit or event case.

At shift change, compare open inventory, deployed locations, depleted items, replenishment requests, and seal state. Both coordinators initial the custody handoff.

## Recovery

After restoration, retrieve reusable materials, remove temporary signs, and compare returns with the deployment list. The custodian replaces depleted stock, updates contact information, and issues a new seal. Mark the kit unavailable until the custodian confirms readiness.

The closeout records kit state and the owner and due time for replenishment. A supply action does not close merely because the technical outage ended.
[[PAGE]]
# Chapter 22 — EHR Downtime Activation

## Activation Trigger

After `8 minutes` of confirmed EHR unavailability, open downtime kit `DT-12`, start `OPS-DT-LOG`, and post status every `15 minutes`. Measure from the confirmation in Chapter 20, not the first user report. The Site Lead may direct earlier preparation, but early kit opening is time-stamped with the authorizing role.

## Activation Procedure

1. Announce activation through the duty channel with site, confirmed start, IT reference, and next update.
2. Open the kit and record its seal. Compare contents and identify shortages without delaying available materials.
3. Create the first log entry using site time and zone. Keep patient details out.
4. Distribute approved routing aids, signs, and administrative supplies to listed areas.
5. Ask supervisors to acknowledge receipt and report staffing, room, or supply constraints.
6. Confirm the Site Lead and IT Duty Manager know who maintains the operations timeline.

## Initial Operating State

The first summary names affected locations, site-hours decision, room or workspace limitations, open supply needs, related power or network issues, and next IT checkpoint. Supervisors follow their controlled downtime processes; Operations does not prescribe clinical steps or reproduce their records.

If one location remains available, do not assume it can absorb another site’s work. The Site Lead evaluates space, staffing, access, and system capacity before relocation.

## Verification

Before the second status post, verify inventory was noted, every function has a contact, the log contains IT reference and activation time, signs match approved materials, and the next update is scheduled. An unresponsive area is called and listed as unconfirmed.

For a broader utility or network event, cross-reference its records and keep one operational picture. Technical detail remains in the owner’s system. The downtime log focuses on time, site state, decisions, handoffs, supplies, and recovery checks.
[[PAGE]]
# Chapter 23 — Fifteen-Minute Status Log

## Cadence and Content

Once activated, enter a status at each 15-minute checkpoint. The schedule continues from planned times even when an important change creates an extra entry. A late post retains the original due time, is labeled late, and explains the operational reason. Shift handoff never resets the clock.

Each `OPS-DT-LOG` update includes timestamp and zone, authoring role, IT reference, sites affected, operating state, completed actions, pending dependencies, supply or room constraints, IT estimate if supplied, and next status time. Use “no estimate provided” rather than creating a forecast.

Add an immediate entry for a new site, failed workaround, changed hours, severity increase, restoration notice, custody transfer, or failed verification. Event entries do not replace the next scheduled checkpoint. The sequence should reconstruct decisions without searching multiple threads.

## Information Boundaries

Avoid patient information, copied clinical forms, screenshots, and restricted diagnostics. Aggregate operational counts appear only when an approved report supplies them for staffing or supplies. The duty-channel status summarizes the log rather than exporting it.

The Site Lead approves site-hours and access language. IT owns statements about cause and recovery. Leadership messages follow the assigned `OPS-S` cadence, which may differ from the downtime interval.

## Continuity

The outgoing coordinator shows the incoming role the last entry, next due time, current IT statement, open kit inventory, unconfirmed functions, and temporary arrangements. Incoming acceptance appears before responsibility transfers.

At restoration, preserve all scheduled and event entries. Do not collapse the timeline into one note. The intact sequence supports evidence packaging and the two-business-day closeout.
[[PAGE]]
# Chapter 24 — Recovery Checkpoint

## Restoration Source

The IT Duty Manager or incident owner supplies the technical restoration notice. One successful sign-in does not end sitewide downtime. Record notice time, stated scope, monitoring period, and locations approved for verification. Keep materials deployed until the Site Lead accepts the operational state.

## Functional Verification

Each affected function performs its approved non-patient recovery check. Operations records only function, site, pass or fail, time, and reporting role. The coordinator does not open patient records or ask for patient-level proof.

Verify shared workstations, network access, room readiness, printing, and administrative dependencies only as needed for ordinary operations. A failed check returns to IT under the existing incident unless it requests a separate ticket.

If EHR service fails during verification, add recurrence time to `OPS-DT-LOG`, notify the Site Lead and IT, retain all materials, and resume cadence. The brief availability stays in the timeline but is not completed restoration. Reassess severity if recurrence expands scope, exhausts a workaround, or changes hours.

## Acceptance Decision

The Site Lead accepts recovery after IT notice and required checks, or with an explicitly approved remaining constraint. Record decision time, approving role, exceptions, and material-removal plan. Where sites recover separately, update each location; a restored site may reconcile while another remains active.

## Transition

Announce the end of active coordination with accepted restoration time and remaining limitations. Supervisors begin their controlled reconciliation. Operations starts kit recovery, sign removal, supply inventory, status-message withdrawal, and administrative record review. Any failed or incomplete item receives an owner and due time rather than disappearing from the closing summary.
[[PAGE]]
# Chapter 25 — Post-Downtime Reconciliation

## Scope

Reconciliation returns operational materials, rooms, schedules, and communications to controlled state. Supervisors reconcile records created within their processes. Operations handles `OPS-DT-LOG`, kit inventory, administrative signs, room and site status, related tickets, vendor actions, and supply requests. Patient-related downtime documents never enter the operations case or general kit return.

Confirm accepted restoration time, final severity, affected locations, verification results, and any continuing constraint. Retrieve reusable materials and compare with deployment. Mark depleted stock for the custodian and record whether `DT-12` is sealed, awaiting replenishment, or unavailable.

## Messages and Records

Remove temporary messages only after ordinary routes are active. Update room boards, vendor instructions, work-area labels, and shift notes. A notice that remains gets an owner and expiration.

Check the IT incident, facilities work order, `OPS-INC-3`, supply exception, and vendor reference for consistent times and owners. Correct differences in the proper system rather than overwriting Operations. Restricted evidence stays with its controlling function.

List unresolved items with owner, due date, and decision: kit replenishment, failed printer, vendor return, room repair, or checklist correction. If reconciliation crosses a shift, review deployment, returned materials, remaining signs, actions, and deadlines with the incoming role.

## Closure Readiness

The Site Lead reviews the reconciliation summary before final closeout. Significant gaps, late posts, failed handoffs, or repeated shortages become improvement candidates. Closure occurs under Chapter 45 after the two-business-day review and assignment of one improvement owner.

Technical restoration and operational closeout are different milestones. Recording both prevents a solved system incident from obscuring unfinished site work.
[[PAGE]]
# Chapter 26 — Facilities Request Intake

## Request Information

A complete request identifies site, area, room or asset label, discovery time, observable condition, effect, occupancy, access restrictions, and contact role. Photos are included only when permitted and useful; they must not show people, patient information, screens, or credentials.

Describe symptoms rather than diagnosing. “Water visible below the east sink” is better than “pipe failure.” Explain consequence: room closed, route narrowed, temperature outside site range, door not latching, or vendor work delayed.

## Priority and Access

Facilities assigns work-order priority. Operations supplies impact and any `OPS-S` level but does not convert it into maintenance priority. Emergency conditions follow the emergency process first.

Send building controls, access hardware, elevators, utilities, lighting, plumbing, and physical-space issues to Facilities. IT receives a linked request only when a technology dependency appears. State area availability, escort need, and approved vendor entrance. The Site Lead approves changes affecting occupied rooms or hours.

If a vendor arrives early or beyond scope, keep it in the approved check-in area and contact the sponsor. Never broaden access merely to accelerate service.

## Tracking and Verification

Record the accepted work-order number and next update on the readiness, incident, or shift record. Dispatch is not completion. At every checkpoint, track current area status, temporary arrangement, owner, and expected decision.

After Facilities reports completion, verify the original observable condition from the occupied area and confirm barriers or materials were removed. Facilities supplies technical acceptance; the Site Lead releases the space. Unresolved effects remain in handoff even if the work order is administratively closed.
[[PAGE]]
# Chapter 27 — Environmental Alarm Routing

## Alarm Sources

Environmental alarms may appear on a building display, approved local sensor, property-manager notice, or Facilities message. Examples include temperature, humidity, leak detection, air-handling status, or equipment-room conditions. Operations observes and routes alarms but does not silence, reset, or interpret building controls.

Record displayed code, location, time, visible condition, occupied-area effect, and whether Facilities acknowledged. Never enter a mechanical room or restricted utility area to verify an alarm.

## Immediate Routing

Contact the Facilities Duty Lead. For smoke, fire, unknown odor, visible water near electrical equipment, or immediate threat, follow emergency procedure instead of waiting for ordinary acknowledgment.

Tell the Site Lead which rooms or routes may be affected. If an area closes, place approved barriers and update the room board. Keep accessible paths and exits open. An alert without visible impact is still routed, but the message distinguishes sensor state from confirmed effect.

## Escalation and Resolution

Facilities confirms receipt and gives the next check time. Operations maintains the timer and records attempted channels. Missed acknowledgments follow Chapters 33 and 34. Do not clear an alert because the building appears normal.

Facilities supplies a disposition: false indication, monitored condition, repair underway, or restored. Verify occupied-area readiness, remove barriers after release, and record Site Lead acceptance. If monitoring continues, handoff includes display code, next Facilities check, affected area, and action if conditions change.

Repeated alerts from one source are linked for monthly review. Consider response time, routing, sensor maintenance, work-area effects, and whether the contact card needs revision.
[[PAGE]]
# Chapter 28 — Badge-Access Disruption

## Scope Test

A badge disruption may affect one credential, one reader, several doors, the controller, or schedule. Determine observable scope without testing unauthorized credentials. Use the approved test badge at designated doors and note pass, fail, reader indication, time, and normal manual hardware state.

A single employee credential issue follows NSH-FAC-130. Reader, schedule, or multi-door failure goes to Facilities. Suspicious activity, forced entry, or unknown credentials follow building security procedure.

## Temporary Entrance

The Site Lead may establish an attended entrance during investigation. The plan names door, hours, assigned function, visitor check-in, alternate accessible route, and next review. Never prop a controlled door or create an unsupervised bypass.

Update internal arrival instructions and vendor notices with the approved entrance. Avoid broad messages revealing detailed access limitations. Facilities decides what may be shared with the property manager or service vendor.

## Request and Recovery

Provide site, door label, first known time, reader state, scope tests, effect, and panel alert state. Record work-order reference and acknowledgment due time. IT joins only when Facilities identifies a network or workstation component.

Facilities confirms repair or schedule correction. Operations repeats the approved test, withdraws temporary instructions, and tells supervisors when normal access resumes. The Site Lead accepts the state.

Credential changes arising during disruption stay in their form workflow. Closeout lists after-hours coverage, vendor access, delayed deliveries, or staffing coordination affected, with owners for incomplete follow-up.
[[PAGE]]
# Chapter 29 — Elevator and Accessible-Route Coordination

## Initial Assessment

When an elevator is unavailable, do not reset it, hold doors, or enter restricted equipment areas. Note unit label, floor, displayed message, time, and posted property or Facilities notice. Follow emergency instructions if anyone may be trapped.

The Site Lead and Facilities determine effects on accessible routes, deliveries, vendor work, and room availability. Operations identifies an approved alternate route; stairs are not assumed adequate for every user. The plan lists open entrances, alternate elevators or routes, operating hours, wayfinding, delivery restrictions, escort needs, and contact role.

If no approved accessible route serves part of the site, the Site Lead decides which areas cannot operate and what schedule changes are necessary. Supervisors handle individual arrangements through established channels without placing personal mobility information in operations records.

## Vendor and Delivery Effects

Notify scheduled vendors of loading or floor-access changes without sharing unnecessary building details. Large deliveries may need rescheduling if the alternate cannot support the load. The sponsor and Facilities approve any revised movement plan.

Record delayed deliveries, relocated work, and affected rooms. A repair crew arrival is not return to service unless Facilities confirms it.

## Release

Facilities or the property manager supplies the service disposition. Operations verifies ordinary public-area access, removes temporary wayfinding after release, and restores delivery instructions. The Site Lead accepts the route.

For an outage crossing shifts, handoff includes unit, work order, alternate route, signs, deliveries, next update, and conditions requiring an hours decision. Recurring failures enter vendor-performance and preventive-maintenance review.
[[PAGE]]
# Chapter 30 — Water and Utility Events

## Water Interruption or Leak

For loss of water, visible leaks, or plumbing backup, contact Facilities and follow building instructions. Keep people away from wet areas, especially near power. Do not close valves, move ceiling tiles, or attempt cleanup beyond authorized ordinary spill response.

Record location, discovery time, observable condition, affected rooms or routes, and whether the source appears active. The Site Lead determines usable spaces after Facilities advice.

## Other Utilities

Gas odor, smoke, fire indicators, or an unknown strong odor requires the emergency procedure; operations escalation is secondary. For planned utility work, Facilities supplies affected areas, window, vendor access, and closures. Operations coordinates messages and alternatives.

For heating or cooling loss, document occupied-area concerns and location without adjusting controls. Facilities evaluates the system and advises on usable areas. Operations tracks room moves, staffing messages, and reassessment.

## Site Coordination and Recovery

Maintain a table showing open, constrained, or closed state, approved routes, temporary signs, work order, and next update. If the event affects network, access, elevators, or supplies, create linked workstreams under one case.

Attribute vendor dispatch, property-manager arrival, and utility estimates. Do not announce restoration until Facilities confirms service and the Site Lead accepts operations.

Facilities directs drying, inspection, or restricted-area periods. An area may remain closed after utility return because repair continues. Closeout identifies damaged supplies, relocated equipment, canceled vendor work, access changes, and incomplete room repairs. Each gets an owner and date before removal from handoff.
[[PAGE]]
# Chapter 31 — Building-Management Alerts

## Reading the Display

Building-management system alerts are recorded exactly as displayed, including code, asset or zone, time, current state, and acknowledgment indicator. Operations does not clear, suppress, or translate the alert. A photo is used only when Facilities permits and the image contains no access information unrelated to the event.

Compare the display with occupied-area observations without entering restricted spaces. Note temperature concern, odor, noise, visible water, failed lighting, or no observable effect. Absence of a visible problem does not cancel the alert.

## BMS-E17 Handling

Route `BMS-E17` to the Facilities duty channel with site, zone, display time, work-order reference if assigned, and operational effect. Start the Facilities acknowledgment timer when the approved message is sent. Record each attempt and do not reset the timer when using a secondary route.

The Site Lead decides whether an affected room or area needs restriction while Facilities assesses. Approved barriers, alternate routes, and room-board entries remain until release. Operations does not direct the building vendor or change controller settings.

## Linked Effects

If the alert coincides with power, network, access, water, elevator, or temperature problems, connect those workstreams in one case. Facilities determines whether the conditions share a cause. Operations describes only confirmed site effects and dependencies.

## Disposition

Facilities classifies the alert as acknowledged for monitoring, assigned for repair, false indication, or restored. Record the next check and responsible role. A cleared display is not sufficient when an occupied-area condition remains.

At resolution, verify barriers, room state, vendor departure, and local readiness. Recurring `BMS-E17` events are grouped in monthly review with response times, affected zones, work orders, and corrective owner.
[[PAGE]]
# Chapter 32 — Maintenance SLA Monitoring

## Operational Role

Facilities service levels are governed by NSH-FAC-210. Operations does not assign maintenance priority or promise repair time. It tracks whether acknowledgment and update commitments affecting the site operating plan are met, and makes missed dependencies visible to the Site Lead.

For each significant request, record work-order number, Facilities priority if supplied, send time, acceptance time, vendor dispatch if applicable, next update, affected area, and temporary arrangement. Distinguish acknowledgment, assessment, dispatch, repair start, and completion; these are different milestones.

## Monitoring

Set reminders before the Facilities commitment so the current area state can be checked. When Facilities updates its estimate, preserve the prior estimate in the event timeline and publish the new source and time. Operations does not interpret a vendor arrival as guaranteed completion.

If a service-level point is missed, contact the Facilities Duty Lead with the original reference, elapsed time, current effect, and decision approaching. Do not create duplicate work orders solely to obtain a faster response. Escalate the existing record under Chapters 33 and 34.

## Temporary Measures

A temporary measure states its approving role, capacity, inspection or review interval, and stop condition. Examples include a closed room, alternate entrance, relocated delivery point, or monitored temperature area. It must not bypass building, access, or procurement controls.

## Completion

Facilities supplies technical completion. Operations verifies the occupied-area effect and asks the Site Lead to accept release. If the original limitation persists, return the finding under the same work order or as Facilities directs.

Monthly review compares missed acknowledgments, estimate changes, recurring assets, vendor dependencies, and length of temporary measures. The goal is reliable planning rather than retroactively changing service records.
[[PAGE]]
# Chapter 33 — Missed Acknowledgment

## Detecting a Miss

An acknowledgment is a time-stamped acceptance by the responsible duty function. Automated receipts, message delivery marks, and unaccepted forwards do not qualify. The coordinator records original send time, required interval, approved route, reminder attempts, present operational effect, and next decision deadline.

Do not restart the clock when a message is resent, forwarded, or moved to an alternate channel. If the primary route fails, preserve the first attempt and state when the alternate reached the duty role.

## Escalation Sequence

Contact the backup function in NSH-OPS-460 and provide the original elapsed time, site, severity, operational effect, and actions already taken. Inform the Site Lead that ownership is pending. For `OPS-S1` or `OPS-S2`, required executive updates continue even when the subject-matter lead has not responded.

The backup may establish interim coordination within its authority and continue attempts to reach the owning department. It cannot approve technical work or compliance decisions for a function it does not represent.

## Record and Recovery

When acknowledgment arrives, record accepting role, time, planned action, and any reason supplied for delay. Reassess severity based on the resulting effect rather than lateness alone. If the missed response caused a failed workaround, room closure, vendor delay, or hours change, capture that consequence in closeout.

If both primary and backup are unavailable, the Site Lead contacts the department manager and Director of Clinical Operations. An interim Site Lead decision remains within local authority and does not substitute for required technical acceptance.

After the event, review contact-card accuracy, rota handoff, channel monitoring, and reminder timing. Assign corrective work to a role rather than naming an individual in the broadly available case.
[[PAGE]]
# Chapter 34 — Facilities Escalation

## BMS Alert Threshold

A `BMS-E17` facilities alert that misses `two 30-minute acknowledgments` escalates to the `Facilities Duty Lead` under `OPS-S2`. The first 30-minute window begins when the alert reaches the approved Facilities route. The second attempt uses the backup route while preserving the original time; it does not create a new incident clock.

## Escalation Actions

Open or update `OPS-INC-3` with the display code, zone, first send time, both missed checkpoints, attempted channels, current occupied-area effect, and any Facilities work-order number. Contact the Facilities Duty Lead synchronously and the current rota backup. Tell the Site Lead which spaces, entrances, utilities, or vendor activities may be affected.

Apply the `OPS-S2` timing in NSH-OPS-470. The escalation requires duty acknowledgment within 30 minutes and the first executive update within 60 minutes from classification. Operations maintains those timers while Facilities investigates.

## Area Controls

The Site Lead may restrict a room, route, or activity based on observed conditions and Facilities advice. Use approved barriers and alternate routes. Never enter mechanical spaces, silence the controller, reset equipment, or direct a building vendor without Facilities authority.

If the observed condition becomes an emergency, follow the emergency procedure immediately; do not wait for the facilities escalation interval. Record only the transition to emergency response in the operations case.

## Acceptance and Closeout

When the Facilities Duty Lead accepts, record the time, workstream owner, next checkpoint, and operating instruction. Acknowledgment ends the response timer but not the alert. Facilities supplies disposition and technical completion; Operations verifies the site effect and Site Lead acceptance.

Closeout reviews both missed attempts, channel status, rota accuracy, alert history, and any operational delay. Repeated failures become a readiness corrective action with one accountable role.
[[PAGE]]
# Chapter 35 — OPS Severity Matrix Use

## Matrix Reference

NSH-OPS-470 is the controlling source for `OPS-S1` through `OPS-S4` acknowledgment, leadership-update timing, and coordination codes. This chapter explains use inside the manual but does not replace the matrix table. Check its revision whenever a timer or code is entered.

Classify the current operational effect. Consider breadth, viable workaround, time sensitivity, functions involved, and likelihood of expansion. Use S1 for critical widespread disruption, S2 for major coordinated disruption, S3 for a managed constraint, and S4 for routine tracked work.

## Applying the Level

Record classification time, rationale, approving role, primary function, acknowledgment deadline, executive-update deadline, coordination code, and reassessment point. A higher level begins its shorter requirements at once. A lower level takes effect after rationale and distribution are recorded.

An event can carry another function’s separate code. Security `SEC-P` priority, Facilities work-order priority, and IT incident class remain in their own records. Never convert them by number into `OPS-S` severity.

## Evidence and Review

The rationale should cite facts: number of affected sites, closed areas, unavailable shared services, exhausted workaround, or approaching site-hours decision. Avoid labels based solely on cost, executive visibility, or a vendor’s tone.

At shift handoff, the incoming coordinator confirms the current level and next timer. At restoration, the Site Lead decides whether to lower severity during reconciliation or end the classified event.

After closeout, review unusual classification changes and missed requirements. A learning review may recommend future practice but does not rewrite the original timeline or erase due items.
[[PAGE]]
# Chapter 36 — Executive Update Cadence

## Audience and Ownership

The coordination lead prepares executive updates; the Site Lead approves site-hours, access, and operating-position language. Technical cause and restoration statements are attributed to IT, Facilities, or the service owner. Distribution follows the current leadership list rather than names copied from prior events.

The update begins with site, severity, event start, and current operating state. It then gives affected functions, temporary arrangements, completed actions, limiting dependency, owner, next decision, and next update. Keep the message concise enough for rapid reading while preserving uncertainty that affects decisions.

## Timing

Use NSH-OPS-470 for cadence. Start the clock at classification and maintain it until reclassification, restoration acceptance, or an approved cadence change. Begin collecting workstream facts before the due time. Missing information does not justify silence; state what is pending and who owns confirmation.

An event entry between scheduled updates does not reset the next due time unless the Site Lead explicitly changes cadence. Late messages retain the original deadline and are labeled late.

## Content Boundaries

Exclude patient information, individual staffing details, restricted technical evidence, access-control specifics, and unverified blame. Aggregate operational counts may appear when they come from an approved report and help a resource decision.

Correct a material mistake through a new message identifying the earlier statement. Changed vendor or recovery estimates are attributed and time-stamped. Do not delete an update after it has informed a decision.

## Final Update

The final executive message states accepted restoration, remaining constraints, next closeout owner, and when the improvement review will occur. It does not imply that separate compliance, security, vendor, or maintenance records are closed. Preserve the message with the case evidence package.
[[PAGE]]
# Chapter 37 — Shift-Change Continuity

## Required Handoff

A direct handoff is required for an active S1 or S2 event, open downtime kit, utility disruption, occupied-area Facilities work, or unresolved ownership gap. The outgoing lead remains responsible until the incoming role records acceptance.

Review the event start, current severity, affected sites, approved operating arrangements, open workstreams, owners, latest confirmed statements, next timers, vendor access, and pending decisions. Read back the earliest due item. The handoff should be possible from the case without reconstructing private chats.

## Downtime Continuity

For an EHR outage, review `OPS-DT-LOG`, the next 15-minute checkpoint, `DT-12` inventory, deployed materials, unconfirmed functions, latest IT notice, verification state, and related `OPS-INC-3` case. Both coordinators initial custody. The scheduled cadence continues unchanged.

If the incoming role finds a gap, label it and contact the relevant workstream owner. Do not invent history. Publish a corrected operating summary when missing information changes a decision.

## Unplanned Handoff

When the lead becomes unavailable, the Site Lead names a replacement. The replacement reads the recent timeline, calls owners, confirms site state, and records assumption time. An urgent timer is met using the best confirmed information rather than delayed for a perfect reconstruction.

## Evidence

The acceptance entry identifies outgoing and incoming roles, time, unresolved items, and next due checkpoint. A later closeout can therefore trace continuous custody from activation through shift change and restoration. Missing acceptance is a process finding with a corrective owner.
[[PAGE]]
# Chapter 38 — Evidence Package Assembly

## Package Purpose

The evidence package supports internal operational review without combining restricted records from other functions. It shows what happened, who held operational roles, which decisions were made, how continuity was maintained, and what remained open after restoration.

Include the `OPS-INC-3` timeline, `OPS-DT-LOG` when applicable, opening or readiness checklist, severity decisions, shift acceptances, duty acknowledgments, executive updates, room-status changes, vendor references, Facilities and IT identifiers, kit inventory, and final restoration acceptance. Use links to controlled records rather than copied restricted attachments.

## Assembly Method

Arrange materials chronologically and create an index showing artifact, owner, time range, and source system. Confirm all timestamps include the applicable zone. Keep original late entries and corrections; do not revise them for appearance. Remove duplicate convenience copies after verifying the authoritative item is linked.

Patient information, completed clinical forms, access histories, security diagnostics, employee medical information, and privileged compliance evidence are excluded. The package may state that a separate record exists and name its controlled identifier if access permits.

## Quality Check

Confirm activation and restoration times, severity history, every required handoff, timer results, owners for outstanding work, and Site Lead acceptance. Reconcile differing timestamps with explanatory notes rather than choosing one silently.

The coordination lead assembles the package, and the Site Lead reviews operational completeness. Compliance may review the package within its authorized role, but a compliance review does not transfer ownership of operational corrections.

Store the final index in the approved operations repository. Link the package from the closeout entry so the final improvement owner can trace supporting decisions.
[[PAGE]]
# Chapter 39 — Monthly Readiness Review

## Review Inputs

The Site Lead conducts a monthly review of opening checklists, room constraints, duty-channel tests, kit seals, supply exceptions, recurring facilities issues, vendor access problems, missed acknowledgments, and open improvement actions. Use trends from completed records rather than anecdotal impressions.

Each site reports checklist completion rate, unresolved readiness findings, repeat work-order locations, kit availability, contact-card test result, supply shortages, and actions past due. Counts describe operations and contain no patient or individual performance information.

## Review Meeting

Clinical Operations, Facilities, IT, Compliance, and site representatives attend when their work is relevant. The meeting begins with overdue corrections, then reviews recurrence and readiness for upcoming planned work. Technical owners explain dependencies within their authority; the Site Lead confirms site planning effects.

For every accepted improvement, record the problem statement, evidence source, accountable role, due date, success measure, and next review. Avoid broad actions such as “monitor” without a defined observation and endpoint.

## Training Link

Use repeated handoff, timer, kit, or escalation findings to shape the next quarterly drill. The exercise scenario should test the failed coordination behavior without recreating a real emergency or using live patient information.

## Follow-Through

The coordinator updates prior actions as complete, continuing, blocked, or replaced. A blocked action names the needed decision and escalation owner. Completion includes evidence that the new procedure, contact route, stock level, or training result works.

The review summary is retained in the operations repository and referenced by the next month’s agenda. It does not replace event-specific closeout records.
[[PAGE]]
# Chapter 40 — New-Coordinator Onboarding

## Required Learning

Before independent duty, a new coordinator reads this manual and active supporting documents NSH-OPS-430, NSH-OPS-440, NSH-OPS-460, and NSH-OPS-470. The learner must locate the current site contact card, `OPS-OPEN-7`, `OPS-READY`, `OPS-INC-3`, `OPS-DT-LOG`, and `DT-12` without using historical copies.

The assigned trainer demonstrates the room-status board, facilities request route, IT service path, duty channel, vendor check-in point, kit storage, and operations repository. Demonstration does not grant access beyond the learner’s role.

## Observed Practice

The learner shadows one opening and one shift handoff, reviews a completed incident case, and observes a simulated cross-team status cycle. Practice includes writing a factual condition report, assigning a role owner, calculating a matrix deadline, correcting an erroneous message, and separating operational records from restricted evidence.

Next, the learner leads a supervised opening and a tabletop disruption. The trainer records whether the learner recognized authority boundaries, used current codes, preserved timers, kept patient information out, and obtained acceptance for handoff.

## Qualification

The Clinical Operations Manager or qualified delegate reviews the training record and any corrective practice. Independent duty is approved only after required observations and exercises are complete. If a skill needs improvement, assign a specific repeat activity and review date rather than a general reading task.

## Continuing Support

For the first two independent shifts, a qualified coordinator is available through the duty channel for questions. The new coordinator remains responsible for normal escalation and may not wait for a preferred mentor when a timer is active.

Training completion enters the evidence-retention process in Chapter 42. The employee’s broadly available operations profile shows qualification state, not test detail or personal notes.
[[PAGE]]
# Chapter 41 — Quarterly Operations Drill

## Drill Requirement

Every coordinator completes quarterly drill `TRN-OPS-9` and attaches the evidence export to the monthly readiness review. The drill tests operational coordination only. It uses fictional sites or clearly marked exercise data and never includes patient information, real emergency messages, or unapproved live service tickets.

## Scenario Elements

Each quarter includes at least three linked conditions: a readiness finding, a cross-team disruption, and a shift or ownership transfer. Across the annual cycle, scenarios cover downtime activation, `OPS-S` classification, missed duty acknowledgment, Facilities escalation, vendor access, supply shortage, failed restoration check, and closeout.

The facilitator states the simulation boundaries, contact routes that may be used, start time, and stop word. Participants use exercise versions of `OPS-INC-3` and `OPS-DT-LOG`. Every message is labeled as a drill.

## Performance Evidence

Capture classification rationale, calculated timers, duty contacts, workstream assignments, status messages, handoff acceptance, kit-custody entry, restoration verification, and improvement selection. The facilitator rates observable actions against the exercise checklist rather than judging writing style.

When a participant misses a required step, the facilitator allows the scenario to show the operational consequence, then pauses if needed to prevent confusion with live work. Corrective coaching names the behavior to repeat and its due date.

## Completion and Review

Completion requires participation through closeout and submission of the evidence export. The Clinical Operations Manager reviews exceptions and assigns remedial practice when necessary. The monthly readiness review receives aggregate completion, common findings, and corrective owners; personal coaching detail remains in the training system.

Lessons that reveal a document defect are proposed through revision control. A drill result does not itself change a policy, matrix value, or operating code.
[[PAGE]]
# Chapter 42 — Training Evidence Retention

## Required Records

Training evidence includes the onboarding checklist, observed opening, handoff exercise, case review, supervised tabletop, manager approval, quarterly `TRN-OPS-9` completion, facilitator checklist, and corrective practice where assigned. Each artifact identifies course or activity, revision, completion date, learner role, reviewer role, and result.

The training system is the authoritative location for individual completion. The operations repository holds the drill evidence export used for readiness review, with personal coaching notes removed. Monthly summaries show completion by role or site and do not expose individual scores broadly.

## Filing Procedure

The trainer uploads evidence within five business days of the activity and confirms that the current course identifier and revision are selected. Duplicate drafts are removed after authoritative filing. If an upload fails, retain the original in the approved temporary location and open a training-support request.

Corrections are added as new entries identifying the inaccurate field and approved replacement. Do not alter a completed checklist to hide a missed item. Remedial activity links to the original finding and states when qualification is restored.

## Access and Review

The Clinical Operations Manager reviews completion before assigning independent duty and quarterly during readiness review. Compliance may access evidence within its authorized role. Facilitators see only records needed to deliver and evaluate the activity.

When evidence is missing, the manager verifies whether the activity occurred. A verbal statement alone does not establish completion; repeat the exercise or reconstruct acceptable evidence under training-owner direction.

## Document Changes

When this manual or a supporting runbook changes materially, the owner decides whether acknowledgment, targeted learning, or requalification is required. The training record names the document revision so older completion can be distinguished from current readiness.
[[PAGE]]
# Chapter 43 — Exception Review

## What Counts as an Exception

An exception is a documented departure from a normal operational step because the step could not be completed as written or an authorized role selected an alternative within its authority. Delays, missing materials, unavailable channels, temporary access routes, early kit opening, and altered update cadence may qualify. A policy violation is not retroactively converted into an exception.

## Required Entry

Record the expected step, actual action, reason, approving role, start and end time, affected sites or functions, controls used, and condition for returning to normal. Link the event, work order, or duty message that supports the decision. Never infer approval from silence.

An exception cannot waive emergency requirements, patient-data protections, security controls, compliance reporting, or another department’s authority. If the requested departure reaches those areas, stop and refer it to the controlling owner.

## Review

The Site Lead reviews active exceptions at shift handoff and event closeout. Long-running exceptions receive a daily confirmation that the alternative remains suitable. An expired exception is removed from signs, room boards, contact cards, and vendor instructions.

Clinical Operations reviews recurring exceptions monthly. The review asks whether the normal procedure is unclear, resources are insufficient, a contact route is unreliable, or a formal document revision is needed. Each corrective action has an accountable role and evidence of completion.

## Closing the Record

Close an exception when normal operation resumes, the alternative becomes an approved controlled process, or the Site Lead ends the affected activity. Record end time, verification, removed controls, and remaining follow-up. Keep the original rationale and approval in the timeline; do not rewrite the event as if standard procedure occurred.
[[PAGE]]
# Chapter 44 — End-of-Event Handoff

## Purpose

The end-of-event handoff transfers an operation from active response to reconciliation and improvement. It prevents restoration announcements from stranding kit supplies, temporary signs, room constraints, vendor actions, reporting obligations, or unreviewed evidence.

The active lead prepares a final operating summary stating event start, accepted restoration, affected sites, final severity, resolved workstreams, temporary arrangements removed, and remaining actions. Each open item includes owner, due date, source record, and decision still needed.

## Receiving Owners

Functional owners explicitly accept follow-up. IT retains technical incident actions, Facilities retains repairs and vendor work, Compliance retains its reporting records, supply custodians retain replenishment, and Clinical Operations retains case closeout and improvement review. One function’s closure never implies another function’s record is complete.

For downtime, hand off `OPS-DT-LOG`, kit state, inventory discrepancy, evidence-package link, and any unreconciled site. For a building event, include room release, barriers, access routes, work orders, vendor return, and recurring alarm review.

## Acceptance

The Site Lead confirms that ordinary operations have resumed or states the remaining approved constraint. Receiving roles accept their items in the case. If an owner cannot accept, the active lead escalates before closing active coordination.

## Communication

Publish a final status to the operational distribution and a leadership close message when required. Withdraw or expire temporary signs and notices. Tell the next shift where closeout materials are stored and which deadlines occur during its hours.

The handoff is complete when active timers have ended, required records are linked, every remaining action has acceptance, and the closeout review is scheduled. The case stays open for Chapter 45 reconciliation.
[[PAGE]]
# Chapter 45 — Closeout and Improvement Log

## Closeout Deadline

Within `2 business days` of restoration, the Site Lead reconciles `OPS-DT-LOG`, closes `OPS-INC-3`, and records `one improvement owner`. The deadline begins at the accepted operational restoration time. If one site remains constrained, record separate restoration states and keep the affected workstream open.

## Reconciliation Review

Compare activation, severity history, status cadence, shift acceptances, duty acknowledgments, restoration checks, kit inventory, room state, vendor references, Facilities and IT records, executive updates, and evidence-package index. Explain timestamp differences rather than silently choosing one source. Confirm temporary messages, signs, routes, and barriers were removed or assigned.

Verify that separate compliance or security obligations were routed to their owners without copying restricted evidence into the operations package. A cross-reference proves routing, not completion of the other function’s process.

## Improvement Selection

Choose a specific coordination improvement supported by the event: contact-card correction, revised supply par, clearer room-release check, faster workstream collection, improved handoff cue, vendor instruction, or drill scenario. Name the accountable role, due date, expected result, and evidence that will show completion. More actions may be recorded, but one primary owner maintains the improvement log.

## Case Closure

The Site Lead signs the final summary after all operational actions are complete or accepted as dated follow-up. Closing `OPS-INC-3` freezes the event timeline; later improvement updates occur in the readiness record and link back to the case.

The Director of Clinical Operations reviews overdue improvements during the monthly readiness review. A closed case may be referenced for learning but is not rewritten. If the same disruption returns, open or reopen a case under Chapter 9 and cross-reference this closeout.

## Revision History

| Revision | Effective date | Summary |
| --- | --- | --- |
| 2026.1 | 2026-01-01 | Issued the current coordination manual and integrated readiness, downtime, facilities, training, evidence, and closeout practices. |
