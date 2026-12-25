import uuid
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Category = Literal["technical", "behavioural", "project"]


class NewSession(BaseModel):
    job_id: uuid.UUID
    version_id: uuid.UUID
    kind: Literal["technical", "behavioural", "project", "mixed"] = "mixed"


class AnswerIn(BaseModel):
    answer: str = Field(max_length=4000)

    @field_validator("answer")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Write an answer.")
        return value.strip()


class Generated(BaseModel):
    category: Category
    text: str


class GeneratedList(BaseModel):
    questions: list[Generated]


class Assessment(BaseModel):
    """Field order matters: the model quotes and judges before it scores."""
    quote: str
    strengths: str
    improvements: str
    relevance: int = Field(ge=1, le=5)
    correctness: int = Field(ge=1, le=5)
    structure: int = Field(ge=1, le=5)
    specificity: int = Field(ge=1, le=5)
    strong_answer: str
    follow_up: str
