"""
Mock "System 1" decision model.

The request and response shapes mirror the OpenAI Decisions API
(client.decisions.create(model=..., input=..., questions=[...])), which became
generally available in October 2026. TypeSafe's Jev is another model in this
class: typed outputs, calibrated probabilities, sub-second latency.

A real decision model reads the evidence, including free text in any language,
and returns a probability distribution over the answers you defined in
advance. This mock fakes that with a small, transparent scoring function so
the lab is repeatable and runs offline. Read `_score_recommended_action` to
see exactly why it answers the way it does.

Supported question types (same names as the Decisions API):
  * predicate -> answer.probability (0..1)
  * choice    -> answer.choice, answer.probabilities, answer.confidence
  * score     -> answer.score, answer.probabilities, answer.confidence
Anything the mock was not built for comes back as type "refusal", which is
exactly the case your harness must handle.
"""

import json
import math
from types import SimpleNamespace

JUSTIFICATION_SIGNALS = [
    # English
    "cover", "month-end", "month end", "close", "leave", "backup",
    # Japanese: 決算 (closing), 応援 (support/help out), 代行 (stand-in), 休暇 (leave)
    "決算", "応援", "代行", "休暇",
]


def _softmax(scores, temperature=1.0):
    exps = {k: math.exp(v / temperature) for k, v in scores.items()}
    total = sum(exps.values())
    return {k: v / total for k, v in exps.items()}


def _sigmoid(x):
    return 1 / (1 + math.exp(-x))


def _extract_evidence(model_input):
    """Accept a plain string, or a Decisions-style list of messages with input_json parts."""
    evidence, texts = {}, []
    if isinstance(model_input, str):
        texts.append(model_input)
    else:
        for message in model_input:
            content = message.get("content", [])
            if isinstance(content, str):
                texts.append(content)
                continue
            for part in content:
                if part.get("type") == "input_json":
                    evidence.update(part.get("data", {}))
                elif part.get("type") == "input_text":
                    texts.append(part.get("text", ""))
    evidence.setdefault("free_text", " ".join(texts))
    return evidence


def _features(ev):
    user = ev.get("sap_user", {})
    role = ev.get("requested_role", {})
    text = (ev.get("justification", "") + " " + ev.get("free_text", "")).lower()
    days = ev.get("duration_days") or 0
    return {
        "dept_match": user.get("department") in role.get("allowed_departments", []),
        "active": user.get("status") == "ACTIVE",
        "sod_conflict": bool(ev.get("sod_conflicts")),
        "justified": any(signal in text for signal in JUSTIFICATION_SIGNALS),
        "duration_ok": 0 < days <= role.get("max_temporary_days", 0),
        "high_risk_role": role.get("risk") == "high",
    }


def _score_recommended_action(f):
    # Hand-set weights standing in for what a trained model would learn.
    return {
        "auto_approve": 2.5 * f["dept_match"] + 1.0 * f["justified"] + 0.5 * f["duration_ok"]
        - 4.0 * f["sod_conflict"] - 3.0 * (not f["active"]),
        "route_to_approver": 1.0 + 1.0 * (not f["dept_match"]) + 0.3 * (not f["justified"])
        + 1.5 * (not f["active"]),
        "reject_sod_conflict": 5.0 * f["sod_conflict"] - 0.5,
    }


class _Decisions:
    SIMULATED_LATENCY_MS = 120

    def __init__(self, parent):
        self._parent = parent

    def create(self, model, input, questions):
        ev = _extract_evidence(input)
        f = _features(ev)
        answers = [self._answer(q, f) for q in questions]
        self._parent.calls.append(
            {"model": model, "questions": [q["name"] for q in questions],
             "latency_ms": self.SIMULATED_LATENCY_MS}
        )
        return SimpleNamespace(
            id=f"dec_mock_{len(self._parent.calls):04d}",
            model=model,
            answers=answers,
            latency_ms=self.SIMULATED_LATENCY_MS,
            features_used=f,  # a real API would not return this; the mock shows its work
        )

    def _answer(self, q, f):
        qtype, name = q.get("type"), q.get("name")

        if qtype == "choice":
            values = [c["value"] for c in q.get("choices", [])]
            scores = _score_recommended_action(f)
            if not set(values) <= set(scores):
                return SimpleNamespace(type="refusal", name=name)
            probs = _softmax({v: scores[v] for v in values})
            best = max(probs, key=probs.get)
            return SimpleNamespace(
                type="choice", name=name, choice=best,
                probabilities=[{"value": v, "probability": round(p, 3)} for v, p in probs.items()],
                confidence=round(probs[best], 3),
            )

        if qtype == "predicate":
            logit = 2.0 * f["justified"] + 1.5 * f["dept_match"] - 1.5
            return SimpleNamespace(type="predicate", name=name, probability=round(_sigmoid(logit), 3))

        if qtype == "score":
            labels = [lvl["label"] for lvl in q.get("levels", [])]
            if len(labels) != 3:
                return SimpleNamespace(type="refusal", name=name)
            raw = {
                labels[0]: 1.5 - 1.0 * f["high_risk_role"],
                labels[1]: 1.0 + 0.5 * (not f["dept_match"]),
                labels[2]: 3.0 * f["sod_conflict"] + 0.8 * f["high_risk_role"] + 0.6 * (not f["active"]),
            }
            probs = _softmax(raw)
            score = sum(i * probs[label] for i, label in enumerate(labels))
            best = max(probs, key=probs.get)
            return SimpleNamespace(
                type="score", name=name, score=round(score, 2),
                probabilities=[{"value": i, "label": l, "probability": round(probs[l], 3)}
                               for i, l in enumerate(labels)],
                confidence=round(probs[best], 3),
            )

        return SimpleNamespace(type="refusal", name=name)


class MockDecisionClient:
    """Drop-in stand-in for `OpenAI()` when you only need `.decisions.create`."""

    def __init__(self):
        self.calls = []
        self.decisions = _Decisions(self)


def answer_to_dict(answer):
    """Turn an answer object into plain JSON so it can go back to the LLM as a tool result."""
    return json.loads(json.dumps(vars(answer), default=str))
