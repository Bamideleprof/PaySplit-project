def allocation_out(a) -> dict:
    return {"id": a.id, "rule_name": a.rule_name, "dest_type": a.dest_type, "destination": a.dest_label, "priority": a.priority,
            "requested": a.requested_amount, "allocated": a.allocated_amount, "available_before": a.available_before,
            "status": a.status, "reason": a.reason, "transaction_id": a.transaction_id}


def run_out(r, detail: bool = False) -> dict:
    wallets = sum(a.allocated_amount for a in r.allocations if a.dest_type == "wallet" and a.status == "successful")
    bene = sum(a.allocated_amount for a in r.allocations if a.dest_type == "beneficiary" and a.status == "successful")
    out = {"id": r.id, "reference": r.reference, "trigger": r.trigger, "status": r.status, "salary_amount": r.salary_amount,
           "to_wallets": wallets, "to_beneficiaries": bene, "remaining": r.remaining_amount, "created_at": r.created_at}
    if detail:
        out["allocations"] = [allocation_out(a) for a in r.allocations]
    return out
