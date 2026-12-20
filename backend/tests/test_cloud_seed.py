import asyncio
import tempfile
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.db.models import Citation, Document, ResearchResult
from app.tools.citation_checker import CitationChecker
import app.db.init_db as init_mod
import app.db.seed_demo as seed_mod
import app.db.session as sess_mod
import app.db.sync as sync_mod


async def run_cloud_seed_test():
    orig_storage = settings.STORAGE_DIR
    orig_upload = settings.UPLOAD_DIR
    orig_engine = sess_mod.engine
    orig_fac = sess_mod.AsyncSessionLocal

    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            settings.STORAGE_DIR = tmp_p / "storage"
            settings.UPLOAD_DIR = tmp_p / "storage" / "uploads"
            settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

            db_file = tmp_p / "test.db"
            db_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
            eng = create_async_engine(db_url)
            fac = async_sessionmaker(eng, expire_on_commit=False)

            sess_mod.engine = eng
            sess_mod.AsyncSessionLocal = fac
            init_mod.engine = eng
            sync_mod.AsyncSessionLocal = fac
            seed_mod.AsyncSessionLocal = fac

            await init_mod.init_database()
            await seed_mod.seed_demo_if_empty()

            async with fac() as s:
                docs = (await s.execute(select(Document))).scalars().all()
                res = (await s.execute(select(ResearchResult))).scalars().all()
                cites = (await s.execute(select(Citation))).scalars().all()

                raw = [
                    {
                        "citation_index": c.citation_index,
                        "chunk_id": c.chunk_id,
                        "document_id": c.document_id,
                        "page_number": c.page_number,
                        "quoted_snippet": c.quoted_snippet,
                        "claim_text": c.claim_text,
                    }
                    for c in cites
                ]
                verified = await CitationChecker.verify_citations(s, raw)
                print("SEEDED DOCS:", [d.filename for d in docs])
                print("SEEDED RESULTS:", len(res), "CITATIONS:", len(cites), "VERIFIED_COUNT:", sum(1 for v in verified if v.is_verified), "/", len(verified))

                assert len(docs) >= 3, f"Expected at least 3 sample docs, got {len(docs)}"
                assert len(res) == 3, f"Expected 3 demo results, got {len(res)}"
                assert len(cites) == 47, f"Expected 47 citations total, got {len(cites)}"
                assert sum(1 for v in verified if v.is_verified) >= 30, "Snapshot citations must verify cleanly!"

            await eng.dispose()
    finally:
        settings.STORAGE_DIR = orig_storage
        settings.UPLOAD_DIR = orig_upload
        sess_mod.engine = orig_engine
        sess_mod.AsyncSessionLocal = orig_fac
        init_mod.engine = orig_engine
        sync_mod.AsyncSessionLocal = orig_fac
        seed_mod.AsyncSessionLocal = orig_fac

    print("✓ Fresh Cloud Boot & Demo Seed Test PASSED!")


if __name__ == "__main__":
    asyncio.run(run_cloud_seed_test())
