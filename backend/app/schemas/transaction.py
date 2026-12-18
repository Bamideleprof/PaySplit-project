def txn_out(t, wallet_name=None, beneficiary_name=None) -> dict:
    sign = 1 if t.type == "salary_in" else -1
    return {"id": t.id, "reference": t.reference, "type": t.type, "status": t.status, "amount": t.amount_kobo,
            "direction": "in" if t.type == "salary_in" else "out", "signed_amount": sign * t.amount_kobo, "description": t.description,
            "category": t.category, "wallet_id": t.wallet_id, "wallet_name": wallet_name, "beneficiary_id": t.beneficiary_id,
            "beneficiary_name": beneficiary_name, "split_run_id": t.split_run_id, "provider_reference": t.provider_reference,
            "provider_status": (t.meta or {}).get("provider_status"), "failure_reason": t.failure_reason, "created_at": t.created_at, "completed_at": t.completed_at}
