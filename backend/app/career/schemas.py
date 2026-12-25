from datetime import date

from pydantic import BaseModel, Field, field_validator


class GoalIn(BaseModel):
    target_role: str = Field(max_length=100)
    hours_per_week: int = Field(ge=1, le=60)
    deadline: date
    extra_skills: list[str] = Field(default=[], max_length=20)

    @field_validator("target_role")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter a role.")
        return value.strip()

    @field_validator("deadline")
    @classmethod
    def sensible(cls, value: date) -> date:
        if not 7 <= (value - date.today()).days <= 730:
            raise ValueError("Choose a date 1 week to 2 years ahead.")
        return value

    @field_validator("extra_skills")
    @classmethod
    def short(cls, value: list[str]) -> list[str]:
        if any(len(s) > 50 for s in value):
            raise ValueError("A skill name is too long.")
        return [s.strip() for s in value if s.strip()]


class Done(BaseModel):
    done: bool


class Project(BaseModel):
    skill: str
    tasks: list[str]


class Projects(BaseModel):
    projects: list[Project]
