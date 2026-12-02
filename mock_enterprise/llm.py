"""
The "brain" of the agent: something that looks at the conversation so far and
proposes the next step (call a tool, or give a final answer).

Two planners share one interface, `next_step(system, messages, tools)`:

  * MockPlannerLLM  - scripted, deterministic, offline. It imitates how a
                      tool-calling LLM behaves so the lab needs no API key.
  * ClaudePlanner   - optional. Calls a real Claude model through the
                      Anthropic SDK if you set ANTHROPIC_API_KEY. The harness
                      in the notebook does not change at all.

Message format used by the harness (deliberately simple and vendor-neutral):
  {"role": "user", "content": "..."}
  {"role": "assistant", "content": "...", "tool_calls": [{"id", "name", "arguments"}]}
  {"role": "tool", "tool_call_id": "...", "name": "...", "content": "<json string>"}
"""

import json
import os
import re
import time
from dataclasses import dataclass, field


@dataclass
class PlannerStep:
    text: str = ""                                  # final answer or commentary
    tool_calls: list = field(default_factory=list)  # [{"id", "name", "arguments"}]
    thought: str = ""                               # short reasoning summary for the trace
    latency_ms: int = 0


# ---------------------------------------------------------------------------
# Offline planner
# ---------------------------------------------------------------------------
class MockPlannerLLM:
    """A scripted stand-in for a tool-calling LLM.

    It is honest about being a script: the branching below is what a real model
    would decide on its own from the tool descriptions and the ticket text.
    """

    SIMULATED_LATENCY_MS = 1400
    name = "mock-planner (scripted, offline)"

    def __init__(self):
        self._counter = 0

    def next_step(self, system, messages, tools):
        ticket = messages[0]["content"]
        results = {m["name"]: json.loads(m["content"]) for m in messages if m["role"] == "tool"}
        available = {t["name"] for t in tools}

        # Step 1: we know nothing about the user yet -> look them up in SAP.
        if "sap_lookup_user" not in results:
            user_id = self._find_user_id(ticket)
            if not user_id or "sap_lookup_user" not in available:
                return self._final(
                    "I could not find an SAP user ID in this request. "
                    "Recommend: send to human review and ask the requester for the user ID."
                )
            return self._call(
                "sap_lookup_user", {"user_id": user_id},
                thought=f"The request is for {user_id}. Before judging it I need their SAP profile.",
            )

        profile = results["sap_lookup_user"]
        if "error" in profile:
            return self._final(f"SAP lookup failed ({profile['error']}). Recommend: human review.")

        # Step 2: we have the profile -> ask the decision model for a judgment.
        if "assess_access_request" not in results:
            role = self._find_role(ticket)
            days = self._find_days(ticket)
            return self._call(
                "assess_access_request",
                {"user_id": profile["user_id"], "role": role,
                 "duration_days": days, "justification": self._description(ticket)},
                thought=(f"{profile['full_name']} is in {profile['department']} and holds "
                         f"{', '.join(profile['roles'])}. Asking the decision model whether "
                         f"{role} for {days} days fits policy."),
            )

        # Step 3: we have the decision -> write the recommendation for the human.
        d = results["assess_access_request"]
        if "error" in d:
            return self._final(f"Assessment failed ({d['error']}). Recommend: human review.")
        action = d["recommended_action"]
        conflicts = "; ".join(c["rule_id"] + " " + c["risk"] for c in d["sod_conflicts"]) or "none"
        summary = (
            f"Recommendation: {action['choice']} (confidence {action['confidence']:.2f}). "
            f"User {profile['user_id']} ({profile['full_name']}, {profile['department']}, "
            f"status {profile['status']}) requests {d['role']} for {d['duration_days']} days. "
            f"Current roles: {', '.join(profile['roles'])}. SoD conflicts: {conflicts}. "
            f"Risk level score: {d['risk_level']['score']} of 2. "
            f"Justification supports request: p={d['justification_supports_request']['probability']:.2f}."
        )
        return self._final(summary, thought="I have the evidence and a typed decision. Drafting the work note.")

    # ---------------------------------------------------------------- helpers
    def _call(self, name, args, thought):
        self._counter += 1
        return PlannerStep(
            tool_calls=[{"id": f"call_{self._counter:03d}", "name": name, "arguments": args}],
            thought=thought, latency_ms=self.SIMULATED_LATENCY_MS,
        )

    def _final(self, text, thought="Done."):
        return PlannerStep(text=text, thought=thought, latency_ms=self.SIMULATED_LATENCY_MS)

    @staticmethod
    def _description(ticket):
        match = re.search(r'"description":\s*"(.*?)"', ticket, re.S)
        return match.group(1) if match else ticket

    @staticmethod
    def _find_user_id(ticket):
        # Look for an ID in ASCII or full-width (Japanese) parentheses: (KTANAKA) / （HSATO）
        match = re.search(r"[（(]([A-Z][A-Z0-9]{3,11})[）)]", ticket)
        return match.group(1) if match else None

    @staticmethod
    def _find_role(ticket):
        match = re.search(r"\bZ_[A-Z_]+\b", ticket)
        return match.group(0) if match else None

    @staticmethod
    def _find_days(ticket):
        days = re.search(r"(\d+)\s*(?:days?|日)", ticket)
        if days:
            return int(days.group(1))
        weeks = re.search(r"(\d+)\s*(?:weeks?|週間)", ticket)
        return int(weeks.group(1)) * 7 if weeks else 0


# ---------------------------------------------------------------------------
# Optional: a real model. Same interface, so the notebook's harness is unchanged.
# ---------------------------------------------------------------------------
class ClaudePlanner:
    """Uses the Anthropic Messages API with tool use. Needs `pip install anthropic`
    and ANTHROPIC_API_KEY. Set CLAUDE_MODEL to choose a model."""

    def __init__(self, model=None, max_tokens=1024, client=None):
        if client is None:
            import anthropic  # imported lazily so the offline lab has no dependency
            client = anthropic.Anthropic()
        self.client = client
        self.model = model or os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
        self.max_tokens = max_tokens
        self.name = f"{self.model} (live)"

    def next_step(self, system, messages, tools):
        api_tools = [
            {"name": t["name"], "description": t["description"], "input_schema": t["parameters"]}
            for t in tools
        ]
        started = time.time()
        response = self.client.messages.create(
            model=self.model, max_tokens=self.max_tokens, system=system,
            tools=api_tools, messages=self._to_anthropic(messages),
        )
        text = "".join(b.text for b in response.content if b.type == "text")
        calls = [
            {"id": b.id, "name": b.name, "arguments": b.input}
            for b in response.content if b.type == "tool_use"
        ]
        return PlannerStep(
            text=text, tool_calls=calls,
            thought=text if calls else "", latency_ms=int((time.time() - started) * 1000),
        )

    @staticmethod
    def _to_anthropic(messages):
        out = []
        for m in messages:
            if m["role"] == "user":
                out.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                blocks = [{"type": "text", "text": m["content"]}] if m.get("content") else []
                blocks += [
                    {"type": "tool_use", "id": c["id"], "name": c["name"], "input": c["arguments"]}
                    for c in m.get("tool_calls", [])
                ]
                out.append({"role": "assistant", "content": blocks})
            elif m["role"] == "tool":
                block = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}
                previous = out[-1] if out else None
                if (previous and previous["role"] == "user" and isinstance(previous["content"], list)
                        and previous["content"] and previous["content"][0].get("type") == "tool_result"):
                    previous["content"].append(block)  # parallel tool results share one user turn
                else:
                    out.append({"role": "user", "content": [block]})
        return out
