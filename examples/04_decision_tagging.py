"""GxP Signal — Decision tagging example.

Demonstrates the decision_tags feature for retrospective decision search.
Useful when leadership asks "where did we discuss this indication?" or
"which AI interactions contributed to this regulatory decision?".

Run with: python examples/04_decision_tagging.py
Requires: ANTHROPIC_API_KEY in your environment.

For the production classifier (92.7% accuracy on 1,002 validated pharma prompts),
contact kevin@gxpsignal.com or visit https://gxpsignal.com.
"""

from gxp_signal import GxPSignal
from gxp_signal.adapters import DirectAnthropicAdapter


def main() -> None:
    gxp = GxPSignal(adapter=DirectAnthropicAdapter())

    print("Generating tagged AI interactions...\n")

    gxp.wrap(
        prompt="Analyze the Phase III primary endpoint data and discuss extrapolation to pediatric populations.",
        decision_tags=["pediatric_indication", "module_2.5"],
    )

    gxp.wrap(
        prompt="Review the safety database for pediatric subpopulation analysis.",
        decision_tags=["pediatric_indication", "safety_review"],
    )

    gxp.wrap(
        prompt="Draft the CMC stability section for the new strength.",
        decision_tags=["new_strength_filing"],
    )

    print("Searching audit log for all interactions tagged 'pediatric_indication'...")
    print("(Answers the question: 'where did we discuss the pediatric indication?')")
    print()

    matches = gxp.audit.search(decision_tag="pediatric_indication", limit=50)

    for record in matches:
        print(f"  {record.created_at.isoformat()}  [{record.task_category}]  "
              f"prompt_hash: {record.prompt_hash[:12]}...")

    print(
        f"\nFound {len(matches)} interactions tagged with 'pediatric_indication'. "
        "The audit trail becomes a searchable decision log."
    )

    print(
        "\nFor claim-level provenance — where every AI-assisted passage carries "
        "its complete evidence chain — see the upcoming feature roadmap at "
        "https://gxpsignal.com."
    )


if __name__ == "__main__":
    main()
