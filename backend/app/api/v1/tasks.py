import asyncio
import json
from typing import List, Optional, AsyncGenerator
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.db.models import ResearchTask, TaskDocumentRef, AgentExecution, ResearchResult
from app.agent.service import run_agent_task, get_task_queue

router = APIRouter(prefix="/tasks", tags=["Research Tasks"])

class StartTaskRequest(BaseModel):
    topic: str
    research_questions: List[str]
    document_ids: List[str]
    output_depth: str = "comprehensive"

class TaskResponse(BaseModel):
    id: str
    topic: str
    research_questions: List[str]
    output_depth: str
    status: str
    created_at: str

@router.post("/start")
async def start_research_task(
    req: StartTaskRequest,
    db: AsyncSession = Depends(get_db)
):
    """Create a new research task and launch the LangGraph agent in the background."""
    if not req.topic.strip():
        raise HTTPException(status_code=400, detail="請提供研究主題。")
    if not req.document_ids:
        raise HTTPException(status_code=400, detail="請至少勾選一份知識庫文件進行分析。")

    # Save Task to SQLite
    task = ResearchTask(
        topic=req.topic,
        research_questions="\n".join(req.research_questions),
        output_depth=req.output_depth,
        status="RUNNING"
    )
    db.add(task)
    await db.flush()

    # Link Document References
    for doc_id in req.document_ids:
        ref = TaskDocumentRef(task_id=task.id, document_id=doc_id)
        db.add(ref)

    await db.commit()
    await db.refresh(task)

    # Launch LangGraph Agent execution asynchronously in background
    asyncio.create_task(
        run_agent_task(
            task_id=task.id,
            topic=req.topic,
            research_questions=req.research_questions,
            document_ids=req.document_ids,
            output_depth=req.output_depth
        )
    )

    return {
        "message": "研究任務已成功啟動！",
        "task_id": task.id,
        "status": task.status
    }

@router.get("")
async def list_tasks(db: AsyncSession = Depends(get_db)):
    """List all research tasks sorted by creation date."""
    result = await db.execute(
        select(ResearchTask)
        .options(selectinload(ResearchTask.document_refs))
        .order_by(desc(ResearchTask.created_at))
    )
    tasks = result.scalars().all()

    return [
        {
            "id": t.id,
            "topic": t.topic,
            "research_questions": [q for q in t.research_questions.split("\n") if q.strip()],
            "output_depth": t.output_depth,
            "status": t.status,
            "document_count": len(t.document_refs),
            "created_at": t.created_at.isoformat()
        }
        for t in tasks
    ]

@router.get("/{task_id}")
async def get_task_detail(
    task_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get single task details including agent execution logs."""
    result = await db.execute(
        select(ResearchTask)
        .options(
            selectinload(ResearchTask.executions),
            selectinload(ResearchTask.result)
        )
        .where(ResearchTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="找不到指定任務。")

    executions = sorted(task.executions, key=lambda x: x.step_number)

    return {
        "id": task.id,
        "topic": task.topic,
        "research_questions": [q for q in task.research_questions.split("\n") if q.strip()],
        "output_depth": task.output_depth,
        "status": task.status,
        "created_at": task.created_at.isoformat(),
        "has_result": task.result is not None,
        "executions": [
            {
                "step": e.step_number,
                "node": e.node_name,
                "tool": e.tool_name,
                "message": e.thought_log,
                "created_at": e.created_at.isoformat()
            }
            for e in executions
        ]
    }

@router.get("/{task_id}/events")
async def stream_task_events(task_id: str):
    """
    SSE endpoint streaming real-time Agent thought steps and progress.
    """
    queue = get_task_queue(task_id)

    async def event_generator() -> AsyncGenerator[str, None]:
        # Send initial connection ping
        yield f"event: connected\ndata: {json.dumps({'task_id': task_id})}\n\n"

        while True:
            try:
                # Wait for next event with a heartbeat timeout
                event_item = await asyncio.wait_for(queue.get(), timeout=25.0)
                event_type = event_item.get("event", "message")
                data_str = json.dumps(event_item.get("data", {}), ensure_ascii=False)
                yield f"event: {event_type}\ndata: {data_str}\n\n"

                if event_type in ["complete", "error"]:
                    break
            except asyncio.TimeoutError:
                # Send heartbeat keep-alive
                yield ": keepalive\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

@router.delete("/{task_id}")
async def delete_task(
    task_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Delete a task and its execution history/results."""
    result = await db.execute(select(ResearchTask).where(ResearchTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="找不到指定任務。")

    await db.delete(task)
    await db.commit()
    return {"message": "任務紀錄已成功刪除。"}
