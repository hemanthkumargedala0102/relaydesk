"""Five-stage agent: extract -> ground -> lookup -> route -> draft."""
from __future__ import annotations

from .domain import Check, Handoff
from .extract import HAZARDS, ground, group, mentions, merge
from .model import ModelUnavailable, StructuredModel
from .tools import ClientTools


class Agent:
    def __init__(self, tools=None, model=None):
        self.tools = tools or ClientTools()
        self.model = model or StructuredModel()

    def run(self, text: str) -> Handoff:
        rules = mentions(text)
        rejected = 0
        trace = ["Extracted source spans"]
        mode = "rules"
        model_evidence = []
        if self.model.enabled:
            try:
                model_evidence, rejected = ground(text, self.model.extract(text), rules)
                mode = "model+rules"
                trace.append(f"Validated {len(model_evidence)} model candidates; rejected {rejected}")
            except ModelUnavailable:
                mode = "rules_fallback"
                trace.append("Model unavailable; used independent rule extractor")
        evidence = merge(rules, model_evidence)
        grouped = group(evidence)
        # Conflicts are surfaced; never silently select an ambiguous reference or site.
        fields = {field: ", ".join(values) for field, values in grouped.items()}
        refs = grouped.get("reference", [])
        sites = grouped.get("site", [])
        symptoms = grouped.get("symptom", [])
        checks: list[Check] = []
        policies: list[str] = []
        order = None

        def check(code, level, message, policy=None):
            checks.append(Check(code=code, level=level, message=message))
            if policy:
                policies.append(policy)

        hazard = bool(HAZARDS.intersection(symptoms))
        if hazard:
            check("hazard", "fail", "Reported safety hazard; duty-team escalation required.", "P01")
        else:
            check("hazard", "pass", "No configured positive hazard phrase found.")

        if len(refs) != 1:
            check("reference", "fail", "No service reference supplied." if not refs else
                  "Multiple service references supplied; confirm the correct one.", "P02")
        else:
            order = self.tools.lookup_order(refs[0])
            trace.append("lookup_order: " + ("match found" if order else "no match"))
            if not order:
                check("reference", "fail", "Reference is not in the service register.", "P02")
            else:
                check("reference", "pass", "Reference matches the service register.")
                if order.status == "completed":
                    check("closed", "warn", "Reference is completed; confirm if this is a new issue.", "P05")

        if len(sites) > 1:
            check("site", "fail", "Multiple reported sites; confirm location.", "P02")
        elif order and sites and sites[0] != order.site:
            check("site", "fail", "Reported site differs from the registered site.", "P02")
        elif order and sites:
            check("site", "pass", "Reported site matches the registered site.")
        elif not sites:
            check("site", "warn", "Site is not explicitly stated; verify if needed.")
        else:
            check("site", "warn", "Reported site cannot be checked without a matching reference.")

        if not symptoms:
            check("symptom", "fail", "No recognised actionable symptom; ask for details.", "P03")
        else:
            check("symptom", "pass", "Symptom has an exact source quote.")
        if len(grouped.get("window", [])) > 1:
            check("window", "fail", "Conflicting requested windows; confirm availability.", "P02")
        elif grouped.get("window"):
            check("window", "pass", "Requested window captured; not a confirmed appointment.")
        else:
            check("window", "warn", "No requested window stated.")

        if len(grouped.get("intent", [])) > 1:
            check("intent", "fail", "Multiple requested actions; clarify the customer's intent.", "P02")
        elif grouped.get("intent") == ["cancel"]:
            check("intent", "fail", "Cancellation needs direct confirmation before any action.", "P02")
        if rejected:
            check("grounding", "warn", f"{rejected} unsupported model candidate(s) discarded.")
        else:
            check("grounding", "pass", "All extracted values link to exact source spans.")

        route = "escalate" if hazard else (
            "clarify" if any(c.level == "fail" or c.code == "closed" for c in checks) else "review")
        if route == "review":
            policies.append("P04")
        policies.append("P06")
        retrieved = self.tools.retrieve_playbook(policies)
        trace.extend(["retrieve_playbook: " + ", ".join(p.id for p in retrieved),
                      "Routed to " + route, "Drafted acknowledgement; no send action"])

        if route == "escalate":
            draft = ("Thank you for letting us know. We have flagged your report for urgent "
                     "review by our duty team. We will confirm the next steps with you.")
        elif route == "clarify":
            questions = []
            failed = {c.code for c in checks if c.level == "fail" or c.code == "closed"}
            if "reference" in failed:
                questions.append("the correct service reference")
            if "site" in failed:
                questions.append("the service location")
            if "symptom" in failed:
                questions.append("what the equipment is doing")
            if "closed" in failed:
                questions.append("whether this is a recurrence or a new request")
            if "window" in failed:
                questions.append("your preferred visit window")
            if "intent" in failed:
                questions.append("what action you would like us to take")
            draft = ("Thank you for contacting us. Could you please confirm " +
                     "; ".join(questions) + "? We can review your request once we have these details.")
        else:
            draft = ("Thank you for contacting us about " + refs[0] +
                     ". We've noted the reported " + fields["symptom"] + " issue")
            if grouped.get("window"):
                draft += " and your requested window of " + fields["window"]
            draft += ". Our team will review the request and confirm the next steps."
        return Handoff(fields=fields, evidence=evidence, checks=checks, route=route,
                       order=order, policies=retrieved, draft=draft, trace=trace,
                       extractor=mode, rejected_candidates=rejected)
