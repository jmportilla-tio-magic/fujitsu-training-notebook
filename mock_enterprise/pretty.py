"""Small plain-text display helpers. Plain text renders the same in Jupyter, Colab and on GitHub."""

import json
import textwrap

WIDTH = 92


def banner(title):
    print("=" * WIDTH)
    print(f" {title}")
    print("=" * WIDTH)


def show(title, obj):
    """Print a dict/list as indented JSON under a heading."""
    print(f"--- {title} " + "-" * max(0, WIDTH - len(title) - 5))
    if isinstance(obj, (dict, list)):
        print(json.dumps(obj, indent=2, ensure_ascii=False, default=str))
    else:
        print(textwrap.fill(str(obj), WIDTH))
    print()


def show_decision(decision):
    """Pretty-print a Decisions-style response."""
    print(f"decision id: {decision.id}   model: {decision.model}   latency: {decision.latency_ms} ms\n")
    for a in decision.answers:
        if a.type == "refusal":
            print(f"  [{a.name}] REFUSED")
        elif a.type == "choice":
            print(f"  [{a.name}] choice = {a.choice}   (confidence {a.confidence})")
            for p in a.probabilities:
                bar = "#" * int(p["probability"] * 40)
                print(f"      {p['value']:<22} {p['probability']:>5.3f}  {bar}")
        elif a.type == "predicate":
            print(f"  [{a.name}] probability = {a.probability}")
        elif a.type == "score":
            print(f"  [{a.name}] score = {a.score} on 0..{len(a.probabilities) - 1}   (confidence {a.confidence})")
            for p in a.probabilities:
                bar = "#" * int(p["probability"] * 40)
                print(f"      {p['label']:<22} {p['probability']:>5.3f}  {bar}")
        print()


def print_trace(trace):
    """Print the harness trace: one line per event, latency on the right."""
    total = 0
    print(f"{'step':<5}{'actor':<16}{'event':<58}{'ms':>8}")
    print("-" * WIDTH)
    for i, e in enumerate(trace, 1):
        total += e.get("latency_ms", 0)
        summary = e["summary"]
        lines = textwrap.wrap(summary, 56) or [""]
        print(f"{i:<5}{e['actor']:<16}{lines[0]:<58}{e.get('latency_ms', 0):>8}")
        for extra in lines[1:]:
            print(f"{'':<21}{extra}")
    print("-" * WIDTH)
    print(f"{'':<21}{'total simulated time':<58}{total:>8}")
