import asyncio
import json
from typing import Dict, Any, AsyncGenerator
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.db.models import ResearchTask, AgentExecution, ResearchResult, Citation
from app.agent.graph import create_research_graph
from app.agent.state import ResearchAgentState

# In-memory pub/sub message queues for live SSE streaming per task
task_event_queues: Dict[str, asyncio.Queue] = {}

def get_task_queue(task_id: str) -> asyncio.Queue:
    if task_id not in task_event_queues:
        task_event_queues[task_id] = asyncio.Queue()
    return task_event_queues[task_id]

async def run_agent_task(
    task_id: str,
    topic: str,
    research_questions: list[str],
    document_ids: list[str],
    output_depth: str = "comprehensive"
):
    """
    Executes LangGraph agent in the background, persisting steps to SQLite,
    and pushing real-time logs to the task's SSE event queue.
    """
    queue = get_task_queue(task_id)
    graph = create_research_graph()

    initial_state: ResearchAgentState = {
        "task_id": task_id,
        "topic": topic,
        "research_questions": research_questions,
        "search_queries": [],
        "document_ids": document_ids,
        "output_depth": output_depth,
        "plan": [],
        "retrieved_chunks": [],
        "extracted_findings": [],
        "contradictions": [],
        "information_gaps": [],
        "executive_summary": None,
        "comparative_analysis": None,
        "action_recommendations": None,
        "full_report": None,
        "citations": [],
        "logs": [],
        "iteration_count": 0,
        "status": "RUNNING",
        "error_message": None
    }

    try:
        current_state = dict(initial_state)
        # Stream intermediate graph state updates
        async for chunk in graph.astream(initial_state):
            for node_name, node_output in chunk.items():
                if isinstance(node_output, dict):
                    current_state.update(node_output)
                logs = node_output.get("logs", []) if isinstance(node_output, dict) else []
                for log_item in logs:
                    # Push to SSE queue
                    await queue.put({
                        "event": "step",
                        "data": log_item
                    })

                    # Persist log to SQLite agent_executions
                    async with AsyncSessionLocal() as session:
                        execution_rec = AgentExecution(
                            task_id=task_id,
                            step_number=log_item.get("step", 1),
                            node_name=node_name,
                            tool_name=log_item.get("tool"),
                            tool_output=json.dumps(log_item.get("data", {}), ensure_ascii=False),
                            thought_log=log_item.get("message")
                        )
                        session.add(execution_rec)
                        await session.commit()

        # Final state from graph execution without double invocation
        final_state = current_state

        # Persist final ResearchResult & Citations to SQLite
        async with AsyncSessionLocal() as session:
            # Update Task status
            t_res = await session.execute(select(ResearchTask).where(ResearchTask.id == task_id))
            task_rec = t_res.scalar_one_or_none()
            if task_rec:
                task_rec.status = "AWAITING_REVIEW"

            # Create or update Result
            result_rec = ResearchResult(
                task_id=task_id,
                executive_summary=final_state.get("executive_summary", ""),
                comparative_analysis=final_state.get("comparative_analysis", ""),
                action_recommendations=final_state.get("action_recommendations", ""),
                full_markdown_report=final_state.get("full_report", ""),
                contradictions="\n".join(final_state.get("contradictions", [])),
                information_gaps="\n".join(final_state.get("information_gaps", [])),
                review_status="DRAFT"
            )
            session.add(result_rec)
            await session.flush()

            # Insert citations
            citations_data = final_state.get("citations", [])
            for c in citations_data:
                cite_rec = Citation(
                    result_id=result_rec.id,
                    chunk_id=c.get("chunk_id"),
                    document_id=c.get("document_id") or document_ids[0],
                    citation_index=c.get("citation_index", 1),
                    page_number=c.get("page_number"),
                    quoted_snippet=c.get("quoted_snippet", ""),
                    claim_text=c.get("claim_text", "")
                )
                session.add(cite_rec)

            await session.commit()

        # Send completion event
        await queue.put({
            "event": "complete",
            "data": {
                "task_id": task_id,
                "status": "AWAITING_REVIEW",
                "message": "AI Agent 研究已完成，已生成報告初稿等待審閱！"
            }
        })

    except Exception as e:
        error_msg = str(e)
        print(f"[run_agent_task ERROR] Task {task_id} failed: {error_msg}", flush=True)
        async with AsyncSessionLocal() as session:
            t_res = await session.execute(select(ResearchTask).where(ResearchTask.id == task_id))
            task_rec = t_res.scalar_one_or_none()
            if task_rec:
                task_rec.status = "FAILED"
                task_rec.error_message = error_msg
            await session.commit()

        await queue.put({
            "event": "error",
            "data": {"message": f"Agent 執行中斷: {error_msg}"}
        })
