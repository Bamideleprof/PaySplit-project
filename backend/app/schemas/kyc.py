from typing import Literal

from pydantic import BaseModel, Field


class ProfileBasicsIn(BaseModel):
    country: str = Field(min_length=2, max_length=60)
    phone: str = Field(min_length=7, max_length=20)


class IdentityIn(BaseModel):
    id_type: Literal["bvn", "nin"]
    id_number: str = Field(min_length=11, max_length=11, pattern=r"^\d{11}$")


class LivenessIn(BaseModel):
    id_number: str = Field(min_length=11, max_length=11, pattern=r"^\d{11}$")
    selfie_image: str = Field(min_length=100, max_length=8_000_000)
