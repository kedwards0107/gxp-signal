"""GxP Signal — Regulatory writing pipeline example.

Demonstrates the full pipeline on a CMC drafting task:
classify -> scan -> route -> call LLM -> validate quality -> audit.

Run with: python examples/02_regulatory_writing.py
Requires: ANTHROPIC_API_KEY in your environment.

For the production classifier (92.7% accuracy on 1,002 validated pharma prompts),
contact kevin@gxpsignal.com or visit https://gxpsignal.com.
"""

from gxp_signal import GxPSignal
from gxp_signal.adapters import DirectAnthropicAdapter


def main() -> None:
    gxp = GxPSignal(
        adapter=DirectAnthropicAdapter(),
        user_id="cmc_writer_01",
    )

    prompt = (
        "Draft the stability summary for Module 3.2.P.8.1 of our NDA. "
        "The product is a film-coated tablet, 50 mg strength. Long-term "
        "stability has been conducted at 25C/60% RH for 24 months and "
        "accelerated at 40C/75% RH for 6 months per ICH Q1A. Discuss "
        "the proposed shelf life of 24 months and storage conditions."
    )

    result = gxp.wrap(prompt=prompt)

    print("=" * 60)
    print("CLASSIFICATION")
    print("=" * 60)
    print(f"Category:     {result.classification.task_category.value}")
    print(f"Sub-task:     {result.classification.task_subtask}")
    print(f"Risk tier:    {result.classification.risk_tier.value}")
    print(f"Confidence:   {result.classification.confidence:.0%}")

    print()
    print("=" * 60)
    print("ROUTING DECISION")
    print("=" * 60)
    print(f"Model:        {result.model_used}")
    print(f"Decision:     {result.routing.routing_decision}")
    print(f"Rationale:    {result.routing.routing_rationale}")

    print()
    print("=" * 60)
    print("QUALITY VALIDATION")
    print("=" * 60)
    if result.quality is not None:
        print(f"Overall:      {'PASS' if result.quality_passed else 'FAIL'}")
        print(f"Score:        {result.quality_score:.2f}")
        for check in result.quality.checks:
            status = "PASS" if check.passed else "FAIL"
            print(f"  [{status}] {check.check_name} ({check.score:.2f})")
            for finding in check.findings:
                print(f"      - {finding.severity}: {finding.message}")
    else:
        print("Quality validation not run (Non-GxP task).")

    print()
    print("=" * 60)
    print("AUDIT RECORD")
    print("=" * 60)
    print(f"Record ID:    {result.audit_record_id}")
    print(f"Suggested log: {result.suggested_log_level}")
    print(f"Latency:      {result.latency_ms} ms")
    print(f"Cost (USD):   ${result.cost_usd:.6f}")
    print(f"Fallback:     {result.is_fallback}")


if __name__ == "__main__":
    main()
