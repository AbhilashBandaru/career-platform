import uuid
from typing import Literal

from pydantic import BaseModel


class Education(BaseModel):
    institution: str
    degree: str
    years: str


class Experience(BaseModel):
    title: str
    organisation: str
    dates: str
    bullets: list[str]


class Project(BaseModel):
    name: str
    technologies: list[str]
    bullets: list[str]


class ResumeData(BaseModel):
    name: str
    email: str
    phone: str
    links: list[str]
    summary: str
    skills: list[str]
    education: list[Education]
    experience: list[Experience]
    projects: list[Project]
    certifications: list[str]


class Rewrite(BaseModel):
    number: int
    text: str


class Rewrites(BaseModel):
    rewrites: list[Rewrite]


class NewResume(BaseModel):
    file_id: uuid.UUID


class Decision(BaseModel):
    decision: Literal["accepted", "rejected", "pending"]
