# GxP Signal

> The pharma intelligence layer for AI. Classify pharma AI tasks by regulatory risk, validate outputs against ICH and MedDRA standards, generate 21 CFR Part 11 audit trails, and trace every claim back to its source evidence.

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Website](https://img.shields.io/badge/website-gxpsignal.com-1A5C48.svg)](https://gxpsignal.com)

---

## Why GxP Signal

Pharma teams are deploying AI across regulatory writing, clinical data analysis, pharmacovigilance, and medical information. Generic AI gateways do not understand the difference between an NDA submission and an internal meeting summary. Inspectors do.

GxP Signal is the compliance and intelligence layer between your application and your LLM. It runs in front of Portkey, Bifrost, LiteLLM — or directly with the Anthropic and OpenAI APIs. No rip-and-replace.

## Quickstart

```bash
pip install gxp-signal
```

```python
from gxp_signal import GxPSignal
from gxp_signal.adapters import DirectAnthropicAdapter

gxp = GxPSignal(adapter=DirectAnthropicAdapter())

result = gxp.wrap(
    prompt="Draft Module 3.2.P.5 for our NDA submission covering "
           "stability data per ICH Q1A.",
)

print(f"Task category: {result.classification.task_category.value}")
print(f"Risk tier:     {result.classification.risk_tier.value}")
print(f"Audit ID:      {result.audit_record_id}")
```

Output:

```
Task category: REG_WRITING
Risk tier:     GXP_CRITICAL
Audit ID:      e2c5a8b1-9f4d-4e7a-b2d1-3f8a9c6e1b25
```

Every call produces an immutable audit record with the model used, prompt and response hashes, classification, risk tier, quality validation results, and routing rationale.

## What This Repo Includes

- **Pharma task classifier** — categorizes AI requests across 7 task categories and assigns one of 3 regulatory risk tiers
- **Append-only audit engine** — SQLite and PostgreSQL with database-level UPDATE/DELETE triggers for 21 CFR Part 11 compliance
- **Domain quality validators** — ICH guideline compliance, MedDRA terminology, CTD structure, claims screening, citation verification
- **Risk-stratified routing** — recommends the right model tier per task; enforces quality floors for GxP-Critical work
- **Security scanning** — prompt injection detection, PII/PHI scanning on input and output
- **Pipeline orchestration** — full classify → scan → route → call → validate → audit chain in a single `wrap()` call
- **Direct API adapters** — Anthropic and OpenAI; works alongside any AI gateway
- **CSV and JSON exports** — audit records exportable in formats QA teams can review

## Architecture

```
Your Application
       │
       ▼
GxP Signal SDK ────► Audit DB (append-only)
       │
       ▼
Your LLM (direct API or gateway)
       │
       ▼
Validated response back to your application
```

Runs entirely in your infrastructure. Prompt and response content never leaves your environment — only SHA-256 hashes are stored in the audit record.

## What's Not in This Repo

The classification taxonomy in this repository is a **reference implementation** covering common pharma task patterns at approximately 30% accuracy. The production taxonomy achieves **92.7% accuracy on 1,002 validated pharma prompts** across 7 task categories and 33 sub-tasks.

The production taxonomy, full ICH/MedDRA/CTD reference data, claim-level provenance, inspection-ready PDF report templates, and the operations dashboard are part of the commercial distribution.

**Contact for production access:** [kevin@gxpsignal.com](mailto:kevin@gxpsignal.com) | [gxpsignal.com](https://gxpsignal.com)

## Compliance Mapping

| Requirement | How GxP Signal Addresses It |
|-------------|------------------------------|
| 21 CFR Part 11 §11.10(e) | Append-only audit records with database-level UPDATE/DELETE triggers |
| 21 CFR Part 11 §11.10(h) | SHA-256 hashing of prompt and response for integrity verification |
| EU GMP Annex 11 Clause 9 | Structured audit trail with timestamps, operator identity, and complete change history |
| EU AI Act Article 12 | Logging proportionate to risk tier; full generation provenance per interaction |
| EU AI Act Article 13 | Surfaces classification, risk tier, and quality findings to the end user |
| EU AI Act Article 14 | Reviewer chain captured in audit; human oversight enforced at GxP-Critical |
| ICH Q9(R1) | Risk-tiered classification with fail-closed defaults for ambiguous content |
| ALCOA+ | Attributable, contemporaneous, original, accurate, complete, consistent, enduring |

## Examples

See [examples/](examples/) for complete working scripts:

- [`01_quickstart.py`](examples/01_quickstart.py) — Install and run your first audit record
- [`02_regulatory_writing.py`](examples/02_regulatory_writing.py) — Full pipeline on a CMC drafting prompt
- [`03_audit_export.py`](examples/03_audit_export.py) — Generate CSV and JSON inspection exports
- [`04_decision_tagging.py`](examples/04_decision_tagging.py) — Tag interactions for retrospective decision search

## Installation

```bash
pip install gxp-signal
```

For development with all optional dependencies:

```bash
pip install gxp-signal[all]
```

Optional extras:

| Extra | What It Adds |
|-------|--------------|
| `anthropic` | Direct Anthropic adapter |
| `openai` | Direct OpenAI adapter |
| `postgres` | PostgreSQL audit database (default is SQLite) |
| `dev` | Test, lint, and type-check tooling |
| `all` | Everything above |

## Configuration

Configuration is loaded from `gxp_signal.yaml` in your working directory or via the `GXP_SIGNAL_CONFIG` environment variable. See [examples/](examples/) for typical configurations.

```yaml
quality:
  spot_check_sample_rate: 0.02

routing:
  gxp_critical:
    model: claude-opus-4-6
    quality_floor: enforced
  gxp_adjacent:
    model: claude-sonnet-4-6
    fallback_to_premium_on_failure: true
  non_gxp:
    model: claude-haiku-4-5
```

## Production Use

The included reference taxonomy is suitable for evaluation and proof-of-concept work. For production deployment in regulated workflows, you need:

- The production classification taxonomy (92.7% accuracy on 1,002 validated pharma prompts)
- Full ICH guideline index (50+ guidelines), MedDRA terminology (40+ preferred terms across 26 SOCs), and CTD module hierarchy
- Inspection-ready PDF report templates
- Claim-level provenance (in development)
- Onboarding support and SOP integration

**Contact: [kevin@gxpsignal.com](mailto:kevin@gxpsignal.com) | [gxpsignal.com](https://gxpsignal.com)**

## Development

```bash
git clone https://github.com/kedwards0107/GxP_Signal.git
cd GxP_Signal
pip install -e ".[dev]"
python -m pytest tests/
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Issue reports and reproducible test cases are welcome. Feature pull requests against the open-source components are accepted on a case-by-case basis — please open an issue to discuss before submitting.

## Security

For security disclosures, see [SECURITY.md](SECURITY.md). Do not file security issues in the public issue tracker.

## License

[Apache 2.0](LICENSE) for the components in this repository. See [NOTICE](NOTICE) for the explicit boundary between the open-source and commercial components.

## About

GxP Signal is built by Kevin C. Edwards, a pharmaceutical scientist with 20+ years of experience in pharma manufacturing, product development, and risk management. Former Associate Director of Risk Management & Innovation at Merck.

[gxpsignal.com](https://gxpsignal.com) | [LinkedIn](https://linkedin.com/in/kevin-c-edwards) | [kevin@gxpsignal.com](mailto:kevin@gxpsignal.com)
