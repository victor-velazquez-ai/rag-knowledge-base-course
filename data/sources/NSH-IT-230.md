---
document_id: NSH-IT-230
title: Bring Your Own Device Standard
tenant_id: northstar-health
department: information-technology
revision: 2026.1
status: active
effective_date: 2026-01-01
knowledge_version: 2026.1
allowed_roles: employee,clinical_ops,compliance,it_admin
target_pages: 5
---
FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE

# Bring Your Own Device Standard

## Purpose

This standard defines the conditions under which a personally owned phone or tablet may connect to Northstar Health business services. Enrollment is optional unless a written job requirement provides a company device or another approved method. The standard separates the managed Northstar workspace from personal content and establishes minimum safeguards for corporate access.

## Scope

The standard applies to employees and contractors who choose to use a supported personal mobile device for email, calendar, collaboration, or approved operational applications. It does not authorize access from a personal desktop, shared family device, jailbroken phone, unsupported operating system, or public kiosk. Company-owned equipment remains governed by NSH-IT-220.

## Definitions

**BYOD** means bring your own device. A **managed workspace** is the encrypted application and data boundary controlled by Northstar's mobile-management service. **Remote wipe** means removal of that workspace and its corporate credentials. **Device encryption** protects stored information when the device is locked. A **screen lock** requires a passcode or approved biometric after a configured period.

## Eligibility

A device is eligible only if its model and operating-system version appear on the support list, security updates remain available, and the device has not been modified to bypass manufacturer controls. The owner must have the authority to enroll it; a borrowed phone or device administered by another organization is not eligible.

BYOD enrollment requires device encryption and screen lock before corporate access. The management service also checks system integrity, minimum operating-system version, and the presence of a supported workspace application. A failed check prevents activation but does not permit IT to weaken the requirement.

## Consent and enrollment form

The enrollment form is NSH-FRM-230. It explains the controls applied to the business workspace, the circumstances for removal, the owner's responsibilities, and the support boundary. The user acknowledges the form before a profile is issued. Enrollment may be withdrawn later by removing corporate access and completing the workspace-removal process.

Supervisors approve the business need but do not receive visibility into personal applications or files. Information Technology confirms technical eligibility and records the device model, operating-system family, workspace identifier, and enrollment date.
[[PAGE]]
# Bring Your Own Device Standard — 2

## Enrollment procedure

1. Read NSH-FRM-230 and submit the acknowledgment through the service portal.
2. Confirm that the device has a current backup of personal material using the owner's chosen method.
3. Enable encryption, a compliant screen lock, automatic time, and supported system updates.
4. Install the approved workspace application from the official store.
5. Authenticate with the user's Northstar account and complete multi-factor registration.
6. Allow the compliance check to create the managed workspace and corporate certificate.
7. Test business email and one approved application without copying data to a personal location.

Enrollment must be performed by the device owner. Service Desk staff may explain setup messages but must not ask for the personal device passcode, cloud-account password, private backup key, or biometric sample. If the application requests an unexpected permission, stop and compare it with the current setup guide.

## Required configuration

The screen must lock after the centrally defined inactivity period, and the passcode must meet the displayed length and complexity rules. Automatic time remains enabled because authentication depends on accurate clocks. Devices must accept security updates while the manufacturer supports them. Rooting, jailbreaking, or sideloading a modified workspace client makes the device noncompliant.

The managed workspace prevents ordinary copy-and-paste, unmanaged backups, and saving attachments to personal storage when those controls are supported. Corporate applications use the workspace certificate and may require reauthentication after a risk signal or extended period of inactivity.

## Acceptable use

The personal device may be used for approved Northstar communications and tasks appropriate to its applications. Business records should be completed in the designated system rather than retained in mobile downloads. Users must not forward corporate messages to personal accounts, capture restricted screens with another device, or allow another person to use an unlocked business session.

Personal use outside the managed workspace remains the owner's responsibility. Northstar does not pay ordinary service, data, repair, or replacement costs unless a separate written arrangement applies. Enrollment does not convert the device into company property or guarantee that every business application will be available on it.

## Shared and family access

A personal device with shared household use may enroll only when each other user has a separate profile and cannot open the Northstar workspace. If the operating system does not provide adequate separation, the owner must use another approved access method.
[[PAGE]]
# Bring Your Own Device Standard — 3

## Privacy boundary

Mobile management receives technical information needed to protect the workspace, such as device model, operating-system version, encryption status, compliance state, workspace identifier, and last business check-in. It may also show corporate applications and certificates. The service is not configured to collect personal messages, personal contacts, private photographs, browsing history outside managed applications, or the contents of personal backups.

The support team should troubleshoot from workspace and compliance information first. A request to view the physical screen requires the owner's consent and should be limited to the relevant setting or error. Users may conceal unrelated notifications before screen sharing. Staff do not ask the owner to search personal files to prove compliance.

## Remote removal

A remote wipe removes Northstar workspace data but does not authorize inspection of personal files. It may be initiated when the device is reported lost, the user separates, enrollment is withdrawn, the device becomes materially noncompliant, or Information Security directs containment. The action removes corporate applications, certificates, cached business content, and managed account tokens to the extent supported by the platform.

The owner should keep personal backups because Northstar cannot guarantee that an operating-system or vendor failure will preserve unrelated content. The ordinary command targets the managed workspace rather than a factory reset. If a platform limitation creates a risk of broader deletion, IT must explain the limitation before enrollment or use a different access method.

## Lost or stolen personal device

Report the loss promptly to the Service Desk and, when appropriate, to the mobile carrier. Provide the approximate time, last known location, whether the phone was locked, and whether business applications were recently open. Do not include personal cloud credentials in the report.

Information Security may revoke business sessions and direct a workspace wipe. The owner decides whether to use personal location or consumer device-recovery features. Northstar staff will not log in to the owner's personal cloud account or attempt physical recovery from an unsafe place.

## Replacement and repair

Before a device is sold, traded, recycled, or sent to a repair provider, the user removes the Northstar workspace through the supported process. A backup restoration to a new phone does not automatically authorize business access; the replacement must pass eligibility checks and enroll separately. A loaner issued by a repair shop is treated as a new device and may be ineligible.
[[PAGE]]
# Bring Your Own Device Standard — 4

## Noncompliance and access suspension

The management service may block business applications when encryption is disabled, the screen lock is removed, required updates are overdue, the device shows signs of modification, or the workspace certificate is invalid. Suspension protects corporate access and does not lock the owner's personal functions. The user receives a compliance message when the platform can provide one.

To restore access, correct the displayed condition and allow the device to check in again. Repeated failures, an unsupported operating system, or evidence of compromise require Service Desk review. IT may remove the workspace and require use of a company-managed device or browser method instead.

## Support boundaries

The Service Desk supports enrollment, managed applications, corporate authentication, and workspace removal. It does not repair personal hardware, configure a family mobile plan, recover personal photos, select consumer backup services, or resolve charges from a carrier. Support staff may recommend the manufacturer or carrier for those matters.

If a personal issue prevents access, the employee works with the manager on an alternative approved method. A worker should not bypass workspace controls merely because a device is being repaired or a personal cloud account is unavailable.

## Separation and withdrawal

When People Operations authorizes separation, Information Technology revokes business sessions and sends the workspace-removal command. The user may also withdraw from BYOD by opening a service request. Withdrawal removes corporate access; it does not erase attendance, approval, communication, or other business records already stored in Northstar systems.

If a device is offline, the wipe command remains pending according to system capability. IT separately revokes certificates and tokens so the absence of a device check-in does not leave active access. The user should remove the workspace manually when safe to do so and confirm completion through the service request.

## Exceptions

An accessibility need may require a different lock interaction or supported assistive application. The user and manager request review through the accessibility and IT channels without describing medical details in a service ticket. Information Security evaluates an equivalent control where the ordinary configuration is not feasible.

No exception permits an unsupported or modified operating system to retain corporate access. Business urgency alone is not grounds to disable encryption, share credentials, or send files through a personal account.
[[PAGE]]
# Bring Your Own Device Standard — 5

## Roles and responsibilities

The device owner maintains eligible software, protects the unlocked device, reports loss, and removes the workspace before transfer or repair. Managers confirm business need and ensure an alternative work method when BYOD is unavailable. The Service Desk supports enrollment and removal. Information Security defines compliance controls and directs containment. Identity administrators revoke corporate sessions and certificates when access ends.

## Records

The enrollment record contains NSH-FRM-230, the business approver, device model, operating-system family, workspace identifier, enrollment and removal dates, and material compliance events. It should not contain personal passwords, private application lists, personal communications, or copies of unrelated device screens.

Service tickets retain the error, relevant technical state, action taken, and outcome. Security investigation details are kept in the restricted case. Records follow NSH-COMP-320 and any applicable preservation instruction.

Enrollment inventories are reviewed for devices that have stopped checking in, reached end of support, or remained assigned after access ended. IT contacts the owner or removes the workspace according to the recorded status. A stale inventory entry is investigated before it is deleted.

## Training

Users receive a short orientation during enrollment covering workspace boundaries, loss reporting, screen locking, approved storage, and removal. Annual security training reinforces phishing and authentication expectations that apply on both personal and company equipment. Completion of training does not substitute for accepting the BYOD form.

## Related documents

- NSH-IT-220, Device and Access Policy 2026
- NSH-IT-240, Multi-Factor Authentication Support Standard
- NSH-IT-310, Security Incident Intake Standard
- NSH-COMP-320, Records Retention Schedule

## Standard ownership

The Director of Information Technology owns this standard. Information Security approves the compliance profile, and the Service Desk maintains the enrollment guide. Questions about personal privacy boundaries or an unexpected permission request should be escalated before enrollment proceeds.

## Revision history

| Revision | Effective date | Summary |
| --- | --- | --- |
| 2026.1 | 2026-01-01 | Established NSH-FRM-230, mandatory encryption and screen lock, and workspace-only remote removal. |

## Practical reminder

Participation is a choice unless another written employment arrangement applies. A user who prefers not to enroll a compatible personal device should ask the manager for an approved work method rather than attempting access through an unmanaged application.

Managers should plan a workable alternative for travel, repair periods, and employees who withdraw enrollment. Personal ownership must not force a worker to weaken device privacy or pay unexpected support costs.
