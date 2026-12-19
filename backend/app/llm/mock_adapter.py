import re
import json
from typing import Optional, Type, get_origin, get_args
from pydantic import BaseModel
from app.llm.base import BaseLLMClient, T

class MockLLMClient(BaseLLMClient):
    """
    Mock LLM client for testing, local offline verification, and fallback scenarios.
    """
    def __init__(self, model_name: str = "mock-model"):
        self.model_name = model_name

    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None, 
        temperature: float = 0.2
    ) -> str:
        return f"[Mock Summary] Based on provided documents, the core finding is verified. Prompt excerpt: {prompt[:80]}..."

    async def generate_structured(
        self, 
        prompt: str, 
        schema: Type[T], 
        system_prompt: Optional[str] = None,
        temperature: float = 0.1
    ) -> T:
        # Check if prompt contains untrusted document context blocks
        doc_matches = re.findall(
            r'<untrusted_document_context filename="([^"]*)"(?: page="(\d+)")?(?: chunk_id="([^"]*)")?>\s*([\s\S]*?)\s*</untrusted_document_context>',
            prompt
        )

        mock_data = {}
        for field_name, field_info in schema.model_fields.items():
            field_type = field_info.annotation
            origin = get_origin(field_type)

            if origin is list:
                inner_args = get_args(field_type)
                inner_type = inner_args[0] if inner_args else str

                # If inner type is a BaseModel (e.g. ExtractedPoint)
                if isinstance(inner_type, type) and issubclass(inner_type, BaseModel):
                    items = []
                    if doc_matches:
                        for filename, page_str, chunk_id, content in doc_matches[:2]:
                            page_num = int(page_str) if page_str else 1
                            # Extract a verbatim quote of 30-60 chars from the actual chunk content
                            content_clean = content.strip()
                            words = content_clean.split()
                            quote_sample = " ".join(words[:min(10, len(words))]) if words else content_clean[:40]

                            item = {
                                "claim": f"針對問題之核心論述，文獻指出：{quote_sample}",
                                "quoted_snippet": quote_sample,
                                "page_number": page_num,
                                "chunk_id": chunk_id or "mock-chunk-id",
                                "filename": filename or "sample.pdf"
                            }
                            items.append(item)
                    else:
                        items.append({
                            "claim": "分析顯示系統具備自主規劃與引用查證特性。",
                            "quoted_snippet": "自主規劃與引用查證",
                            "page_number": 1,
                            "chunk_id": "mock-chunk-1",
                            "filename": "sample.pdf"
                        })
                    mock_data[field_name] = items
                else:
                    mock_data[field_name] = [
                        "文獻一致指出多文件架構核心為自主工作流編排 [1]。",
                        "實證分析顯示本地模型與雲端端點在隱私與精準度上具有不同權衡 [2]。"
                    ]
            elif field_type == int:
                mock_data[field_name] = 1
            elif field_type == float:
                mock_data[field_name] = 0.95
            elif field_type == bool:
                mock_data[field_name] = True
            elif field_type == str:
                if "report" in field_name:
                    mock_data[field_name] = (
                        "# AI Knowledge Workspace 整合研究報告\n\n"
                        "## 一、核心摘要\n"
                        "本研究針對自主 AI 代理之知識整合架構進行深度評析 [1]。\n\n"
                        "## 二、跨文獻觀點比對與矛盾分析\n"
                        "跨文獻分析顯示，本地模型提供最高隱私保障，但在複雜多步呼叫時準確率有其挑戰 [2]。"
                    )
                else:
                    mock_data[field_name] = f"針對研究主題之分析顯示，核心論述已獲文獻佐證 [1]。"
            else:
                mock_data[field_name] = f"Mock {field_name}"

        return schema.model_validate(mock_data)
