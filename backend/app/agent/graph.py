from langgraph.graph import StateGraph, START, END
from app.agent.state import ResearchAgentState
from app.agent.nodes import AgentNodes
from app.llm.factory import get_llm_client
from app.db.session import AsyncSessionLocal

def create_research_graph(llm_client=None):
    llm = llm_client or get_llm_client()
    nodes = AgentNodes(
        llm_client=llm,
        retriever_factory=AsyncSessionLocal
    )

    workflow = StateGraph(ResearchAgentState)

    # Add Nodes
    workflow.add_node("plan", nodes.plan_node)
    workflow.add_node("retrieve", nodes.retrieve_node)
    workflow.add_node("extract", nodes.extract_node)
    workflow.add_node("analyze_contradictions", nodes.analyze_contradictions_node)
    workflow.add_node("synthesize", nodes.synthesize_node)

    # Add Edges
    workflow.add_edge(START, "plan")
    workflow.add_edge("plan", "retrieve")
    workflow.add_edge("retrieve", "extract")
    workflow.add_edge("extract", "analyze_contradictions")
    workflow.add_edge("analyze_contradictions", "synthesize")
    workflow.add_edge("synthesize", END)

    return workflow.compile()
