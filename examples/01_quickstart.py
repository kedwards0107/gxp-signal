"""GxP Signal — Quickstart example.

Wraps a single LLM call and produces an inspection-ready audit record.
Run with: python examples/01_quickstart.py
Requires: ANTHROPIC_API_KEY in your environment.

For the production classifier (92.7% accuracy on 1,002 validated pharma prompts),
contact kevin@gxpsignal.com or visit https://gxpsignal.com.
"""

from gxp_signal import GxPSignal
from gxp_signal.adapters import DirectAnthropicAdapter


def main() -> None:
    gxp = GxPSignal(adapter=DirectAnthropicAdapter())

    result = gxp.wrap(
        prompt=(
            "Draft Module 3.2.P.5 for our NDA submission covering "
            "drug product stability data per ICH Q1A."
        ),
    )

    print("=== Classification ===")
    print(f"Task category: {result.classification.task_category.value}")
    print(f"Risk tier:     {result.classification.risk_tier.value}")
    print(f"Confidence:    {result.classification.confidence:.0%}")
    print()
    print("=== Routing ===")
    print(f"Model used:    {result.model_used}")
    print(f"Decision:      {result.routing.routing_decision}")
    print()
    print("=== Audit Record ===")
    print(f"Record ID:     {result.audit_record_id}")
    print(f"Latency:       {result.latency_ms} ms")
    print(f"Cost (USD):    ${result.cost_usd:.6f}")


if __name__ == "__main__":
    main()
