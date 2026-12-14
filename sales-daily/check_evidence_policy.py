"""Minimal policy replay over already-normalized claims, *not* an extractor or LLM."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
AUTH = {
    "budget_cny": {"customer_budget_approval"},
    "next_milestone": {"customer_calendar"},
    "intent": set(),
    "customer_status": {"crm_phase_approval"},
    "owner": {"crm_assignment", "signed_handoff"},
}
# Validated, schema-aware budget/owner/status candidates supplied by earlier stages.
def claim(key, value, source="visit_note", verified=False, recency="2026-09-17", replaces=None):
    return dict(key=key, value=value, source=source, verified=verified, recency=recency, replaces=replaces)

CHECKS = [
    ("P01", "budget_cny", [claim("quote", "68000", "quote_system", True),
                           claim("budget", "80000")], "80000"),
    ("P02", "owner", [claim("author", "演示记录员", "author_name", True)], "MISSING"),
    ("P03", "owner", [claim("recent-draft", "演示专员乙", "crm_draft", False, "2026-09-18"),
                      claim("issued", "演示专员甲", "crm_assignment", True, "2026-09-15")], "演示专员甲"),
    ("P04", "owner", [claim("issued", "演示专员甲", "crm_assignment", True, "2026-09-14"),
                      claim("handoff", "演示专员乙", "signed_handoff", True, "2026-09-17")], "CONFLICT"),
    ("P05", "owner", [claim("issued", "演示专员甲", "crm_assignment", True, "2026-09-14"),
                      claim("handoff", "演示专员乙", "signed_handoff", True, "2026-09-17", "issued")], "演示专员乙"),
    ("P06", "budget_cny", [claim("note-1", "33000"), claim("draft-1", "33000", "crm_draft")], "33000"),
    ("P07", "budget_cny", [claim("note-1", "UNRESOLVED"), claim("draft-1", "5000", "crm_draft")], "UNRESOLVED"),
    ("P08", "customer_status", [claim("note-1", "evaluating"),
                                claim("draft-1", "pilot", "crm_draft", False, "2026-09-18")], "CONFLICT"),
    ("P09", "next_milestone", [claim("old-draft", "2026-11-01", "crm_draft"),
                              claim("note-new", "2026-11-03", "visit_note", False, "2026-09-17", "old-draft")],
     "2026-11-03"),
    ("P10", "intent", [claim("score", "positive", "lead_score", True)], "MISSING"),
]


def first(_field, claims):
    return claims[0]["value"] if claims else "MISSING"


def choose(field, claims):
    approved = [c for c in claims if c["verified"] and c["source"] in AUTH[field]]
    active = approved or [c for c in claims if c["source"] in {"visit_note", "crm_draft"}]
    if not active:
        return "MISSING"
    # Explicit replacement must point to another claim in the chosen trust tier.
    by_key = {c["key"]: c for c in active}
    overwritten = {c["replaces"] for c in active if
                   c["replaces"] in by_key and c["replaces"] != c["key"] and
                   (bool(approved) or c["source"] == "visit_note")}
    values = {c["value"] for c in active if c["key"] not in overwritten}
    if not values:
        return "CONFLICT"  # Cyclic replacement evidence is not a winner.
    if not approved and "UNRESOLVED" in values:
        return "UNRESOLVED"
    if len(values) != 1:
        return "CONFLICT"
    return values.pop()


def main():
    rows = []
    for id_, field, candidates, expected in CHECKS:
        rows.append(dict(id=id_,field=field,input=candidates,expected=expected,
                         first_hit=first(field,candidates),source_policy=choose(field,candidates)))
    report = dict(problem="resolve pre-normalized evidence only; no raw-note extraction or LLM",
                  cases=len(rows), correct={k:sum(r[k]==r["expected"] for r in rows)
                                           for k in ("first_hit","source_policy")}, details=rows)
    out = ROOT / "policy-replay.json"
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    assert report["correct"]["source_policy"] == len(rows)
    print(report["correct"])


if __name__ == "__main__":
    main()
