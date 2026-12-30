from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

CategoryType = Literal[
    "Bug",
    "Feature request",
    "Usability issue",
    "Performance issue",
    "General feedback",
    "Other",
]

SentimentType = Literal["Positive", "Neutral", "Negative", "Mixed"]

UrgencyType = Literal["Low", "Medium", "High", "Needs review"]

ReviewStatusType = Literal["unreviewed", "approved", "corrected", "needs_review"]

InsightStatusType = Literal["pending", "approved", "rejected"]

RoadmapStageType = Literal["now", "next", "later"]

PRD_SECTION_KEYS = [
    "product_overview",
    "problem_statement",
    "target_users",
    "evidence_and_assumptions",
    "goals",
    "non_goals",
    "user_stories",
    "functional_requirements",
    "non_functional_requirements",
    "acceptance_criteria",
    "success_metrics",
    "risks_and_dependencies",
    "open_questions",
    "proposed_rollout",
]

PRD_SECTION_LABELS = {
    "product_overview": "1. Product overview",
    "problem_statement": "2. Problem statement",
    "target_users": "3. Target users",
    "evidence_and_assumptions": "4. Evidence and assumptions",
    "goals": "5. Goals",
    "non_goals": "6. Non-goals",
    "user_stories": "7. User stories",
    "functional_requirements": "8. Functional requirements",
    "non_functional_requirements": "9. Non-functional requirements",
    "acceptance_criteria": "10. Acceptance criteria",
    "success_metrics": "11. Success metrics",
    "risks_and_dependencies": "12. Risks and dependencies",
    "open_questions": "13. Open questions",
    "proposed_rollout": "14. Proposed rollout",
}


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth & Workspace ---


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    workspace_name: str = Field(default="My Product Workspace", min_length=2, max_length=120)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserOut(ORMBase):
    id: str
    email: str
    full_name: str
    is_active: bool
    created_at: datetime


class WorkspaceOut(ORMBase):
    id: str
    name: str
    slug: str
    description: str
    is_demo: bool
    role: str = "owner"
    allow_external_ai: bool = False
    ai_provider_override: str | None = None
    created_at: datetime


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    allow_external_ai: bool | None = None
    ai_provider_override: Literal["demo", "openai", "local"] | None = None


class WorkspaceMemberAdd(BaseModel):
    email: EmailStr
    role: Literal["admin", "member", "viewer"] = "member"


class WorkspaceMemberOut(BaseModel):
    id: str
    user_id: str
    email: str
    full_name: str
    role: str
    created_at: datetime


class AuthResponse(BaseModel):
    user: UserOut
    workspaces: list[WorkspaceOut]
    csrf_token: str
    access_token: str | None = None


class MeResponse(BaseModel):
    user: UserOut
    workspaces: list[WorkspaceOut]
    csrf_token: str
    ai_provider: str
    ai_model: str
    embedding_model: str
    langfuse_enabled: bool
    database_dialect: str
