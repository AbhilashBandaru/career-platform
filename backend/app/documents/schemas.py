import uuid

from pydantic import BaseModel, Field, field_validator


class NewCollection(BaseModel):
    name: str = Field(max_length=100)

    @field_validator("name")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter a name.")
        return value.strip()


class NewDocument(BaseModel):
    file_id: uuid.UUID


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class Answer(BaseModel):
    """The shape the model must return."""
    found: bool
    answer: str
    sources: list[int]
