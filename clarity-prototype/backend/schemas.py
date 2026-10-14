from enum import Enum
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Literal
from urllib.parse import urlsplit
import json
from pathlib import Path


class Severity(str, Enum):
    critical = "Critical"
    high = "High"
    medium = "Medium"
    moderate = "Moderate"
    low = "Low"
    informational = "Informational"


INVENTORY = json.loads((Path(__file__).parent / "inventory/master-v2.json").read_text())
CATEGORIES = [g["name"] for g in INVENTORY["agents"]]
LEGACY_CATEGORIES = ["FDA", "FTC advertising", "HIPAA / Privacy", "Telehealth", "Consumer protection", "AI / Clinical Claims"]
Category = str


class ReviewRequest(BaseModel):
    url: str = ""
    sample: bool = False
    site_title: str = Field("", max_length=200)
    gemini_key_id: str = Field("default", max_length=100, pattern=r"^[a-zA-Z0-9-]+$")
    max_pages: int = Field(100, ge=1, le=500)
    depth: Literal["Quick", "Standard", "Comprehensive"] = "Comprehensive"
    focus: list[Category] = Field(default_factory=lambda: CATEGORIES.copy())
    model: str = Field("nvidia/nemotron-3.5-lightning-30b-a3b", max_length=100, pattern=r"^[\w.:/-]+$")
    provider: Literal["nvidia", "gemini", "ollama", "groq", "rules"] = "nvidia"
    inspect_cookies: bool = True
    force_rules: bool = False
    document_ids: list[str] = Field(default_factory=list, max_length=5)
    pages: list[str] = Field(default_factory=list, max_length=60)
    disclosure_pages: list[str] = Field(default_factory=list, max_length=60)
    batch_size: int = Field(30, ge=2, le=60)
    shared_calls: bool = True
    parallel: int = Field(3, ge=1, le=8)
    # Pause after each stage until the person presses continue on the run screen.
    step_by_step: bool = False

    @field_validator("pages", "disclosure_pages")
    @classmethod
    def valid_pages(cls, values):
        for value in values:
            parts = urlsplit(value)
            if len(value) > 2000 or parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
                raise ValueError("Each picked page must be a full http:// or https:// address.")
        return list(dict.fromkeys(values))

    @field_validator("focus")
    @classmethod
    def valid_focus(cls, values):
        if any(v not in CATEGORIES + LEGACY_CATEGORIES for v in values):
            raise ValueError("Choose a category from the issue inventory.")
        return list(dict.fromkeys(values))

    @field_validator("url")
    @classmethod
    def valid_url(cls, value):
        if not value:
            return value
        parts = urlsplit(value)
        if len(value) > 2000 or parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
            raise ValueError("Enter a complete public http:// or https:// URL without credentials.")
        if parts.port not in (None, 80, 443):
            raise ValueError("Only standard website ports are supported.")
        return value


class Source(BaseModel):
    id: str
    url: str
    title: str
    description: str = ""
    headings: list[str] = []
    text: str
    html: str = ""
    blocks: list[dict] = []
    links: list[str] = []
    extracted_at: str
    method: str
    content_length: int
    fetch_duration: float = 0
    kind: Literal["website", "sample", "document", "technical"] = "website"
    filename: str | None = None
    page_number: int | None = None


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: str
    quote: str = Field(min_length=8, max_length=1800)


class ClaimsOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claims: list[Claim] = Field(max_length=80)


class ProposedFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=160)
    severity: Severity
    category: Category
    source_id: str
    quote: str = Field(min_length=8, max_length=1800)
    explanation: str = Field(min_length=10, max_length=2400)
    attorney_reason: str = Field(min_length=10, max_length=1600)
    questions: list[str] = Field(min_length=1, max_length=5)
    next_step: str = Field(min_length=10, max_length=1800)
    issue_type: Literal["Potential issue", "Missing information", "Confirmed inconsistency in supplied materials", "Context statement"] = "Potential issue"
    confidence: float = Field(ge=0, le=1)


class AnalysisOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    findings: list[ProposedFinding] = Field(max_length=60)


class Finding(ProposedFinding):
    id: str
    source_url: str
    verification_status: str = "Source quotation verified"
    legal_authority: str = "Law not checked yet."
    confidence_label: str = "Model estimate; not a calibrated probability"
    source_kind: str = "website"
    agent_id: str = ""
    inventory_ids: list[str] = Field(default_factory=list)
    evidence_type: Literal["W", "WT", "WC", "C"] = "WC"
    outcome: str = "Information needed"
    evidence_group: str = ""
    occurrences: list[dict] = Field(default_factory=list)
    evidence_level: int = 0
    detail: dict = Field(default_factory=dict)


class CompanyRequest(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    website: str = Field(max_length=2000)


class EvaluationRequest(BaseModel):
    models: list[str] = Field(min_length=1, max_length=3)

