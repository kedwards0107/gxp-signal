"""GxP Signal — Audit export example.

Generates several audit records, then exports them to CSV and JSON
in formats suitable for inspection review.

Run with: python examples/03_audit_export.py
Requires: ANTHROPIC_API_KEY in your environment.

For the production classifier (92.7% accuracy on 1,002 validated pharma prompts),
contact kevin@gxpsignal.com or visit https://gxpsignal.com.
"""

from pathlib import Path

from gxp_signal import GxPSignal
from gxp_signal.adapters import DirectAnthropicAdapter
from gxp_signal.export import csv_export, json_export


PROMPTS = [
    "Draft Module 3.2.P.5 stability summary for our NDA submission.",
    "Summarize the latest Cochrane review of biologic therapies in rheumatoid arthritis.",
    "Process the incoming ICSR and assess reporting criteria for serious adverse reactions.",
    "Send meeting minutes from today's CMC team standup to all attendees.",
    "Calculate the hazard ratio for our Phase III oncology trial primary endpoint.",
]


def main() -> None:
    out_dir = Path("audit_exports")
    out_dir.mkdir(exist_ok=True)

    gxp = GxPSignal(
        adapter=DirectAnthropicAdapter(),
        user_id="example_user",
    )

    print("Generating audit records...")
    for i, prompt in enumerate(PROMPTS, 1):
        result = gxp.wrap(prompt=prompt)
        print(
            f"  [{i}] {result.classification.task_category.value:>20}  "
            f"({result.classification.risk_tier.value})"
        )

    records = gxp.audit.query(limit=100)
    print(f"\nRetrieved {len(records)} records from the audit database.")

    csv_path = out_dir / "audit_records.csv"
    csv_export.export_records(records, str(csv_path))
    print(f"CSV export:   {csv_path}")

    json_path = out_dir / "audit_records.json"
    json_export.export_records(records, str(json_path))
    print(f"JSON export:  {json_path}")

    print(
        "\nThese exports are formatted for QA review and inspection submission. "
        "For inspection-ready PDF reports with structured layout and "
        "executive summaries, see the commercial distribution at "
        "https://gxpsignal.com."
    )


if __name__ == "__main__":
    main()
