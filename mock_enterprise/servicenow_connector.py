"""
Mock ServiceNow connector.

A real version would call the ServiceNow Table API
(GET/PATCH /api/now/table/sc_request) with an integration user, or use a
ServiceNow MCP server. This mock reads and writes the in-memory tickets in
`data.py`.
"""


class MockServiceNow:
    def __init__(self, state, instance="fujitsu-demo.service-now.example"):
        self._state = state
        self.instance = instance

    def get_ticket(self, number: str) -> dict:
        ticket = self._state["tickets"].get(number)
        if ticket is None:
            raise KeyError(f"Ticket {number} not found on {self.instance}")
        return dict(ticket, work_notes=list(ticket["work_notes"]))

    def queue(self) -> list:
        """Ticket numbers waiting in the access queue."""
        return [t["number"] for t in self._state["tickets"].values() if t["state"] == "New"]

    def add_work_note(self, number: str, note: str, author: str = "access-agent") -> None:
        self._state["tickets"][number]["work_notes"].append({"author": author, "note": note})

    def update(self, number: str, state: str = None, assignment_group: str = None) -> None:
        ticket = self._state["tickets"][number]
        if state:
            ticket["state"] = state
        if assignment_group:
            ticket["assignment_group"] = assignment_group
