import asyncio
from app.db.session import engine
from app.db.models import Base

async def init_database():
    async with engine.begin() as conn:
        # Create all tables defined in models.py
        await conn.run_sync(Base.metadata.create_all)
        
        # Safe migrations for existing SQLite tables
        from sqlalchemy import text
        for migration_sql in (
            "ALTER TABLE research_tasks ADD COLUMN error_message TEXT",
            "ALTER TABLE document_chunks ADD COLUMN embedding_json TEXT",
        ):
            try:
                await conn.execute(text(migration_sql))
            except Exception:
                pass
    print("SQLite Database initialized successfully.")

if __name__ == "__main__":
    asyncio.run(init_database())
