"""
Mock SAP connector.

In a real deployment this file would wrap an SAP API, for example the
S/4HANA OData user and role services, the SAP Cloud SDK, or an MCP server that
an SAP engineer published for the team. Here it reads the in-memory fixtures in
`data.py` so the lab runs anywhere with no SAP tenant and no credentials.

Two things to notice:
  * Read methods and write methods are separate. The agent is only ever given
    the read method as a tool. Writes are performed by the harness, after
    policy or a human approves them.
  * Every call is recorded in an audit list, the way a real connector would
    log to your SIEM.
"""

from datetime import date, timedelta


class SAPError(Exception):
    """Raised for errors a real SAP API would also return (unknown user, etc.)."""


class MockSAPClient:
    # Simulated network + backend time, so the trace can show realistic latency
    # without actually sleeping.
    SIMULATED_LATENCY_MS = {"get_user": 180, "get_role": 90, "assign_role": 420}

    def __init__(self, state, system_id="S4H-PRD-100"):
        self._state = state
        self.system_id = system_id
        self.audit_log = []

    # ---------------------------------------------------------------- reads
    def get_user(self, user_id: str) -> dict:
        """Return the user master record (like SU01). Read-only."""
        user_id = (user_id or "").strip().upper()
        self._audit("get_user", user_id)
        user = self._state["sap_users"].get(user_id)
        if user is None:
            raise SAPError(f"User {user_id!r} not found in {self.system_id}")
        return dict(user, roles=list(user["roles"]), source_system=self.system_id)

    def get_role(self, role: str) -> dict:
        """Return role catalog metadata. Read-only."""
        role = (role or "").strip().upper()
        self._audit("get_role", role)
        meta = self._state["sap_roles"].get(role)
        if meta is None:
            raise SAPError(f"Role {role!r} not found in {self.system_id}")
        return dict(meta, role=role)

    def get_sod_rules(self) -> list:
        """Return segregation-of-duties rules (like SAP GRC Access Control)."""
        self._audit("get_sod_rules", "*")
        return [dict(rule) for rule in self._state["sod_rules"]]

    # --------------------------------------------------------------- writes
    def assign_role(self, user_id: str, role: str, days: int, approved_by: str) -> dict:
        """Assign a time-boxed role. Requires an approver; the agent never calls this."""
        if not approved_by:
            raise SAPError("assign_role refused: no approver recorded")
        user = self._state["sap_users"][user_id]
        valid_to = (date(2026, 12, 1) + timedelta(days=days)).isoformat()
        if role not in user["roles"]:
            user["roles"].append(role)
        change = {
            "system": self.system_id,
            "user_id": user_id,
            "role": role,
            "valid_to": valid_to,
            "approved_by": approved_by,
        }
        self._state["sap_change_log"].append(change)
        self._audit("assign_role", f"{user_id}:{role}")
        return change

    # -------------------------------------------------------------- helpers
    def _audit(self, operation, target):
        self.audit_log.append(
            {
                "operation": operation,
                "target": target,
                "latency_ms": self.SIMULATED_LATENCY_MS.get(operation, 50),
            }
        )
