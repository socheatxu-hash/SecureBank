"""Offline forensic analysis only. Does not connect to a bank, API or database."""
import json
from pathlib import Path

def reconcile(snapshot):
    balances = dict(snapshot["opening"])
    warnings = []
    for event in snapshot["events"]:
        entries = event.get("entries", [])
        delta = sum(e["delta"] for e in entries)
        if entries and delta != 0:
            warnings.append({"reference":event["reference"],"imbalance_riel":delta})
        for entry in entries:
            key = entry["pocket"]
            balances[key] = balances.get(key, 0) + entry["delta"]
    return {"computed_closing": balances, "warnings":warnings,
            "opening_total":sum(snapshot["opening"].values()),
            "closing_total":sum(balances.values()),
            "snapshot_matches":balances==snapshot["closing"]}

if __name__ == "__main__":
    data=json.loads(Path(__file__).with_name("incident.json").read_text())
    print(json.dumps(reconcile(data),indent=2))
