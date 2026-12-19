import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Integer, Float, Text, DateTime, ForeignKey, Index
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

def generate_uuid() -> str:
    return str(uuid.uuid4())

def utc_now() -> datetime:
    return datetime.now(timezone.utc)

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    username = Column(String(64), nullable=False, unique=True)
    email = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=utc_now)

    documents = relationship("Document", back_populates="user", cascade="all, delete-orphan")
    tasks = relationship("ResearchTask", back_populates="user", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(16), nullable=False)  # pdf, docx, txt
    file_size = Column(Integer, nullable=False)     # in bytes
    file_hash = Column(String(64), nullable=False, index=True)  # sha256
    storage_path = Column(String(512), nullable=False)
    parse_status = Column(String(32), default="PENDING")  # PENDING, PARSING, COMPLETED, FAILED
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="documents")
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan", passive_deletes=True)
    task_refs = relationship("TaskDocumentRef", back_populates="document", cascade="all, delete-orphan", passive_deletes=True)
    citations = relationship("Citation", back_populates="document", cascade="all, delete-orphan", passive_deletes=True)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    page_number = Column(Integer, nullable=True)    # 1-indexed for PDF
    start_char = Column(Integer, nullable=True)
    end_char = Column(Integer, nullable=True)
    content = Column(Text, nullable=False)
    embedding_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    document = relationship("Document", back_populates="chunks")
    citations = relationship("Citation", back_populates="chunk")

    __table_args__ = (
        Index("idx_doc_chunk_order", "document_id", "chunk_index"),
    )


class ResearchTask(Base):
    __tablename__ = "research_tasks"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    topic = Column(String(255), nullable=False)
    research_questions = Column(Text, nullable=False)
    output_depth = Column(String(32), default="comprehensive")  # quick, comparative, comprehensive
    status = Column(String(32), default="CREATED")  # CREATED, RUNNING, AWAITING_REVIEW, COMPLETED, FAILED
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="tasks")
    document_refs = relationship("TaskDocumentRef", back_populates="task", cascade="all, delete-orphan")
    executions = relationship("AgentExecution", back_populates="task", cascade="all, delete-orphan")
    result = relationship("ResearchResult", back_populates="task", uselist=False, cascade="all, delete-orphan")


class TaskDocumentRef(Base):
    __tablename__ = "task_document_refs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_id = Column(String(36), ForeignKey("research_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)

    task = relationship("ResearchTask", back_populates="document_refs")
    document = relationship("Document", back_populates="task_refs")


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_id = Column(String(36), ForeignKey("research_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    step_number = Column(Integer, nullable=False)
    node_name = Column(String(64), nullable=False)
    tool_name = Column(String(64), nullable=True)
    tool_input = Column(Text, nullable=True)
    tool_output = Column(Text, nullable=True)
    thought_log = Column(Text, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    task = relationship("ResearchTask", back_populates="executions")


class ResearchResult(Base):
    __tablename__ = "research_results"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_id = Column(String(36), ForeignKey("research_tasks.id", ondelete="CASCADE"), nullable=False, unique=True)
    executive_summary = Column(Text, nullable=True)
    comparative_analysis = Column(Text, nullable=True)
    contradictions = Column(Text, nullable=True)
    information_gaps = Column(Text, nullable=True)
    full_markdown_report = Column(Text, nullable=False)
    action_recommendations = Column(Text, nullable=True)
    review_status = Column(String(32), default="DRAFT")  # DRAFT, CONFIRMED, ARCHIVED
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    task = relationship("ResearchTask", back_populates="result")
    citations = relationship("Citation", back_populates="result", cascade="all, delete-orphan")
    chat_messages = relationship("ResearchChatMessage", back_populates="result", cascade="all, delete-orphan", order_by="ResearchChatMessage.created_at")


class ResearchChatMessage(Base):
    __tablename__ = "research_chat_messages"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    result_id = Column(String(36), ForeignKey("research_results.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(16), nullable=False)  # user, assistant
    content = Column(Text, nullable=False)
    citations_json = Column(Text, nullable=True)  # JSON string of cited chunks
    created_at = Column(DateTime, default=utc_now)

    result = relationship("ResearchResult", back_populates="chat_messages")


class Citation(Base):
    __tablename__ = "citations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    result_id = Column(String(36), ForeignKey("research_results.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_id = Column(String(36), ForeignKey("document_chunks.id", ondelete="SET NULL"), nullable=True, index=True)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    citation_index = Column(Integer, nullable=False)  # [1], [2] in markdown
    page_number = Column(Integer, nullable=True)
    quoted_snippet = Column(Text, nullable=False)
    claim_text = Column(Text, nullable=True)
    confidence_score = Column(Float, default=1.0)
    created_at = Column(DateTime, default=utc_now)

    result = relationship("ResearchResult", back_populates="citations")
    chunk = relationship("DocumentChunk", back_populates="citations")
    document = relationship("Document", back_populates="citations")
