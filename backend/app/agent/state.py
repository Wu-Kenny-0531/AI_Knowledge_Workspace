from typing import TypedDict, List, Optional, Dict, Any, Annotated
import operator


class ExecutionLog(TypedDict):
    step: int
    node: str
    tool: Optional[str]
    message: str
    data: Optional[Dict[str, Any]]
    timestamp: str


class ResearchAgentState(TypedDict):
    task_id: str
    topic: str
    research_questions: List[str]
    search_queries: List[str]
    document_ids: List[str]
    output_depth: str  # quick, comparative, comprehensive

    # Dynamic Planning
    plan: List[str]

    # Gathered Evidence
    retrieved_chunks: List[Dict[str, Any]]
    extracted_findings: List[Dict[str, Any]]
    contradictions: List[str]
    information_gaps: List[str]

    # Synthesized Report & Citations
    executive_summary: Optional[str]
    comparative_analysis: Optional[str]
    action_recommendations: Optional[str]
    full_report: Optional[str]
    citations: List[Dict[str, Any]]

    # Step Logs & Control
    logs: Annotated[List[Dict[str, Any]], operator.add]
    iteration_count: int
    status: str  # RUNNING, AWAITING_REVIEW, COMPLETED, FAILED
    error_message: Optional[str]
