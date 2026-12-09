from pydantic import BaseModel, Field


class IncomeIn(BaseModel):
    employer: str | None = Field(default=None, max_length=150)
    monthly_salary: float | None = Field(default=None, gt=0)  # naira
    payday: int | None = Field(default=None, ge=1, le=31)
