"""
Fictional fixture data for the lab.

Everything here is invented: the people, the user IDs, the SAP roles, the
tickets and the segregation-of-duties rules. Nothing connects to a real
system. Call `fresh_state()` to get a clean copy so every notebook run starts
from the same place.
"""

import copy

# --------------------------------------------------------------------------
# SAP S/4HANA (simulated): user master records
# Loosely modeled on what transaction SU01 shows an SAP security engineer.
# --------------------------------------------------------------------------
SAP_USERS = {
    "KTANAKA": {
        "user_id": "KTANAKA",
        "full_name": "Kenji Tanaka",
        "department": "Finance - Accounts Payable",
        "cost_center": "FI-AP-100",
        "manager": "LMORGAN",
        "status": "ACTIVE",
        "license_type": "Professional",
        "country": "JP",
        "last_login": "2026-11-27",
        "roles": ["Z_AP_INVOICE_DISPLAY", "Z_FI_REPORTING"],
    },
    "YSUZUKI": {
        "user_id": "YSUZUKI",
        "full_name": "Yuki Suzuki",
        "department": "Finance - Procurement",
        "cost_center": "FI-PR-210",
        "manager": "LMORGAN",
        "status": "ACTIVE",
        "license_type": "Professional",
        "country": "JP",
        "last_login": "2026-11-28",
        "roles": ["Z_AP_VENDOR_MAINTAIN", "Z_MM_PO_CREATE"],
    },
    "HSATO": {
        "user_id": "HSATO",
        "full_name": "Hiroshi Sato",
        "department": "Sales - Osaka",
        "cost_center": "SD-OS-330",
        "manager": "TKIMURA",
        "status": "ACTIVE",
        "license_type": "Functional",
        "country": "JP",
        "last_login": "2026-11-26",
        "roles": ["Z_SD_ORDER_CREATE"],
    },
    "DWALKER": {
        "user_id": "DWALKER",
        "full_name": "Dana Walker",
        "department": "Finance - Accounts Payable",
        "cost_center": "FI-AP-100",
        "manager": "LMORGAN",
        "status": "LOCKED",
        "license_type": "Professional",
        "country": "GB",
        "last_login": "2026-08-14",
        "roles": ["Z_AP_INVOICE_DISPLAY"],
    },
}

# --------------------------------------------------------------------------
# SAP role catalog (simulated). Owner = the business person who approves.
# --------------------------------------------------------------------------
SAP_ROLES = {
    "Z_AP_INVOICE_POST": {
        "description": "Post and park vendor invoices (MIRO / FB60)",
        "allowed_departments": ["Finance - Accounts Payable"],
        "risk": "high",
        "max_temporary_days": 30,
        "role_owner": "LMORGAN",
    },
    "Z_AP_INVOICE_DISPLAY": {
        "description": "Display vendor invoices",
        "allowed_departments": ["Finance - Accounts Payable", "Finance - Procurement"],
        "risk": "low",
        "max_temporary_days": 365,
        "role_owner": "LMORGAN",
    },
    "Z_AP_VENDOR_MAINTAIN": {
        "description": "Create and change vendor master data",
        "allowed_departments": ["Finance - Procurement"],
        "risk": "high",
        "max_temporary_days": 30,
        "role_owner": "LMORGAN",
    },
    "Z_MM_PO_CREATE": {
        "description": "Create purchase orders",
        "allowed_departments": ["Finance - Procurement"],
        "risk": "medium",
        "max_temporary_days": 90,
        "role_owner": "LMORGAN",
    },
    "Z_SD_ORDER_CREATE": {
        "description": "Create sales orders",
        "allowed_departments": ["Sales - Osaka", "Sales - Tokyo"],
        "risk": "medium",
        "max_temporary_days": 90,
        "role_owner": "TKIMURA",
    },
    "Z_FI_REPORTING": {
        "description": "Run standard finance reports",
        "allowed_departments": ["Finance - Accounts Payable", "Finance - Procurement"],
        "risk": "low",
        "max_temporary_days": 365,
        "role_owner": "LMORGAN",
    },
}

# --------------------------------------------------------------------------
# Segregation of Duties (SoD) rules, the kind SAP GRC Access Control checks.
# Holding BOTH roles in a pair is a conflict.
# --------------------------------------------------------------------------
SOD_RULES = [
    {
        "rule_id": "SOD-AP-01",
        "roles": ["Z_AP_VENDOR_MAINTAIN", "Z_AP_INVOICE_POST"],
        "risk": "Create a vendor and post invoices to it: payment fraud risk",
    },
    {
        "rule_id": "SOD-MM-04",
        "roles": ["Z_MM_PO_CREATE", "Z_MM_GOODS_RECEIPT"],
        "risk": "Order goods and confirm their receipt: inventory fraud risk",
    },
]

# --------------------------------------------------------------------------
# ServiceNow (simulated): service catalog requests waiting in the queue
# --------------------------------------------------------------------------
TICKETS = {
    "REQ0012047": {
        "number": "REQ0012047",
        "short_description": "SAP role request: invoice posting cover",
        "description": (
            "Hi team, Maria is on leave over month-end close. Please grant "
            "Kenji Tanaka (KTANAKA) the SAP role Z_AP_INVOICE_POST for 14 days "
            "so he can cover invoice posting. Thanks, Laura Morgan (AP Manager)"
        ),
        "requested_by": "LMORGAN",
        "language": "en",
        "state": "New",
        "assignment_group": "Service Desk - Access",
        "work_notes": [],
    },
    "REQ0012051": {
        "number": "REQ0012051",
        "short_description": "Add invoice posting to my SAP user",
        "description": (
            "Please add Z_AP_INVOICE_POST to my user (YSUZUKI). I am onboarding "
            "12 new suppliers this week and want to post their first invoices "
            "myself to save time. 30 days should be enough."
        ),
        "requested_by": "YSUZUKI",
        "language": "en",
        "state": "New",
        "assignment_group": "Service Desk - Access",
        "work_notes": [],
    },
    "REQ0012058": {
        "number": "REQ0012058",
        "short_description": "SAPロール付与依頼（月末決算応援）",
        "description": (
            "月末決算の応援のため、佐藤浩さん（HSATO）にSAPロール "
            "Z_AP_INVOICE_POST を2週間付与してください。よろしくお願いします。"
            "（営業部 木村）"
        ),
        "requested_by": "TKIMURA",
        "language": "ja",
        "state": "New",
        "assignment_group": "Service Desk - Access",
        "work_notes": [],
    },
    "REQ0012060": {
        "number": "REQ0012060",
        "short_description": "Read-only invoice access for supplier questions",
        "description": (
            "Please give Yuki Suzuki (YSUZUKI) read-only Z_AP_INVOICE_DISPLAY for "
            "30 days to cover supplier questions during month-end close. Laura Morgan"
        ),
        "requested_by": "LMORGAN",
        "language": "en",
        "state": "New",
        "assignment_group": "Service Desk - Access",
        "work_notes": [],
    },
}


def fresh_state():
    """Return deep copies of every fixture so a run can never leak into the next."""
    return {
        "sap_users": copy.deepcopy(SAP_USERS),
        "sap_roles": copy.deepcopy(SAP_ROLES),
        "sod_rules": copy.deepcopy(SOD_RULES),
        "tickets": copy.deepcopy(TICKETS),
        "sap_change_log": [],
    }
