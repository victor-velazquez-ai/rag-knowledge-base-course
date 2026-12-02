---
document_id: NSH-PROC-110
title: Vendor Onboarding Procedure
tenant_id: northstar-health
department: procurement
revision: 2026.1
status: active
effective_date: 2026-01-01
knowledge_version: 2026.1
allowed_roles: procurement,finance,compliance
target_pages: 5
---
FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE

# Vendor Onboarding Procedure

## Purpose

This procedure explains how Procurement creates and activates a supplier record for Northstar Health. It establishes an intake ticket, prevents duplicate records, coordinates risk and tax reviews, protects supplier information, and verifies that the vendor is ready before a purchase order or payment is issued.

## Scope

The procedure applies to new suppliers of goods or services, independent business entities receiving company payment, and existing vendors requiring a new legal entity record. It also applies when a requester believes a new record is needed but a similar supplier already exists. Employee reimbursements, payroll payees, and government remittances handled outside the vendor master are excluded.

A vendor record is not approval to buy. Financial authority, sourcing, contracting, due diligence, and purchase-order requirements remain in force. Procurement may complete onboarding while a purchase request is under review, but no one may promise work solely because a vendor ticket has been opened.

## Roles

The **requester** describes the business need and supplies a business contact. The **Procurement Intake Analyst** checks completeness and searches for existing records. **Vendor Master Data** creates or changes the supplier record. **Compliance** performs the due-diligence activities assigned by risk. **Finance** validates tax and payment setup through approved channels. The **buyer** confirms readiness for procurement use.

## Prerequisites

Before initiating onboarding, the requester confirms that a current approved supplier cannot meet the need. The requester gathers the supplier's legal name, business address, website, goods or services category, operating countries, proposed spend, contract term, and Northstar Health business owner. Banking and tax documents must come through the secure supplier channel, not ordinary email.

The requester should also identify expected system or facility access, subcontracting, information handling, and any urgency. Procurement uses those details to select review paths; the requester must not answer risk questions on the supplier's behalf.

## Intake Category

New vendors begin in ticket category VEN-NEW. One ticket is opened for each proposed legal entity. The subject line uses the supplier's legal name and the requesting department, while the structured fields contain spend, category, business owner, and desired readiness date.

The ticket must not contain passwords, bank-account details, tax identifiers, or confidential documents. Those items are collected through approved secure forms and referenced in the ticket by status only.
[[PAGE]]
# Vendor Onboarding Procedure — Intake Steps

## Step 1: Submit the Request

The requester opens VEN-NEW and completes every required field. The business justification explains what the supplier will provide and why an existing source is unsuitable. A desired order date is useful for planning but does not create an expedited entitlement.

The requester links the related requisition, sourcing event, contract workspace, or project record when available. Proposed spend reflects the expected commitment rather than the first invoice. If several departments expect to use the supplier, the primary business owner identifies the shared scope.

## Step 2: Check Completeness

The Procurement Intake Analyst confirms that the legal name, business purpose, category, countries, spend, access profile, and internal owner are present. Missing information is returned to the requester with specific questions. The ticket stays in **Intake incomplete** until an adequate response is received.

Urgency is evaluated separately from completeness. A request does not skip required fields because a supplier has already begun work. If an unauthorized commitment has occurred, the analyst escalates it to Procurement and Finance while continuing only the onboarding actions they authorize.

## Step 3: Search the Vendor Master

The analyst searches legal name, trade names, former names, address, website domain, tax-registration fragments available to the authorized role, and known parent or affiliate relationships. Search results are compared carefully; similar names do not establish identity, and a matching brand does not prove that the legal payee is the same entity.

The analyst records the search terms and candidate vendor numbers in VEN-NEW. If an active record matches, the analyst confirms whether it is approved for the intended category and location. The request may then be redirected to an existing-vendor update or purchasing path.

## Step 4: Classify the Request

Procurement assigns the goods or services category, estimated spend band, geographic scope, and preliminary risk level. The classification determines which reviews are required. Technology, facilities, security, compliance, finance, or other specialist input may be added based on the proposed relationship.

The risk level may change when new information is received. A low-risk preliminary label is not evidence that due diligence is complete. The ticket should show the current classification and the review that caused any change.

## Step 5: Invite the Supplier

Vendor Master Data sends the supplier an invitation to the secure onboarding portal using independently confirmed contact information. The portal collects legal, tax, ownership, and payment details. The requester should not forward a personal invitation link or upload supplier banking material on the supplier's behalf.

If the invitation is not received, the analyst verifies the contact and domain before resending. A change to the supplier contact or payment destination is treated cautiously and may require independent confirmation under Finance controls.
[[PAGE]]
# Vendor Onboarding Procedure — Review and Due Diligence

## Supplier Submission Review

Vendor Master Data checks that the legal name and address are consistent across the supplier's secure submission, tax documentation, proposed contract, and quote. Material discrepancies are returned for clarification. A trade name may be recorded as an alias, but the legal entity used for contracting and payment must be clear.

Finance reviews tax classification and payment setup through its controlled workflow. Procurement staff do not copy bank numbers into VEN-NEW. The ticket shows whether Finance review is pending, complete, or blocked without exposing restricted financial data.

## Risk Screening

Procurement uses the category, spend, locations, access, information handling, and subcontracting information to assign required checks. Screening may include ownership, sanctions, conflicts, insurance, information security, facilities access, business continuity, and reputation. The depth is proportionate to the proposed relationship.

The supplier and business owner respond to follow-up questions in their respective channels. The business owner is accountable for describing intended use accurately, while specialist reviewers decide whether the evidence meets their requirements.

## High-Risk Vendors

Procurement cannot activate a high-risk vendor until NSH-FRM-450 is complete. The form is the compliance due-diligence record for the high-risk classification. It identifies the review scope, evidence considered, findings, required safeguards, approval or rejection, and any review date.

A conditional decision must state the condition and who verifies it. “Pending paperwork” is not a usable activation status. If Compliance declines the supplier, Procurement closes onboarding without activating the record and informs the requester that another source is required.

## Contract and Sourcing Alignment

Onboarding may progress at the same time as competition and contract review, but those tracks remain distinct. The legal entity on the vendor submission must match the entity named in the contract and purchase documents. A mismatch is resolved before activation or signature.

Procurement records the sourcing route and contract status in the linked purchasing workspace. A completed vendor profile does not waive competitive bidding, signature authority, financial approval, or purchase-order issuance.

## Review Holds

A hold is placed when required information is missing, a screening result needs resolution, a suspected conflict is under review, or supplier details cannot be independently verified. The ticket names the hold owner, requested action, and next review date. The requester receives a business-facing status without restricted investigation detail.

No employee should create a second ticket to evade a hold. Related submissions are linked and returned to the assigned analyst. Urgent operating needs are escalated to Procurement leadership, which may consider alternatives but cannot declare an incomplete high-risk review complete.
[[PAGE]]
# Vendor Onboarding Procedure — Duplicate Resolution and Activation

## Duplicate-Vendor Alert

The onboarding system compares the proposed supplier with existing master records. A close match may involve legal name, address, tax registration, domain, payment information, or corporate relationship. The alert pauses automatic creation so an authorized reviewer can determine whether the record is truly new.

Duplicate-vendor error VEN-DUP-2 routes to master-data review. The Procurement Intake Analyst does not clear the error by changing spelling, punctuation, or address format. The VEN-NEW ticket is linked to the review record and remains pending until a disposition is returned.

## Master-Data Review

Vendor Master Data compares the secure supplier submission with the candidate records. The reviewer chooses one of four dispositions: use existing record, update existing record, create a distinct legal entity, or reject as unverifiable. The decision states the basis and identifies any vendor number to be used.

When an existing record is selected, the reviewer checks status, category, location, payment restrictions, and inactive reason. Reactivation or modification follows the appropriate control; an old record is not reused merely because the name matches.

## Create the Vendor Record

After required reviews are complete, Vendor Master Data creates the legal entity record using standardized name and address conventions. The record includes approved category, tax and payment statuses, relevant restrictions, and links to supporting systems. Restricted financial fields remain visible only to authorized roles.

The system assigns a vendor number. The analyst records that number in VEN-NEW and checks that it points to the intended legal entity. A screen image alone is not sufficient if the underlying record remains inactive.

## Activation Criteria

Activation requires completed identity and tax review, verified payment setup, required risk decisions, resolution of duplicate alerts, and an authorized vendor status. For a high-risk vendor, completed NSH-FRM-450 is mandatory. Any contract, sourcing, or purchasing dependencies are stated clearly even if they do not prevent master-record creation.

The buyer performs a readiness check before use. The check confirms the vendor number, legal name, active status, permitted category, and absence of unresolved blocks. Procurement then notifies the requester through VEN-NEW.

## Verification

The requester verifies that the activation notice identifies the expected supplier and does not place an order directly from the notification. The next step is the approved requisition or purchase-order process. If the notice shows the wrong entity, the requester stops and returns the ticket immediately.

## Rollback and Deactivation

If an incorrect record is activated, Vendor Master Data blocks new activity, preserves the audit history, and determines whether a merge, inactivation, or correction is required. Procurement identifies any requisitions or orders connected to the error. Finance reviews payment exposure. Records are not deleted simply to hide a mistaken creation.
[[PAGE]]
# Vendor Onboarding Procedure — Escalation and Control

## Escalation

Incomplete requester information goes to the business owner and manager. Supplier nonresponse is escalated to the business owner after the scheduled follow-up. Tax or payment verification issues go to Finance; due-diligence questions go to Compliance; duplicate decisions go to Vendor Master Data.

A suspected fraudulent change, impersonation, sanctioned party, undisclosed conflict, or manipulated supplier record is reported promptly through the appropriate security or compliance channel. Procurement places a hold and avoids describing restricted review details in the general ticket.

## Service Expectations

Procurement begins completeness review in the order requests are received, taking risk and operating urgency into account. The desired order date is not a guaranteed completion date. Requesters should allow time for supplier response, screening, contracting, and financial setup before promising delivery.

The analyst posts meaningful status changes in VEN-NEW: incomplete, supplier invited, reviews in progress, on hold, duplicate review, ready for activation, activated, or closed. Status notes identify the next owner and action without repeating protected supplier information.

## Records

VEN-NEW is the coordination record. The secure supplier portal retains supplier-submitted tax and payment information. Compliance retains NSH-FRM-450 and due-diligence evidence. The contract workspace, sourcing event, financial approval, and vendor master remain the authoritative sources for their respective decisions.

Stable identifiers connect those records. Users should not download all evidence into a single unrestricted folder. Retention and access follow the applicable record class and role.

## Related Documents

- NSH-FIN-210, Purchase Approval Standard 2026
- NSH-PROC-220, Procurement Approval Limits Matrix
- NSH-COMP-450, Vendor Due Diligence Standard
- NSH-FRM-450, High-Risk Vendor Due Diligence Record
- Supplier Master Data Standard

## Training and Quality Checks

Procurement Intake and Vendor Master Data staff receive training on legal-entity identification, duplicate searches, secure handling, risk routing, and activation criteria. Periodic quality reviews sample searches, dispositions, required forms, and activation evidence. Findings are corrected in the authoritative record.

## Ownership and Revision

The Head of Procurement owns this procedure with Finance and Compliance. It is reviewed annually and after a material portal, risk, payment, or master-data change. Local work instructions may describe system clicks but may not remove a required review or change the activation criteria.

## Revision History

| Revision | Effective date | Summary | Owner |
| --- | --- | --- | --- |
| 2026.1 | 2026-01-01 | Established VEN-NEW intake, NSH-FRM-450 high-risk gating, and VEN-DUP-2 review. | Head of Procurement |
