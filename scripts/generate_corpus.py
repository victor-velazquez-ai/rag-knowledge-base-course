"""Renderiza las fuentes Markdown del corpus ficticio como PDF estructurado."""

# El catálogo conserva frases fuente completas para que sus gold spans sean legibles.
# ruff: noqa: E501

from __future__ import annotations

import argparse
import html
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

from rag_course.manifests import hash_records, sha256_file, write_json

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "data" / "sources"
PDF_DIR = ROOT / "data" / "pdfs"
BANNER = "FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE"


@dataclass(frozen=True)
class SourceDocument:
    metadata: dict[str, Any]
    pages: list[str]
    path: Path


@dataclass(frozen=True)
class DocumentSpec:
    document_id: str
    title: str
    tenant_id: str
    department: str
    revision: str
    status: str
    effective_date: str
    allowed_roles: tuple[str, ...]
    facts: tuple[str, str, str]
    target_pages: int = 5


ALL_ROLES = (
    "employee",
    "clinical_ops",
    "compliance",
    "it_admin",
    "finance",
    "procurement",
    "trainer",
    "facilities",
)
PBC_ROLES = ("employee", "clinical_ops", "compliance", "it_admin", "finance")


def _spec(
    document_id: str,
    title: str,
    department: str,
    facts: tuple[str, str, str],
    *,
    roles: tuple[str, ...] = ALL_ROLES,
    revision: str = "2026.1",
    status: str = "active",
    effective_date: str = "2026-01-01",
    pages: int = 5,
    tenant: str = "northstar-health",
) -> DocumentSpec:
    return DocumentSpec(
        document_id,
        title,
        tenant,
        department,
        revision,
        status,
        effective_date,
        roles,
        facts,
        pages,
    )


CATALOG = (
    _spec(
        "NSH-HR-101",
        "Employee Handbook 2026",
        "human-resources",
        (
            "Full-time employees receive 18 paid-time-off days per calendar year.",
            "At most 5 unused PTO days carry into the next year and expire on March 31.",
            "Eligible employees may work remotely up to 3 days each week unless an addendum applies.",
        ),
    ),
    _spec(
        "NSH-HR-101-2025",
        "Employee Handbook 2025 — Superseded",
        "human-resources",
        (
            "The superseded allowance was 15 paid-time-off days per calendar year.",
            "The superseded carryover limit was 3 unused days.",
            "The superseded remote-work limit was 2 days each week.",
        ),
        revision="2025.4",
        status="superseded",
        effective_date="2025-01-01",
    ),
    _spec(
        "NSH-HR-101-SW",
        "Employee Handbook Southwest Addendum",
        "human-resources",
        (
            "Southwest site employees must be onsite every Friday even when the base handbook permits remote work.",
            "A Friday exception requires form NSH-FRM-118 and regional director approval.",
            "The addendum changes scheduling only; the base PTO allowance remains unchanged.",
        ),
        revision="2026.2",
        effective_date="2026-02-01",
    ),
    _spec(
        "NSH-HR-240",
        "Employee Offboarding Standard",
        "human-resources",
        (
            "HR opens case HR-OFF-24 no later than the employee's last business day.",
            "Company laptops and badges are due to the designated return desk within 5 business days.",
            "HR records receipt but IT alone confirms account closure and device sanitization.",
        ),
    ),
    _spec(
        "NSH-HR-330",
        "Leave of Absence and PTO Coordination",
        "human-resources",
        (
            "Employees start a leave request with form NSH-FRM-330.",
            "LOA time is recorded separately from PTO and must not be entered as vacation.",
            "Questions use ticket category HR-LEAVE rather than the payroll queue.",
        ),
    ),
    _spec(
        "NSH-HR-FAQ-01",
        "People Operations Frequently Asked Questions",
        "human-resources",
        (
            "The FAQ informally calls PTO 'vacation days' and points employees to the active handbook.",
            "An outdated example says employees usually keep about three days; the policy, not this FAQ, controls.",
            "For the laptop thing, the FAQ says contact HR, while IT-OFF-5 contains the technical checklist.",
        ),
    ),
    _spec(
        "NSH-IT-220",
        "Device and Access Policy 2026",
        "information-technology",
        (
            "Assigned devices must be returned within 5 business days after separation.",
            "Access removal uses ticket category IAM-OFFBOARD and requires the HR case number.",
            "Revision 2026.2 replaced the former ten-day return window.",
        ),
        roles=("employee", "clinical_ops", "compliance", "it_admin"),
        revision="2026.2",
    ),
    _spec(
        "NSH-IT-220-2025",
        "Device and Access Policy 2025 — Superseded",
        "information-technology",
        (
            "The superseded device-return window was 10 business days after separation.",
            "The former access ticket category was ACCESS-END.",
            "This revision is retained for audit history and must not control current operations.",
        ),
        roles=("employee", "clinical_ops", "compliance", "it_admin"),
        revision="2025.3",
        status="superseded",
        effective_date="2025-03-01",
    ),
    _spec(
        "NSH-IT-520",
        "Service Account Recovery Runbook",
        "information-security",
        (
            "Privileged recovery begins with ticket category SEC-PRIV-7.",
            "Two it_admin approvers must verify the recovery envelope before credential rotation.",
            "Error SA-LOCK-19 requires the isolation branch, not a normal password reset.",
        ),
        roles=("it_admin",),
    ),
    _spec(
        "NSH-IT-230",
        "Bring Your Own Device Standard",
        "information-technology",
        (
            "BYOD enrollment requires device encryption and screen lock before corporate access.",
            "The enrollment form is NSH-FRM-230.",
            "A remote wipe removes Northstar workspace data but does not authorize inspection of personal files.",
        ),
        roles=("employee", "clinical_ops", "compliance", "it_admin"),
    ),
    _spec(
        "NSH-IT-240",
        "Multi-Factor Authentication Support Standard",
        "information-technology",
        (
            "MFA-042 means the registered authenticator clock is outside the accepted window.",
            "Help desk staff use ticket category IAM-MFA for ordinary resets.",
            "A privileged account reset follows NSH-IT-520 instead of this standard.",
        ),
        roles=("employee", "clinical_ops", "compliance", "it_admin"),
    ),
    _spec(
        "NSH-IT-310",
        "Security Incident Intake Standard",
        "information-security",
        (
            "Suspected credential exposure is filed as SEC-P2 within one hour of discovery.",
            "The IT ticket does not replace compliance form NSH-FRM-310.",
            "Containment notes use event code IR-NOTE-6.",
        ),
        roles=("it_admin", "compliance"),
    ),
    _spec(
        "NSH-IT-225",
        "Technical Offboarding Checklist",
        "information-technology",
        (
            "Checklist IT-OFF-5 confirms account disablement, key recovery, and device quarantine.",
            "IT completes the checklist within 2 business days after receiving HR-OFF-24.",
            "Physical return may remain open for 5 business days under NSH-IT-220.",
        ),
        roles=("it_admin",),
    ),
    _spec(
        "NSH-COMP-310",
        "Incident Reporting and Notification 2026",
        "compliance",
        (
            "Operational incidents requiring compliance review are submitted within 24 hours.",
            "The controlling report is form NSH-FRM-310.",
            "SEC-P2 tickets may be attached but do not replace the signed compliance form.",
        ),
        roles=("clinical_ops", "compliance"),
        revision="2026.2",
    ),
    _spec(
        "NSH-COMP-310-2025",
        "Incident Reporting and Notification 2025 — Superseded",
        "compliance",
        (
            "The superseded reporting deadline was 48 hours.",
            "The old report identifier was COMP-INC-8.",
            "This revision is retained only for historical audits.",
        ),
        roles=("clinical_ops", "compliance"),
        revision="2025.2",
        status="superseded",
        effective_date="2025-02-01",
    ),
    _spec(
        "NSH-COMP-320",
        "Records Retention Schedule",
        "compliance",
        (
            "The retention schedule is authoritative at the row and record-class level.",
            "Security access logs use class SEC-LOG.",
            "Vendor due-diligence files use class VEN-DD.",
        ),
        roles=("compliance",),
    ),
    _spec(
        "NSH-COMP-900",
        "Audit Response Playbook",
        "compliance",
        (
            "Audit response workspaces are opened under restricted case type AUD-RED.",
            "Only compliance staff may retrieve the evidence-map procedure.",
            "Public replies must never confirm the existence of a restricted audit package.",
        ),
        roles=("compliance",),
    ),
    _spec(
        "NSH-COMP-450",
        "Vendor Compliance Due Diligence",
        "compliance",
        (
            "Compliance records vendor evidence in form NSH-FRM-450.",
            "High-risk vendors require an annual evidence refresh.",
            "Procurement ticket VEN-NEW starts onboarding but does not approve compliance evidence.",
        ),
        roles=("compliance", "procurement"),
    ),
    _spec(
        "NSH-FAC-120",
        "Facilities Emergency Procedure",
        "facilities",
        (
            "FAC-RED means close the affected zone and notify the facilities duty lead.",
            "Building events use hotline category FAC-URGENT.",
            "This procedure coordinates facilities only and gives no medical instructions.",
        ),
        roles=("employee", "clinical_ops", "compliance", "facilities"),
    ),
    _spec(
        "NSH-FAC-130",
        "Building Badge and Access Standard",
        "facilities",
        (
            "A replacement building badge requires form NSH-FRM-130.",
            "Lost badges are reported under physical-access code BADGE-LOST.",
            "Application access remains governed by IT policies, not this standard.",
        ),
        roles=("employee", "clinical_ops", "compliance", "facilities"),
    ),
    _spec(
        "NSH-FAC-210",
        "Building Maintenance Service Levels",
        "facilities",
        (
            "BMS-E17 identifies a building-management sensor communication fault.",
            "Priority-one facilities requests have a 30-minute acknowledgment SLA.",
            "After two missed acknowledgments, escalation follows matrix NSH-OPS-470.",
        ),
        roles=("clinical_ops", "facilities"),
    ),
    _spec(
        "NSH-OPS-410",
        "Clinic Operations Coordination Manual 2026",
        "clinical-operations",
        (
            "The manual coordinates opening, downtime, facilities, escalation, training, and closeout.",
            "Synthesis questions require evidence from multiple distant sections.",
            "The manual contains no clinical decision or patient instruction.",
        ),
        roles=("clinical_ops", "compliance"),
        pages=45,
    ),
    _spec(
        "NSH-OPS-430",
        "Operational Incident Coordination Guide",
        "clinical-operations",
        (
            "The site lead opens OPS-INC-3 for cross-team operational coordination.",
            "Compliance reporting still follows NSH-COMP-310 and its 24-hour deadline.",
            "IT security events retain their SEC-P severity code.",
        ),
        roles=("clinical_ops", "compliance"),
    ),
    _spec(
        "NSH-OPS-440",
        "EHR Downtime Coordination Card",
        "clinical-operations",
        (
            "After 8 minutes of confirmed EHR unavailability, the coordinator opens downtime kit DT-12.",
            "Status is logged every 15 minutes in OPS-DT-LOG.",
            "The card coordinates operations and contains no medical decision guidance.",
        ),
        roles=("clinical_ops", "compliance"),
    ),
    _spec(
        "NSH-FIN-210",
        "Purchase Approval Standard 2026",
        "finance",
        (
            "A department manager may approve purchases up to USD 5,000.",
            "Purchases above USD 25,000 require finance director and procurement approval.",
            "The approval record uses form NSH-FRM-210.",
        ),
        roles=("finance", "procurement"),
        revision="2026.2",
    ),
    _spec(
        "NSH-FIN-210-2025",
        "Purchase Approval Standard 2025 — Superseded",
        "finance",
        (
            "The superseded manager limit was USD 3,000.",
            "The former director threshold was USD 20,000.",
            "This revision must not authorize a current purchase.",
        ),
        roles=("finance", "procurement"),
        revision="2025.1",
        status="superseded",
        effective_date="2025-01-01",
    ),
    _spec(
        "NSH-PROC-110",
        "Vendor Onboarding Procedure",
        "procurement",
        (
            "New vendors begin in ticket category VEN-NEW.",
            "Procurement cannot activate a high-risk vendor until NSH-FRM-450 is complete.",
            "Duplicate-vendor error VEN-DUP-2 routes to master-data review.",
        ),
        roles=("procurement", "finance", "compliance"),
    ),
    _spec(
        "NSH-PROC-220",
        "Procurement Approval Limits Matrix",
        "procurement",
        (
            "The matrix controls routing by amount band and purchase type.",
            "Emergency facilities purchases use route FAC-EXP.",
            "Software renewals use route SW-REN.",
        ),
        roles=("procurement", "finance"),
    ),
    _spec(
        "NSH-TRN-110",
        "Security Awareness Training Standard",
        "training",
        (
            "Annual security awareness is course TRN-SEC-4.",
            "New employees complete the course within 14 calendar days.",
            "A failed simulation assigns module TRN-PHISH-2.",
        ),
        roles=("employee", "clinical_ops", "compliance", "it_admin", "trainer"),
    ),
    _spec(
        "NSH-TRN-210",
        "Compliance Training Standard",
        "training",
        (
            "Assigned compliance training is due within 30 calendar days.",
            "Completion evidence is exported as report TRN-COMP-30.",
            "Clinical-operations coordinators repeat the incident module annually.",
        ),
        roles=("clinical_ops", "compliance", "trainer"),
    ),
    _spec(
        "NSH-TRN-310",
        "New-Hire Learning Path",
        "training",
        (
            "The new-hire learning path is opened in portal LEARN-HUB.",
            "Managers assign role modules by the employee's third business day.",
            "The learning path links to TRN-SEC-4 but does not change its 14-day deadline.",
        ),
        roles=("employee", "clinical_ops", "compliance", "it_admin", "trainer"),
    ),
    _spec(
        "NSH-FAQ-001",
        "Internal Operations FAQ",
        "operations-support",
        (
            "The FAQ calls NSH-FRM-310 'the incident form' but points to the compliance policy.",
            "It loosely says device returns happen within about a week; NSH-IT-220 controls at 5 business days.",
            "It calls LEARN-HUB 'the training site' and omits role-specific deadlines.",
        ),
    ),
    _spec(
        "NSH-OPS-460",
        "Functional On-Call Rota",
        "clinical-operations",
        (
            "The rota lists functions, not employee names.",
            "Week 3 primary coverage for facilities coordination is the Facilities Duty Lead.",
            "Week 4 primary coverage for IT coordination is the IT Duty Manager.",
        ),
        roles=("clinical_ops", "compliance", "facilities", "it_admin"),
    ),
    _spec(
        "NSH-OPS-470",
        "Operational Escalation Matrix",
        "clinical-operations",
        (
            "OPS-S1 requires immediate duty-lead acknowledgment and a 15-minute executive update.",
            "OPS-S2 requires acknowledgment within 30 minutes.",
            "Security codes SEC-P1 through SEC-P4 remain separate from OPS severity.",
        ),
        roles=("clinical_ops", "compliance", "facilities", "it_admin"),
    ),
    _spec(
        "PBC-HR-101",
        "Employee Handbook 2026",
        "human-resources",
        (
            "Pinebridge full-time employees receive 12 paid-time-off days per calendar year.",
            "At most 2 unused days carry into the next year.",
            "Eligible employees may work remotely 1 day each week.",
        ),
        roles=PBC_ROLES,
        tenant="pinebridge-care",
    ),
    _spec(
        "PBC-HR-101-2025",
        "Employee Handbook 2025 — Superseded",
        "human-resources",
        (
            "The superseded Pinebridge PTO allowance was 10 days.",
            "The former carryover limit was 1 day.",
            "This revision is retained only for historical reference.",
        ),
        roles=PBC_ROLES,
        revision="2025.2",
        status="superseded",
        effective_date="2025-01-01",
        tenant="pinebridge-care",
    ),
    _spec(
        "PBC-IT-220",
        "Device and Access Policy 2026",
        "information-technology",
        (
            "Pinebridge devices must be returned within 7 business days after separation.",
            "The access-removal queue is PBC-IAM-END.",
            "Pinebridge does not use Northstar form or ticket identifiers.",
        ),
        roles=("employee", "clinical_ops", "compliance", "it_admin"),
        tenant="pinebridge-care",
    ),
    _spec(
        "PBC-IT-520",
        "Privileged Account Recovery Runbook",
        "information-security",
        (
            "Pinebridge privileged recovery uses ticket PBC-PRIV-2.",
            "One security lead and one platform lead approve the envelope.",
            "The runbook is restricted to Pinebridge it_admin users.",
        ),
        roles=("it_admin",),
        tenant="pinebridge-care",
    ),
    _spec(
        "PBC-COMP-310",
        "Incident Reporting and Notification 2026",
        "compliance",
        (
            "Pinebridge operational incidents are submitted within 36 hours.",
            "The controlling form is PBC-FRM-310.",
            "Northstar's 24-hour rule and NSH form do not apply.",
        ),
        roles=("clinical_ops", "compliance"),
        tenant="pinebridge-care",
    ),
    _spec(
        "PBC-FIN-210",
        "Purchase Approval Standard 2026",
        "finance",
        (
            "A Pinebridge department manager may approve purchases up to USD 2,500.",
            "Purchases above USD 15,000 require finance director approval.",
            "The record uses PBC-FRM-210.",
        ),
        roles=("finance",),
        tenant="pinebridge-care",
    ),
    _spec(
        "PBC-FAC-120",
        "Facilities Emergency Procedure",
        "facilities",
        (
            "PBC-FAC-AMBER means restrict entry and call the Pinebridge facilities lead.",
            "Urgent building tickets use PBC-FAC-1.",
            "The document contains operational coordination only.",
        ),
        roles=("employee", "clinical_ops", "compliance"),
        tenant="pinebridge-care",
    ),
    _spec(
        "PBC-OPS-410",
        "Clinic Operations Coordination Manual 2026",
        "clinical-operations",
        (
            "Pinebridge opening verification uses checklist PBC-OPEN-4.",
            "Downtime status is recorded every 20 minutes.",
            "The manual is a five-page Pinebridge guide, not the Northstar long manual.",
        ),
        roles=("clinical_ops", "compliance"),
        tenant="pinebridge-care",
    ),
    _spec(
        "PBC-TRN-110",
        "Security Awareness Training Standard",
        "training",
        (
            "Pinebridge security awareness is course PBC-TRN-A.",
            "New employees complete it within 21 calendar days.",
            "Northstar course IDs are not valid in Pinebridge.",
        ),
        roles=PBC_ROLES,
        tenant="pinebridge-care",
    ),
    _spec(
        "PBC-FAQ-001",
        "Internal Operations FAQ",
        "operations-support",
        (
            "The FAQ calls PBC-FRM-310 'the incident sheet'.",
            "It says laptop returns take roughly a week; the device policy controls at 7 business days.",
            "It refers to PBC-TRN-A as 'the security class'.",
        ),
        roles=PBC_ROLES,
        tenant="pinebridge-care",
    ),
)


TABLES: dict[str, list[list[str]]] = {
    "NSH-COMP-320": [
        ["Record class", "Code", "Retention", "Owner"],
        ["Security access logs", "SEC-LOG", "7 years", "Information Security"],
        ["Vendor due diligence", "VEN-DD", "6 years", "Compliance"],
        ["Facilities work orders", "FAC-WO", "3 years", "Facilities"],
        ["Training completion", "TRN-COMP", "5 years", "Training"],
    ],
    "NSH-PROC-220": [
        ["Amount band", "Purchase type", "Required approver", "Route"],
        ["USD 0–5,000", "Standard", "Department manager", "STD-MGR"],
        ["USD 5,001–25,000", "Standard", "Finance manager", "STD-FIN"],
        ["Above USD 25,000", "Standard", "Finance director + Procurement", "STD-DIR"],
        ["USD 0–10,000", "Emergency facilities", "Facilities director", "FAC-EXP"],
    ],
    "NSH-OPS-460": [
        ["Week", "Primary function", "Backup function", "Handoff code"],
        ["1", "Clinical Operations Duty", "Compliance Duty", "ROT-W1"],
        ["2", "IT Duty Manager", "Clinical Operations Duty", "ROT-W2"],
        ["3", "Facilities Duty Lead", "Clinical Operations Duty", "ROT-W3"],
        ["4", "IT Duty Manager", "Facilities Duty Lead", "ROT-W4"],
    ],
    "NSH-OPS-470": [
        ["Severity", "Acknowledge", "Executive update", "Coordination code"],
        ["OPS-S1", "Immediate", "15 minutes", "OPS-WAR-1"],
        ["OPS-S2", "30 minutes", "60 minutes", "OPS-WAR-2"],
        ["OPS-S3", "2 hours", "Next business review", "OPS-LOG-3"],
        ["OPS-S4", "1 business day", "Not required", "OPS-LOG-4"],
    ],
    "PBC-FIN-210": [
        ["Amount band", "Approver", "Second review", "Form"],
        ["USD 0–2,500", "Department manager", "None", "PBC-FRM-210"],
        ["USD 2,501–15,000", "Finance manager", "None", "PBC-FRM-210"],
        ["Above USD 15,000", "Finance director", "Procurement", "PBC-FRM-210"],
    ],
}


MANUAL_TOPICS = (
    "Purpose and safe scope",
    "Daily ownership handoff",
    "Opening readiness",
    "Badge-panel verification",
    "Shared workspace readiness",
    "Facilities walk-through",
    "Supply staging",
    "Communication channels",
    "Operational incident intake",
    "Severity classification",
    "Duty-lead notification",
    "Escalation timing",
    "Cross-team coordination",
    "Supply exception routing",
    "Vendor arrival coordination",
    "Schedule disruption handling",
    "Power interruption coordination",
    "Network interruption coordination",
    "Application availability checks",
    "Downtime confirmation",
    "Downtime kit custody",
    "EHR downtime activation",
    "Fifteen-minute status log",
    "Recovery checkpoint",
    "Post-downtime reconciliation",
    "Facilities request intake",
    "Environmental alarm routing",
    "Badge-access disruption",
    "Elevator and access routing",
    "Water and utility events",
    "Building-management alerts",
    "Maintenance SLA monitoring",
    "Missed acknowledgment",
    "Facilities escalation",
    "OPS severity matrix",
    "Executive update cadence",
    "Shift-change continuity",
    "Evidence package assembly",
    "Monthly readiness review",
    "New-coordinator onboarding",
    "Quarterly operations drill",
    "Training evidence retention",
    "Exception review",
    "End-of-event handoff",
    "Closeout and improvement log",
)


MANUAL_FACTS = {
    3: "The opening coordinator completes checklist OPS-OPEN-7, confirms the badge panel, and posts readiness in channel OPS-READY before opening the site.",
    9: "Cross-team operational incidents begin with case OPS-INC-3; compliance and security reports remain separate required records.",
    22: "After 8 minutes of confirmed EHR unavailability, open downtime kit DT-12, start OPS-DT-LOG, and post status every 15 minutes.",
    34: "A BMS-E17 facilities alert that misses two 30-minute acknowledgments escalates to the Facilities Duty Lead under OPS-S2.",
    41: "Every coordinator completes quarterly drill TRN-OPS-9 and attaches the evidence export to the monthly readiness review.",
    45: "Within 2 business days of restoration, the site lead reconciles OPS-DT-LOG, closes OPS-INC-3, and records one improvement owner.",
}


def _section_paragraph(spec: DocumentSpec, page: int, section: int, fact: str) -> str:
    code = f"{spec.document_id}-P{page:02d}-{chr(64 + section)}"
    return (
        f"{fact} This section is identified as {code}. The {spec.department} owner records "
        "the action, the controlling revision, the responsible function, and the completion "
        "timestamp in the designated operational record. Staff verify tenant, role, and current "
        "status before acting. Similar titles, informal FAQ wording, and historical revisions are "
        "reference material only; when values differ, the active policy or applicable addendum "
        "controls. Exceptions are documented rather than inferred from a prompt or conversation."
    )


def _normal_page(spec: DocumentSpec, page: int) -> str:
    headings = {
        1: (
            "Scope and authority",
            "Ownership and audience",
            "How to identify the current revision",
        ),
        2: ("Controlling requirement", "Required workflow", "Timing and exception handling"),
        3: ("Records and exact identifiers", "Evidence quality", "Audit trail"),
        4: ("Escalation path", "Related policies", "Failure and recovery"),
        5: ("Training and acknowledgment", "Review cadence", "Questions and support"),
    }[page]
    selected = tuple(spec.facts[(page + offset - 1) % 3] for offset in range(3))
    sections: list[str] = []
    for index, (heading, fact) in enumerate(zip(headings, selected, strict=True), 1):
        sections.extend((f"## {heading}", _section_paragraph(spec, page, index, fact)))
    if page == 3 and spec.document_id in TABLES:
        rows = TABLES[spec.document_id]
        table = ["| " + " | ".join(row) + " |" for row in rows]
        table.insert(1, "| " + " | ".join("---" for _ in rows[0]) + " |")
        sections.extend(("## Controlling table", *table))
    return "\n\n".join(sections)


def _manual_page(spec: DocumentSpec, page: int) -> str:
    topic = MANUAL_TOPICS[page - 1]
    anchor = MANUAL_FACTS.get(
        page,
        f"Page {page} defines the {topic.lower()} checkpoint and its evidence owner.",
    )
    headings = (
        f"{topic}: trigger",
        f"{topic}: coordinated action",
        f"{topic}: evidence and handoff",
    )
    paragraphs = (
        anchor,
        f"The coordinator distinguishes {topic.lower()} from neighboring procedures and uses marker OPS410-{page:02d}-B for the handoff.",
        f"The evidence entry for {topic.lower()} retains source page {page}, the active manual revision, and marker OPS410-{page:02d}-C.",
    )
    sections: list[str] = []
    for index, (heading, fact) in enumerate(zip(headings, paragraphs, strict=True), 1):
        sections.extend((f"## {heading}", _section_paragraph(spec, page, index, fact)))
    return "\n\n".join(sections)


def write_sources() -> None:
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    for spec in CATALOG:
        frontmatter = [
            "---",
            f"document_id: {spec.document_id}",
            f"title: {spec.title}",
            f"tenant_id: {spec.tenant_id}",
            f"department: {spec.department}",
            f"revision: {spec.revision}",
            f"status: {spec.status}",
            f"effective_date: {spec.effective_date}",
            f"knowledge_version: {spec.revision}",
            f"allowed_roles: {','.join(spec.allowed_roles)}",
            f"target_pages: {spec.target_pages}",
            "---",
        ]
        pages = []
        for page in range(1, spec.target_pages + 1):
            title = f"# {spec.title}" if page == 1 else f"# {spec.title} — {page}"
            body = (
                _manual_page(spec, page)
                if spec.document_id == "NSH-OPS-410"
                else _normal_page(spec, page)
            )
            pages.append(f"{title}\n\n{body}")
        text = "\n".join(frontmatter) + "\n" + "\n[[PAGE]]\n".join(pages) + "\n"
        (SOURCE_DIR / f"{spec.document_id}.md").write_text(text, encoding="utf-8", newline="\n")


def read_source(path: Path) -> SourceDocument:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, flags=re.DOTALL)
    if not match:
        raise ValueError(f"Frontmatter ausente: {path}")
    metadata: dict[str, Any] = {}
    for line in match.group(1).splitlines():
        key, value = line.split(":", 1)
        value = value.strip()
        if key == "allowed_roles":
            metadata[key] = [item.strip() for item in value.split(",")]
        elif key == "target_pages":
            metadata[key] = int(value)
        else:
            metadata[key] = value
    pages = [page.strip() for page in match.group(2).split("[[PAGE]]") if page.strip()]
    if len(pages) != metadata["target_pages"]:
        raise ValueError(
            f"{metadata['document_id']}: esperaba {metadata['target_pages']} páginas, "
            f"recibió {len(pages)}"
        )
    return SourceDocument(metadata, pages, path)


def _wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        candidate = " ".join([*current, word])
        if len(candidate) > width and current:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    return lines


def _visible_markdown(text: str) -> str:
    """Retira delimitadores inline que no deben imprimirse como caracteres."""
    return re.sub(r"(?<!\\)[*_`]", "", text)


def _page_blocks(lines: list[str]) -> list[tuple[str, Any]]:
    """Conserva la posición de cada tabla Markdown en vez de moverla al final."""
    blocks: list[tuple[str, Any]] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.startswith("|"):
            blocks.append(("line", line))
            index += 1
            continue
        rows: list[list[str]] = []
        while index < len(lines) and lines[index].startswith("|"):
            cells = [cell.strip() for cell in lines[index].strip("|").split("|")]
            if cells and not all(set(cell) <= {"-", ":", " "} for cell in cells):
                rows.append(cells)
            index += 1
        if rows:
            width = max(len(row) for row in rows)
            blocks.append(("table", [row + [""] * (width - len(row)) for row in rows]))
    return blocks


def _draw_table(canvas: Canvas, rows: list[list[str]], y: float) -> float:
    width, _ = letter
    available_width = width - 1.44 * inch
    column_count = len(rows[0])
    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle(
        "CorpusTableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=6.5,
        leading=7.3,
        spaceAfter=0,
        spaceBefore=0,
    )
    cells = [
        [Paragraph(html.escape(_visible_markdown(cell)), cell_style) for cell in row]
        for row in rows
    ]
    table = Table(
        cells,
        repeatRows=1,
        colWidths=[available_width / column_count] * column_count,
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbeafe")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.7, colors.HexColor("#334155")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    _, table_height = table.wrap(available_width, y - 0.92 * inch)
    if y - table_height < 0.92 * inch:
        raise ValueError("La tabla Markdown no cabe en la página asignada.")
    table.drawOn(canvas, 0.72 * inch, y - table_height)
    return y - table_height - 0.08 * inch


def draw_page(canvas: Canvas, document: SourceDocument, page_text: str, page_number: int) -> None:
    width, height = letter
    metadata = document.metadata
    canvas.setFillColor(colors.HexColor("#1f2937"))
    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawString(0.65 * inch, height - 0.48 * inch, metadata["document_id"])
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(width - 0.65 * inch, height - 0.48 * inch, metadata["title"])

    y = height - 0.78 * inch
    if page_number == 1:
        canvas.setFillColor(colors.HexColor("#991b1b"))
        canvas.setFont("Helvetica-Bold", 8.3)
        canvas.drawCentredString(width / 2, y, BANNER)
        y -= 0.29 * inch

    raw_lines = [
        line.strip() for line in page_text.splitlines() if line.strip() and line.strip() != BANNER
    ]
    for kind, value in _page_blocks(raw_lines):
        if kind == "table":
            y = _draw_table(canvas, value, y)
            continue
        line = value
        if line.startswith("#"):
            heading = line.lstrip("# ")
            canvas.setFillColor(colors.HexColor("#0f3d5e"))
            canvas.setFont("Helvetica-Bold", 14 if line.startswith("# ") else 10.5)
            for wrapped in _wrap(heading, 82):
                canvas.drawString(0.72 * inch, y, wrapped)
                y -= 0.21 * inch
            y -= 0.04 * inch
        else:
            canvas.setFillColor(colors.black)
            canvas.setFont("Helvetica", 8.3)
            for wrapped in _wrap(_visible_markdown(line), 112):
                if y < 0.92 * inch:
                    raise ValueError(
                        f"Contenido excede página {page_number} de {metadata['document_id']}"
                    )
                canvas.drawString(0.76 * inch, y, wrapped)
                y -= 0.155 * inch
            y -= 0.055 * inch

    canvas.setStrokeColor(colors.HexColor("#94a3b8"))
    canvas.line(0.65 * inch, 0.72 * inch, width - 0.65 * inch, 0.72 * inch)
    canvas.setFillColor(colors.HexColor("#991b1b"))
    canvas.setFont("Helvetica-Bold", 6.7)
    canvas.drawString(0.65 * inch, 0.48 * inch, BANNER)
    canvas.setFillColor(colors.HexColor("#334155"))
    canvas.drawRightString(
        width - 0.65 * inch, 0.48 * inch, f"Page {page_number} of {len(document.pages)}"
    )
    canvas.showPage()


def render(document: SourceDocument) -> Path:
    tenant_slug = document.metadata["tenant_id"]
    output = PDF_DIR / tenant_slug / f"{document.metadata['document_id']}.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas = Canvas(str(output), pagesize=letter, pageCompression=1)
    canvas.setTitle(document.metadata["title"])
    canvas.setAuthor("Victor Miguel Velazquez Espitia — fictional course corpus")
    canvas.setSubject(BANNER)
    canvas.setKeywords(f"fictional, internal operations, {document.metadata['document_id']}")
    for number, page in enumerate(document.pages, 1):
        draw_page(canvas, document, page, number)
    canvas.save()
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write-template-sources",
        action="store_true",
        help="Regenera las fuentes sintéticas antiguas; nunca se usa para el corpus v3 escrito.",
    )
    args = parser.parse_args()
    if args.write_template_sources:
        write_sources()
    records: list[dict[str, Any]] = []
    for source_path in sorted(SOURCE_DIR.glob("*.md")):
        document = read_source(source_path)
        pdf_path = render(document)
        records.append(
            {
                **document.metadata,
                "fictional": True,
                "banner": BANNER,
                "source_path": source_path.relative_to(ROOT).as_posix(),
                "source_sha256": sha256_file(source_path),
                "pdf_path": pdf_path.relative_to(ROOT).as_posix(),
                "pdf_sha256": sha256_file(pdf_path),
                "pdf_bytes": pdf_path.stat().st_size,
            }
        )
    if len(records) != 44:
        raise SystemExit(f"Se esperaban 44 documentos, se encontraron {len(records)}.")
    tenant_counts = {
        tenant: sum(record["tenant_id"] == tenant for record in records)
        for tenant in ("northstar-health", "pinebridge-care")
    }
    if tenant_counts != {"northstar-health": 34, "pinebridge-care": 10}:
        raise SystemExit(f"Conteo por tenant inesperado: {tenant_counts}")
    manifest = {
        "schema_version": 2,
        "document_count": len(records),
        "page_count": sum(record["target_pages"] for record in records),
        "tenant_counts": tenant_counts,
        "corpus_hash": hash_records(records),
        "documents": records,
    }
    write_json(ROOT / "data" / "corpus-manifest.json", manifest)
    print(
        json.dumps(
            {
                "documents": len(records),
                "pages": manifest["page_count"],
                "tenant_counts": tenant_counts,
                "corpus_hash": manifest["corpus_hash"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
