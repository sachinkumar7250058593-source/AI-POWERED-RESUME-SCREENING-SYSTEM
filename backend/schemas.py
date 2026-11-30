from pydantic import BaseModel, EmailStr, Field, field_validator


class RegistrationPayload(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name must contain at least one non-space character.")
        return normalized


class LoginCredentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AuthUser(BaseModel):
    id: str
    name: str
    email: EmailStr
    created_at: str


class AnalysisSummary(BaseModel):
    id: str
    candidate_name: str
    job_title: str
    match_score: int
    created_at: str


class AnalysisResult(BaseModel):
    id: str
    candidate: dict
    job: dict
    match_score: int
    score_explanation: str
    matching_method: str
    similarity_scores: dict = Field(default_factory=dict)
    extraction: dict = Field(default_factory=lambda: {"method": "native_text", "ocr_pages": 0})
    skills: dict
    breakdown: dict
    keywords: dict
    strengths: list[str]
    improvements: list[dict]
    section_scores: list[dict]
    section_contributions: list[dict] = Field(default_factory=list)
    section_contribution_explanation: str = ""
    created_at: str


class PreferencesPayload(BaseModel):
    default_job_title: str = Field(default="", max_length=120)


class PreferencesResult(BaseModel):
    default_job_title: str
