"""SQLAlchemy models for the application."""

import enum
from datetime import datetime
from typing import List, Optional
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base


# Enums
class UserRole(str, enum.Enum):
    """User roles."""
    AUTHOR = "author"
    COLLABORATOR = "collaborator"
    SUPERVISOR = "supervisor"
    ADMIN = "admin"


class ProposalStatus(str, enum.Enum):
    """Proposal workflow states."""
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    REVISION_NEEDED = "revision_needed"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    LOCKED = "locked"


class DocumentType(str, enum.Enum):
    """Document types."""
    TEMPLATE = "template"
    RFP = "rfp"
    PROPOSAL = "proposal"
    REFERENCE = "reference"


class ProcessingStatus(str, enum.Enum):
    """Processing status."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# Association table for proposal collaborators
proposal_collaborators = Table(
    "proposal_collaborators",
    Base.metadata,
    Column("proposal_id", UUID(as_uuid=True), ForeignKey("proposals.id", ondelete="CASCADE")),
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE")),
)


class User(Base):
    """User model."""
    __tablename__ = "users"
    
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.AUTHOR)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    department: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Relationships
    authored_proposals: Mapped[List["Proposal"]] = relationship("Proposal", back_populates="author", foreign_keys="Proposal.author_id")
    supervisor_proposals: Mapped[List["Proposal"]] = relationship("Proposal", back_populates="supervisor", foreign_keys="Proposal.supervisor_id")
    collaborating_proposals: Mapped[List["Proposal"]] = relationship("Proposal", secondary=proposal_collaborators, back_populates="collaborators")
    audit_logs: Mapped[List["AuditLog"]] = relationship("AuditLog", back_populates="user")


class Template(Base):
    """Proposal template model."""
    __tablename__ = "templates"
    
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version: Mapped[str] = mapped_column(String(20), default="1.0")
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Storage
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Template structure
    structure: Mapped[dict] = mapped_column(JSONB, default=dict)  # Sections, conditions, variables
    condition_rules: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)  # Jinja2-style conditions
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # Relationships
    proposals: Mapped[List["Proposal"]] = relationship("Proposal", back_populates="template")


class RFP(Base):
    """Request for Proposal document model."""
    __tablename__ = "rfps"
    
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    customer_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    issue_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    due_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Storage
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Processing
    processing_status: Mapped[ProcessingStatus] = mapped_column(Enum(ProcessingStatus), default=ProcessingStatus.PENDING)
    processing_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Extracted content
    extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # AI Processing results
    requirements: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)  # Structured requirements
    evaluation_criteria: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    constraints: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    risks: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    ambiguities: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    compliance_matrix: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    # Cost tracking
    processing_cost: Mapped[float] = mapped_column(Float, default=0.0)
    token_usage: Mapped[dict] = mapped_column(JSONB, default=dict)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    uploaded_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # Relationships
    proposals: Mapped[List["Proposal"]] = relationship("Proposal", back_populates="rfp")


class Reference(Base):
    """Reference material model."""
    __tablename__ = "references"
    
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)  # pdf, docx, url, youtube, etc.
    
    # Storage
    storage_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)  # Null for URLs
    original_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    
    # Processing
    processing_status: Mapped[ProcessingStatus] = mapped_column(Enum(ProcessingStatus), default=ProcessingStatus.PENDING)
    extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_indexed: Mapped[bool] = mapped_column(Boolean, default=False)  # For vector search
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    uploaded_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # Relationships
    proposals: Mapped[List["Proposal"]] = relationship("Proposal", secondary="proposal_references", back_populates="references")


# Association table for proposal references
class ProposalReference(Base):
    """Association between proposals and references."""
    __tablename__ = "proposal_references"
    
    proposal_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("proposals.id", ondelete="CASCADE"), primary_key=True)
    reference_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("references.id", ondelete="CASCADE"), primary_key=True)


class Proposal(Base):
    """Proposal model."""
    __tablename__ = "proposals"
    
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[ProposalStatus] = mapped_column(Enum(ProposalStatus), default=ProposalStatus.DRAFT)
    
    # Foreign keys
    template_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("templates.id"), nullable=False)
    rfp_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("rfps.id"), nullable=False)
    author_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    supervisor_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # Current editor (for single-editor model)
    locked_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    locked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Content (structured by template sections)
    content: Mapped[dict] = mapped_column(JSONB, default=dict)  # Section content
    generated_sections: Mapped[dict] = mapped_column(JSONB, default=dict)  # AI-generated drafts
    
    # Metadata
    customer_context: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    solution_architecture: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    # Versioning
    version: Mapped[int] = mapped_column(Integer, default=1)
    parent_version_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("proposals.id"), nullable=True)
    
    # Export
    export_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    sharepoint_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    
    # Cost tracking
    generation_cost: Mapped[float] = mapped_column(Float, default=0.0)
    total_cost: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    locked_at_final: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Relationships
    template: Mapped["Template"] = relationship("Template", back_populates="proposals")
    rfp: Mapped["RFP"] = relationship("RFP", back_populates="proposals")
    author: Mapped["User"] = relationship("User", back_populates="authored_proposals", foreign_keys=[author_id])
    supervisor: Mapped[Optional["User"]] = relationship("User", back_populates="supervisor_proposals", foreign_keys=[supervisor_id])
    collaborators: Mapped[List["User"]] = relationship("User", secondary=proposal_collaborators, back_populates="collaborating_proposals")
    references: Mapped[List["Reference"]] = relationship("Reference", secondary="proposal_references", back_populates="proposals")
    comments: Mapped[List["Comment"]] = relationship("Comment", back_populates="proposal", order_by="Comment.created_at")
    audit_logs: Mapped[List["AuditLog"]] = relationship("AuditLog", back_populates="proposal")


class Comment(Base):
    """Comment on proposal sections."""
    __tablename__ = "comments"
    
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    proposal_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("proposals.id", ondelete="CASCADE"))
    user_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    
    section_id: Mapped[str] = mapped_column(String(100), nullable=False)  # Reference to proposal section
    content: Mapped[str] = mapped_column(Text, nullable=False)
    
    # For threading
    parent_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("comments.id"), nullable=True)
    
    # Status
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resolved_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    proposal: Mapped["Proposal"] = relationship("Proposal", back_populates="comments")


class AuditLog(Base):
    """Audit trail for compliance."""
    __tablename__ = "audit_logs"
    
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    
    # What happened
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)  # e.g., "proposal_created", "section_edited"
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "proposal", "rfp", "template"
    entity_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    
    # Who did it
    user_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    user_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    # Context
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    # Changes (for updates)
    old_values: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    new_values: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    # Proposal context (if applicable)
    proposal_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("proposals.id"), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    
    # Relationships
    user: Mapped[Optional["User"]] = relationship("User", back_populates="audit_logs")
    proposal: Mapped[Optional["Proposal"]] = relationship("Proposal", back_populates="audit_logs")


class CostTracking(Base):
    """Track AI usage costs."""
    __tablename__ = "cost_tracking"
    
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    
    # What was processed
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "rfp", "proposal", "reference"
    entity_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    
    # Usage details
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # "openai", "anthropic"
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    operation: Mapped[str] = mapped_column(String(100), nullable=False)  # "shredding", "generation", "embedding"
    
    # Token usage
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    
    # Cost
    input_cost: Mapped[float] = mapped_column(Float, default=0.0)
    output_cost: Mapped[float] = mapped_column(Float, default=0.0)
    total_cost: Mapped[float] = mapped_column(Float, default=0.0)
    
    # Metadata
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    details: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)


class SharePointSync(Base):
    """SharePoint synchronization records."""
    __tablename__ = "sharepoint_sync"
    
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    
    # Local reference
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "proposal", "template", "reference"
    entity_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    
    # SharePoint location
    sharepoint_site_id: Mapped[str] = mapped_column(String(200), nullable=False)
    sharepoint_drive_id: Mapped[str] = mapped_column(String(200), nullable=False)
    sharepoint_item_id: Mapped[str] = mapped_column(String(200), nullable=False)
    sharepoint_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    
    # Sync status
    last_synced_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    sync_status: Mapped[str] = mapped_column(String(50), default="synced")  # synced, pending, error
    sync_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Versioning
    local_version: Mapped[int] = mapped_column(Integer, default=1)
    sharepoint_version: Mapped[int] = mapped_column(Integer, default=1)
