from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import get_customer
from app.api.v1.transactions import query_for
from app.db.session import get_db
from app.models import Transaction, User
from app.services import statement_service

router = APIRouter(prefix="/statements", tags=["statements"])


@router.get("")
def statement(format: str = Query("csv", pattern="^(csv|pdf)$"), date_from: date | None = None, date_to: date | None = None,
              user: User = Depends(get_customer), db: Session = Depends(get_db)):
    rows = db.scalars(query_for(user.id, "all", None, None, None, date_from, date_to).order_by(Transaction.id)).all()
    if format == "csv":
        return Response(statement_service.statement_csv(rows), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="paysplit-statement.csv"'})
    period = f"{date_from or 'start'} to {date_to or 'today'}"
    return Response(statement_service.statement_pdf(user.full_name, period, rows), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="paysplit-statement.pdf"'})
