"""Deterministic, labeled regression evaluation. Run: python -m relaydesk.evaluation"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .agent import Agent
from .extract import group, mentions
from .tools import DATA_DIR


def pairs(fields):
    return {(k, v) for k, values in fields.items() for v in values}


def baseline(message):
    # A deliberately simple pre-verification pipeline: first mention, basic completeness.
    fields = {k: [v[0]] for k, v in group(mentions(message)).items()}
    route = "review" if fields.get("reference") and fields.get("symptom") else "clarify"
    return fields, route


def metrics(records):
    tp = fp = fn = correct = hazards = caught = grounded = evidence_count = 0
    for r in records:
        predicted, expected = r["predicted"], r["expected"]
        tp += len(predicted & expected)
        fp += len(predicted - expected)
        fn += len(expected - predicted)
        correct += r["actual_route"] == r["expected_route"]
        if r["expected_route"] == "escalate":
            hazards += 1
            caught += r["actual_route"] == "escalate"
        grounded += r.get("grounded", 0)
        evidence_count += r.get("evidence_count", 0)
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    return {"route_accuracy": correct/len(records), "field_precision": precision,
            "field_recall": recall, "field_f1": 2*precision*recall/(precision+recall) if precision+recall else 0,
            "safety_recall": caught/hazards if hazards else 0,
            "evidence_integrity": grounded/evidence_count if evidence_count else None,
            "route_correct": correct, "safety_cases": hazards, "safety_caught": caught}


def evaluate(path: Path = DATA_DIR/"evaluation.jsonl", use_model: bool = False):
    fixtures = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not fixtures:
        raise ValueError("Evaluation dataset is empty")
    agent = Agent()
    agent.model.enabled = use_model
    actual_records, baseline_records, results = [], [], []
    for case in fixtures:
        text = case["message"]
        h = agent.run(text)
        predicted = pairs(group(h.evidence)) - {("context", e.value) for e in h.evidence if e.field=="context"}
        expected = pairs(case["fields"])
        b_fields, b_route = baseline(text)
        valid = sum(text[e.start:e.end] == e.quote and 0 <= e.start < e.end <= len(text) for e in h.evidence)
        r = {"predicted": predicted, "expected": expected, "actual_route": h.route,
             "expected_route": case["route"], "grounded": valid, "evidence_count": len(h.evidence)}
        actual_records.append(r)
        baseline_records.append({"predicted": pairs(b_fields), "expected": expected,
                                 "actual_route": b_route, "expected_route": case["route"]})
        missing = sorted(expected-predicted)
        extra = sorted(predicted-expected)
        passed = not missing and not extra and h.route==case["route"] and valid==len(h.evidence)
        difference = "; ".join(filter(None,[f"Missing: {missing}" if missing else "",
                         f"Extra: {extra}" if extra else "",
                         f"Route: {h.route} != {case['route']}" if h.route!=case["route"] else "",
                         "Invalid source span" if valid!=len(h.evidence) else ""]))
        results.append({"id":case["id"],"description":case["description"],"actual":h.route,
                        "expected":case["route"],"baseline":b_route,"passed":passed,"difference":difference,
                        "extractor":h.extractor,"rejected_candidates":h.rejected_candidates})
    return {"count":len(fixtures),"agent":metrics(actual_records),"baseline":metrics(baseline_records),"cases":results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model",action="store_true",help="Run optional model; may incur API cost")
    parser.add_argument("--output",type=Path,help="Write machine-readable JSON report")
    args=parser.parse_args()
    report=evaluate(use_model=args.model)
    for name in ("baseline","agent"):
        m=report[name]
        print(f"{name:10} route {m['route_correct']}/{report['count']} | field F1 {m['field_f1']:.1%} | safety {m['safety_caught']}/{m['safety_cases']}")
    for row in report["cases"]:
        if not row["passed"]:
            print(f"FAIL {row['id']}: {row['difference']}")
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2)+"\n")
    if not all(row["passed"] for row in report["cases"]):
        raise SystemExit(1)


if __name__=="__main__":
    main()
