import asyncio
import uuid
from app.db.init_db import init_database
from app.db.session import AsyncSessionLocal
from app.db.models import ResearchTask, Document, AgentExecution, ResearchResult, Citation
from app.agent.service import run_agent_task, get_task_queue
from sqlalchemy import select

async def run_agent_execution_test():
    await init_database()

    # Find the seeded document ID
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Document))
        docs = res.scalars().all()
        assert len(docs) > 0, "Seeded document must exist."
        doc_id = docs[0].id

        task_id = str(uuid.uuid4())
        task = ResearchTask(
            id=task_id,
            topic="Evaluating Local vs Cloud Models in AI Knowledge Workspace",
            research_questions="1. What are the pros and cons of local models?\n2. What is the privacy vs accuracy contradiction?",
            output_depth="comprehensive",
            status="RUNNING"
        )
        session.add(task)
        await session.commit()

    print(f"Starting test LangGraph Agent task: {task_id}")
    queue = get_task_queue(task_id)

    # Launch task in background
    task_coro = asyncio.create_task(
        run_agent_task(
            task_id=task_id,
            topic="Evaluating Local vs Cloud Models in AI Knowledge Workspace",
            research_questions=[
                "What are the pros and cons of local models?",
                "What is the privacy vs accuracy contradiction?"
            ],
            document_ids=[doc_id],
            output_depth="comprehensive"
        )
    )

    # Listen to SSE events from the queue
    events_received = []
    while True:
        event = await queue.get()
        events_received.append(event)
        event_type = event.get("event")
        data = event.get("data", {})
        if event_type == "step":
            print(f"  [Step {data.get('step')}] Node: {data.get('node')} | Message: {data.get('message')}")
        elif event_type == "complete":
            print(f"  [Complete] {data.get('message')}")
            break
        elif event_type == "error":
            raise RuntimeError(f"Agent failed: {data.get('message')}")

    await task_coro

    # Verify database persistence
    async with AsyncSessionLocal() as session:
        t_res = await session.execute(select(ResearchTask).where(ResearchTask.id == task_id))
        saved_task = t_res.scalar_one()
        assert saved_task.status == "AWAITING_REVIEW", f"Expected AWAITING_REVIEW, got {saved_task.status}"

        # Verify execution logs
        e_res = await session.execute(
            select(AgentExecution).where(AgentExecution.task_id == task_id)
        )
        logs = e_res.scalars().all()
        assert len(logs) >= 5, f"Expected at least 5 execution steps, got {len(logs)}"
        print(f"✓ AgentExecution records verified in SQLite: {len(logs)} steps saved.")

        # Verify research result
        r_res = await session.execute(
            select(ResearchResult).where(ResearchResult.task_id == task_id)
        )
        result = r_res.scalar_one_or_none()
        assert result is not None, "ResearchResult must be persisted."
        assert len(result.full_markdown_report) > 0
        print(f"✓ ResearchResult verified: Report length {len(result.full_markdown_report)} characters.")

        # Verify citations
        c_res = await session.execute(
            select(Citation).where(Citation.result_id == result.id)
        )
        cites = c_res.scalars().all()
        assert len(cites) > 0, "Citations must be persisted."
        print(f"✓ Citations verified: {len(cites)} citations successfully saved.")

    print("All Phase 5 LangGraph Agent Tests PASSED!")

if __name__ == "__main__":
    asyncio.run(run_agent_execution_test())
