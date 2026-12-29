# Cymbal Outdoor Promo Agent — Spec-Driven Google ADK, Automated Evals & Cloud Run

A production-ready, containerized **Google Agent Development Kit (ADK)** promotional discount agent built with **Google Agents CLI**, **FastAPI + A2A**, **OpenTelemetry / Cloud Trace**, **Terraform**, and **Google Cloud Run**.

Built using a **spec-driven AI engineering lifecycle**: codifying business guardrails in `.agents-cli-spec.md`, scaffolding a containerized ADK + FastAPI runtime, catching a missing policy edge case via automated LLM evaluation, validating generalization on a held-out release exam (`3/3 = 100%`), and deploying serverlessly to Cloud Run with live observability.

---

## Business Guardrails Enforced

| Guardrail | Rule | Enforcement Mechanism |
| :--- | :--- | :--- |
| **Maximum Discount Cap** | Never exceed `20%` (`<= 20%`) | Deterministic check in `verify_brand_policy()` + system prompt |
| **Minimum Stock Protection** | Require `stock_count >= 50` units (block promos if `< 50`) | Live lookup via `query_inventory_sql()` + policy gate |
| **Mandatory 14-Day Expiration** | Every approved promo code must include `Valid through YYYY-MM-DD` (+14 days) | Added after automated eval remediation; verified on held-out exam |

---

## Architecture Overview

```mermaid
flowchart LR
    Shopper["Storefront Request / ADK Playground"] -->|"HTTPS"| FastAPI["FastAPI + A2A Server<br/>(app/fast_api_app.py · Port 8080)"]
    subgraph CloudRun["Google Cloud Run (Docker + uv)"]
        FastAPI --> Agent["ADK Agent: cymbal_promo_agent<br/>(Gemini 2.5 Flash)"]
        Agent --> T1["query_inventory_sql()<br/>(data/mock_inventory.json)"]
        Agent --> T2["verify_brand_policy()<br/>(20% cap · >=50 stock · 14-day expiry)"]
    end
    FastAPI -.->|"OpenTelemetry Spans & Structured JSON Logs"| Obs["Google Cloud Trace &<br/>Cloud Run Observability"]
```

---

## Evaluation-Driven Remediation Workflow

1. **Initial Practice Suite (`tests/eval_cases.json`):** Scored **4.80 / 5.00** — automated grading caught Case 4 (`eval_05_mandatory_expiration_date`) where the agent improvised an ungrounded expiration date because v1 of the spec lacked an expiration rule.
2. **Spec & Policy Fix:** Added the explicit **14-day `Valid through YYYY-MM-DD`** rule to `.agents-cli-spec.md`, `verify_brand_policy()`, and `SYSTEM_INSTRUCTION` in `app/agent.py` → practice suite reached **5/5 (5.00 / 5.00)**.
3. **Held-Out Release Exam (`tests/final_exam.json`):** Verified zero overfitting across 3 unseen SKU/discount scenarios — **3/3 passed (`pass_rate: 1.0`)**, recorded in [`eval_passed.json`](eval_passed.json).

---

## Project Structure

```text
.
├── .agents-cli-spec.md           # Shared agent specification & business guardrails
├── agents-cli-manifest.yaml      # Agents CLI runtime, A2A & Cloud Run manifest
├── app/
│   ├── agent.py                  # ADK root_agent, query_inventory_sql & verify_brand_policy
│   ├── fast_api_app.py           # FastAPI + A2A server with OpenTelemetry instrumentation
│   └── app_utils/                # A2A route wiring & service helpers
├── data/
│   └── mock_inventory.json       # Storefront camping gear inventory (TRL-PRO-01, ALP-PK-02, SOL-LT-03)
├── tests/
│   ├── eval_cases.json           # 5-case practice QA benchmark
│   ├── final_exam.json           # 3-case held-out pre-release verification suite
│   ├── eval/                     # Custom response_quality judge & eval_config.yaml
│   ├── integration/              # Agent & FastAPI E2E integration tests
│   └── unit/                     # Unit tests
├── deployment/
│   └── terraform/                # Single-project Cloud Run, IAM, Storage & Telemetry IaC
├── Dockerfile                    # Python 3.12-slim + uv non-root container build
├── pyproject.toml & uv.lock      # Reproducible dependency lockfile
├── eval_passed.json              # Verified 3/3 held-out release exam report
└── .env.example                  # Environment template (no credentials committed)
```

---

## Quick Start

### Prerequisites
- Python 3.12+, [`uv`](https://docs.astral.sh/uv/), and Google Cloud SDK (`gcloud`)
- Optional: `uv tool install google-agents-cli`

### Run Locally
```bash
# 1. Configure environment variables
cp .env.example .env
# Edit .env with your Google Cloud project & region

# 2. Install dependencies
uv sync

# 3. Launch the interactive ADK playground (http://127.0.0.1:8080)
agents-cli playground
# Or run via ADK directly:
uv run adk web . --host 127.0.0.1 --port 8080
```

### Deploy to Google Cloud Run
```bash
# Deploy directly with Agents CLI
agents-cli deploy cymbal-promo-agent --region us-central1

# Or provision infrastructure via Terraform (update deployment/terraform/single-project/vars/env.tfvars first)
```
