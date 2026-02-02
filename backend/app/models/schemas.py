"""Pydantic schemas for API requests and responses."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.models import ProcessingStatus, ProposalStatus, UserRole


# ==================== Base Schemas ====================

class BaseSchema(BaseModel):
    """Base schema with common configuration."""
    
    class Config:
        from_attributes = True
        populate_by_name = True


# ==================== User Schemas ====================

class UserBase(BaseSchema):
    email: EmailStr
    full_name: str
    role: UserRole = UserRole.AUTHOR
    department: Optional[str] = None
    is_active: bool = True


class UserCreate(UserBase):
    password: str = Field(..., min_length=8)


class UserUpdate(BaseSchema):
    full_name: Optional[str] = None
    role: Optional[UserRole] = None
    department: Optional[str] = None
    is_active: Optional[bool] = None


class UserResponse(UserBase):
    id: UUID
    created_at: datetime
    last_login: Optional[datetime] = None


class UserLogin(BaseSchema):
    email: EmailStr
    password: str


class Token(BaseSchema):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


# ==================== Template Schemas ====================

class TemplateConditionRule(BaseSchema):
    """Condition rule for dynamic template sections."""
    condition: str  # Jinja2 expression, e.g., "rfp.domain == 'smart_city'"
    sections_to_include: List[str]
    sections_to_exclude: Optional[List[str]] = None


class TemplateSection(BaseSchema):
    """Template section definition."""
    id: str
    title: str
    description: Optional[str] = None
    order: int
    is_required: bool = True
    condition: Optional[str] = None  # Jinja2 condition for dynamic inclusion
    default_content: Optional[str] = None
    content_guidelines: Optional[str] = None
    suggested_length: Optional[int] = None  # Word count
    visuals_required: bool = False
    visuals_guidelines: Optional[str] = None


class TemplateStructure(BaseSchema):
    """Complete template structure."""
    sections: List[TemplateSection]
    variables: Dict[str, Any]  # Template variables with defaults
    condition_rules: List[TemplateConditionRule]


class TemplateBase(BaseSchema):
    name: str
    description: Optional[str] = None
    version: str = "1.0"
    is_default: bool = False


class TemplateCreate(TemplateBase):
    structure: TemplateStructure
    condition_rules: Optional[List[TemplateConditionRule]] = None


class TemplateUpdate(BaseSchema):
    name: Optional[str] = None
    description: Optional[str] = None
    is_default: Optional[bool] = None
    structure: Optional[TemplateStructure] = None


class TemplateResponse(TemplateBase):
    id: UUID
    storage_path: str
    original_filename: str
    file_size: int
    structure: Dict[str, Any]
    condition_rules: Optional[Dict[str, Any]] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    created_by: Optional[UUID] = None


class TemplateListResponse(BaseSchema):
    id: UUID
    name: str
    description: Optional[str]
    version: str
    is_default: bool
    is_active: bool
    created_at: datetime


# ==================== RFP Schemas ====================

class Requirement(BaseSchema):
    """Extracted requirement from RFP."""
    id: str
    category: str  # e.g., "technical", "commercial", "legal"
    priority: str  # "mandatory", "desirable", "optional"
    text: str
    section_reference: Optional[str] = None
    page_number: Optional[int] = None


class EvaluationCriterion(BaseSchema):
    """Evaluation criterion from RFP."""
    id: str
    category: str
    weight: Optional[float] = None
    description: str


class RiskItem(BaseSchema):
    """Identified risk in RFP."""
    id: str
    severity: str  # "high", "medium", "low"
    category: str
    description: str
    recommendation: Optional[str] = None


class ComplianceItem(BaseSchema):
    """Compliance matrix item."""
    requirement_id: str
    requirement_text: str
    proposal_section: str
    compliance_status: str  # "compliant", "partial", "non-compliant", "not-addressed"
    evidence: Optional[str] = None


class RFPBase(BaseSchema):
    title: str
    customer_name: Optional[str] = None
    issue_date: Optional[datetime] = None
    due_date: Optional[datetime] = None


class RFPCreate(RFPBase):
    pass


class RFPUpdate(BaseSchema):
    title: Optional[str] = None
    customer_name: Optional[str] = None
    due_date: Optional[datetime] = None


class RFPResponse(RFPBase):
    id: UUID
    storage_path: str
    original_filename: str
    file_size: int
    processing_status: ProcessingStatus
    processing_error: Optional[str] = None
    
    # AI-processed content
    requirements: Optional[List[Requirement]] = None
    evaluation_criteria: Optional[List[EvaluationCriterion]] = None
    constraints: Optional[List[str]] = None
    risks: Optional[List[RiskItem]] = None
    ambiguities: Optional[List[str]] = None
    compliance_matrix: Optional[List[ComplianceItem]] = None
    
    # Cost tracking
    processing_cost: float
    token_usage: Dict[str, Any]
    
    created_at: datetime
    processed_at: Optional[datetime] = None


class RFPListResponse(BaseSchema):
    id: UUID
    title: str
    customer_name: Optional[str]
    processing_status: ProcessingStatus
    created_at: datetime


# ==================== Reference Schemas ====================

class ReferenceBase(BaseSchema):
    title: str
    description: Optional[str] = None
    source_type: str  # "pdf", "docx", "url", "text"
    source_url: Optional[str] = None


class ReferenceCreate(ReferenceBase):
    pass


class ReferenceResponse(ReferenceBase):
    id: UUID
    storage_path: Optional[str]
    original_filename: Optional[str]
    processing_status: ProcessingStatus
    is_indexed: bool
    created_at: datetime


# ==================== Proposal Section Schemas ====================

class ProposalSectionContent(BaseSchema):
    """Content for a proposal section."""
    section_id: str
    title: str
    content: str
    is_generated: bool = False
    generation_metadata: Optional[Dict[str, Any]] = None
    last_edited_by: Optional[UUID] = None
    last_edited_at: Optional[datetime] = None
    word_count: Optional[int] = None
    status: str = "draft"  # "draft", "reviewed", "approved"


class SectionCommentCreate(BaseSchema):
    section_id: str
    content: str
    parent_id: Optional[UUID] = None


class SectionCommentResponse(BaseSchema):
    id: UUID
    section_id: str
    content: str
    user_id: UUID
    user_name: str
    parent_id: Optional[UUID]
    is_resolved: bool
    created_at: datetime


# ==================== Proposal Schemas ====================

class ProposalBase(BaseSchema):
    title: str


class ProposalCreate(BaseSchema):
    title: str
    template_id: str  # Accept string UUID
    rfp_id: str       # Accept string UUID
    supervisor_id: str  # Required - must have a supervisor assigned
    reference_ids: Optional[List[str]] = None  # Accept string UUIDs


class ProposalUpdate(BaseSchema):
    title: Optional[str] = None
    content: Optional[Dict[str, ProposalSectionContent]] = None
    supervisor_id: Optional[UUID] = None


class ProposalStatusUpdate(BaseSchema):
    status: ProposalStatus
    comment: Optional[str] = None


class ProposalGenerateRequest(BaseSchema):
    sections: Optional[List[str]] = None


class ProposalResponse(ProposalBase):
    id: UUID
    status: ProposalStatus
    
    # Relationships
    template_id: UUID
    template_name: Optional[str] = None
    rfp_id: UUID
    rfp_title: Optional[str] = None
    author_id: UUID
    author_name: Optional[str] = None
    supervisor_id: Optional[UUID] = None
    supervisor_name: Optional[str] = None
    
    # Locking (single-editor model)
    locked_by: Optional[UUID] = None
    locked_by_name: Optional[str] = None
    locked_at: Optional[datetime] = None
    
    # Content
    content: Dict[str, Any]
    generated_sections: Optional[Dict[str, Any]] = None
    
    # Cost
    generation_cost: float
    total_cost: float
    
    # Timestamps
    created_at: datetime
    updated_at: datetime
    submitted_at: Optional[datetime]
    approved_at: Optional[datetime]


class ProposalListResponse(BaseSchema):
    id: UUID
    title: str
    status: ProposalStatus
    template_name: Optional[str] = None
    rfp_title: Optional[str] = None
    author_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ProposalDetailResponse(ProposalResponse):
    """Full proposal with comments and references."""
    comments: List[SectionCommentResponse]
    references: List[ReferenceResponse]
    collaborators: List[UserResponse]


# ==================== Export Schemas ====================

class ExportRequest(BaseSchema):
    proposal_id: UUID
    format: str = Field(..., pattern="^(docx|pdf|pptx)$")
    include_comments: bool = False
    version: Optional[str] = None


class ExportResponse(BaseSchema):
    id: UUID
    proposal_id: UUID
    format: str
    storage_path: str
    download_url: str
    file_size: int
    created_at: datetime
    sharepoint_url: Optional[str] = None


# ==================== SharePoint Schemas ====================

class SharePointSyncRequest(BaseSchema):
    entity_type: str
    entity_id: UUID
    folder_path: Optional[str] = None


class SharePointSyncResponse(BaseSchema):
    id: UUID
    entity_type: str
    entity_id: UUID
    sharepoint_url: str
    sync_status: str
    last_synced_at: datetime


# ==================== Dashboard/Stats Schemas ====================

class DashboardStats(BaseSchema):
    total_proposals: int
    proposals_by_status: Dict[str, int]
    recent_proposals: List[ProposalListResponse]
    pending_reviews: int
    total_cost_this_month: float
    cost_alert_threshold: float
    cost_alert_triggered: bool


class CostBreakdown(BaseSchema):
    rfp_processing_cost: float
    proposal_generation_cost: float
    embedding_cost: float
    total_cost: float
    total_tokens: int
    by_model: Dict[str, Dict[str, float]]
