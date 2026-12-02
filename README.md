# Fujitsu Agent Lab: a two-tool enterprise agent, fully offline

Companion notebook for the webinar **"The AI Ecosystem in 2026, and How to Build On It."**

You build a small agent that triages SAP access requests from a ServiceNow queue:

* **Tool 1 `sap_lookup_user`**: a read-only connector to (simulated) SAP S/4HANA
* **Tool 2 `assess_access_request`**: a (simulated) System 1 decision model that returns a typed choice with calibrated probabilities

…wrapped in a visible **harness** (the agent loop, validation, tracing, turn limit), a **policy layer** (Type 1 vs Type 2 decisions, human approval before any SAP write), and an **evaluation** cell that replays the whole queue with assertions.

Nothing connects to a real system. No accounts, API keys or internet are needed.

## Run it

**Option A: in the browser, no login, nothing to install (recommended)**

`agent_lab_standalone.ipynb` is a single self-contained notebook: its first cells write the mock libraries, so it runs on the public JupyterLite site at try.jupyter.org (Python compiled to WebAssembly, running inside the visitor's browser).

1. Push this folder to a **public** GitHub repo.
2. Share this link (replace `USER` and `REPO`):

   ```
   https://jupyter.org/try-jupyter/notebooks/?fromURL=https://raw.githubusercontent.com/USER/REPO/main/agent_lab_standalone.ipynb
   ```

   For the full JupyterLab interface use `/try-jupyter/lab/?fromURL=...` instead of `/notebooks/`.
3. Visitors choose *Run → Run All Cells*. The first run takes a little longer while Python downloads into the browser.

Each visitor gets a private copy saved in their own browser. Nothing runs on a server, so any number of people can use it at once.

**Option B: read it on GitHub**

`agent_lab.ipynb` is saved with all outputs, so it reads well on GitHub with no setup.

**Option C: locally**

```bash
git clone <your repo url>
cd fujitsu-agent-lab
pip install jupyter        # the lab itself only uses the Python standard library
jupyter notebook agent_lab.ipynb
```

Python 3.9 or newer. `agent_lab_standalone.ipynb` also runs locally and in Colab.

## What's in the box

```
agent_lab_standalone.ipynb    single-file version for try.jupyter.org (writes its own mock_enterprise/)
agent_lab.ipynb               the lab, saved with outputs, imports mock_enterprise/ from the repo
mock_enterprise/
  data.py                     fictional SAP users, roles, SoD rules and ServiceNow tickets
  sap_connector.py            fake SAP client: read methods for the agent, write method for the harness only
  servicenow_connector.py     fake ServiceNow client: tickets, work notes, assignment
  decision_model.py           fake System 1 decision model, same request/response shape as a Decisions-style API
  llm.py                      MockPlannerLLM (scripted, offline) + optional ClaudePlanner (live)
  pretty.py                   plain-text display helpers
```

## Optional: use a real model

Set `ANTHROPIC_API_KEY` (and optionally `CLAUDE_MODEL`), `pip install anthropic`, and run the "Swap in a real model" cell. The harness and tools stay the same; only the planner changes.

## Disclaimer

All people, user IDs, roles, tickets and policies are invented for teaching. The mocks imitate the shape of real APIs but are not affiliated with or endorsed by SAP, ServiceNow, OpenAI, TypeSafe, Anthropic or Fujitsu.
