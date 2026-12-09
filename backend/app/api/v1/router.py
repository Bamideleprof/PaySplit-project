from fastapi import APIRouter

from app.api.v1 import (admin, auth, beneficiaries, dashboard, health, kyc, notifications, profile, rules, salary,
                        splits, statements, transactions, wallets, webhooks)

api_router = APIRouter()
for module in (health, auth, profile, kyc, salary, dashboard, wallets, beneficiaries, rules, splits, transactions, statements,
               notifications, admin, webhooks):
    api_router.include_router(module.router)
