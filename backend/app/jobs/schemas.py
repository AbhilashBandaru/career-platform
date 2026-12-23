import uuid
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class JobData(BaseModel):
    title: str
    company: str
    required_skills: list[str]
    preferred_skills: list[str]
    min_years: float
    responsibilities: list[str]


class NewJob(BaseModel):
    text: str | None = Field(default=None, min_length=50, max_length=12_000)
    file_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def one_source(self):
        if (self.text is None) == (self.file_id is None):
            raise ValueError("Send either text or file_id.")
        return self


class Status(BaseModel):
    status: Literal["saved", "applied", "interviewing", "offer", "rejected"]


class MatchRequest(BaseModel):
    version_id: uuid.UUID
    years: float = Field(default=0, ge=0, le=60)
