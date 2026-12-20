# AI Knowledge Workspace（AI 個人知識工作站）

以 **LangGraph 自主型 AI Agent** 為核心的本地優先（Local-First）個人知識管理與深度研究分析平台。  
系統協助使用者集中保存多篇中英文文獻（PDF / DOCX / TXT），透過**語意＋關鍵詞混合檢索**與**論文首尾骨架掃描**，自動規劃研究步驟、跨文獻比較觀點與矛盾缺口，並產出**嚴格原始來源引用（100% Grounding & Citation Verification）**的結構化深度報告、互動式知識圖譜與可溯源追問對話。

---

## 核心特色與技術亮點

1. **集中管理與精準頁碼解析（Knowledge Base）**
   - 支援文字型 PDF（PyMuPDF 精準保留頁碼）、DOCX、TXT / Markdown 上傳與自動目錄同步。
   - 滑動視窗切塊並保存 `chunk_index`、`page_number` 與字元偏移量，前端提供側邊抽屜預覽各頁切塊與單檔 AI 智能摘要。
2. **中英跨語言混合檢索 ＋ 論文結構骨架掃描（Hybrid Retrieval + Skeleton Scan）**
   - **語意向量＋詞彙混合計分**：結合 Google `gemini-embedding-001`（768 維 L2 正規化向量，快取於 SQLite）與改進版詞彙計分（中文停用字過濾 + 2～3 字詞 n-gram + BM25 飽和權重）。
   - **雜訊降權與保底配額**：自動降權目錄頁（leader dots）、極短碎片與純 `References` 參考文獻尾段，並確保多選文獻時每份文件皆具備檢索配額。
   - **論文骨架掃描**：固定納入每篇論文的開頭（Title / Abstract / Introduction）與參考文獻前的總結段（Discussion / Conclusion / Future Directions），避免長論文遺漏核心主張與未來研究方向。
3. **單一 Agent 五階段自主工作流（LangGraph StateGraph）**
   - **PlanNode**：讀取已選文獻檔名，生成保留原意的研究子問題與**中英文雙語檢索關鍵詞**。
   - **RetrieveNode**：結合雙語查詢與骨架掃描，依產出深度（`quick` / `comparative` / `comprehensive`）動態配給切塊預算，透過 **SSE（Server-Sent Events）** 即時推播至前端。
   - **ExtractNode**：分批檢索並萃取出繁體中文論點與**逐字連續原文引文（Verbatim Quote）**，並在 Python 端自動校對回填真實 `chunk_id` 與頁碼。
   - **AnalyzeContradictionsNode**：跨文獻比較共識、技術取捨權衡、矛盾點與資訊缺口。
   - **SynthesizeNode**：依指定深度整合寫作（`comprehensive` 深度模式支援純 Markdown 擴寫機制），若無可用依據則誠實拒答，嚴禁捏造引用。
4. **嚴格禁止捏造來源與雙向查證（`CitationChecker` + Inspector）**
   - 內建程式碼級字串匹配驗證（`difflib` 比對 SQLite 原始 Chunk），計算 `EXACT` / `HIGH_CONFIDENCE` / `LOW_CONFIDENCE` 與匹配分數。
   - 報告中每個 `[1]`、`[2]` 標籤皆可點擊，右側 **Citation Inspector** 即刻顯示原始文件名稱、頁碼、逐字引文與驗證狀態。
5. **研究成果三位一體互動介面（支援多份歷史報告切換）**
   - **📄 詳細報告**：支援執行摘要、跨文獻比較表、矛盾與缺口卡片、線上編輯、Markdown 複製/匯出、**Human-in-the-Loop** 審閱確認入庫，以及右上角**歷史報告下拉切換**（與任務歷史聯動跳轉）。
   - **🧠 知識圖譜（React Flow `@xyflow/react`）**：將研究核心、引用依據、`⚠️ 矛盾觀點`、`❓ 資訊缺口`、`💡 行動建議` 轉化為可拖曳、縮放與 MiniMap 導覽之互動網絡圖；點擊藍色引文節點可直接跳轉查證原文。
   - **💬 深度追問對話（Research Copilot）**：針對當前研究報告開啟多輪追問，自動依據報告脈絡推薦追問方向，回答強制鎖定知識庫並附帶可點擊查對之原始片段與頁碼。
6. **防禦性設計與 API 容錯機制**
   - **防禦 Prompt Injection**：所有文獻內容皆以 `<untrusted_document_content>`／`<untrusted_document_context>` 隔離並附加安全前導指令（`SYSTEM_SECURITY_PREAMBLE`）。
   - **高可用 LLM 適配層**：支援 **Google Gemini**、**OpenAI-compatible**、**本機 Ollama** 與離線 **Mock 模式**；Gemini 適配器內建 HTTP `503` / `429` 重試與跨模型自動備援鏈（`gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `gemini-3-flash-preview`），Embedding 亦具備 `429` 冷卻熔斷降級機制。

---

## 系統流程與架構

```mermaid
flowchart LR
    Docs["📄 知識庫文獻<br/>PDF / DOCX / TXT"] --> Parse["解析與切塊<br/>PyMuPDF / python-docx"]
    Parse --> DB[("SQLite<br/>chunks + 768d vectors")]

    User["👤 研究主題 & 問題"] --> Plan["1. PlanNode<br/>雙語關鍵詞規劃"]
    Plan --> Ret["2. RetrieveNode<br/>混合語意檢索 + 骨架掃描"]
    DB --> Ret
    Ret --> Ext["3. ExtractNode<br/>事實與逐字引文抽取"]
    Ext --> Contra["4. AnalyzeContradictionsNode<br/>跨文獻矛盾 & 缺口"]
    Contra --> Synth["5. SynthesizeNode<br/>深度報告 & [N] 引用編織"]

    Synth --> Check["CitationChecker<br/>代碼級引文核實"]
    Check --> UI1["📄 詳細報告 & Inspector"]
    Check --> UI2["🧠 React Flow 知識圖譜"]
    Check --> UI3["💬 Research Copilot 追問"]
```

---

## 技術棧規格

| 層級 | 採用技術 |
| :--- | :--- |
| **前端 (Frontend)** | React 19, TypeScript, Vite 8, Tailwind CSS v4, `@xyflow/react` (React Flow), Lucide React, Axios |
| **後端 (Backend)** | Python 3.12+, FastAPI, Pydantic v2, Uvicorn, HTTPX, NumPy |
| **Agent 框架** | LangGraph (`StateGraph`), LangChain Core |
| **資料庫 (Database)** | SQLite + SQLAlchemy 2.0 Async (`aiosqlite`) |
| **文件解析** | PyMuPDF (`fitz`), `python-docx`, UTF-8 原生串流 |
| **LLM 與向量檢索** | Google Gemini API（`gemini-3.5-flash-lite` 等備援鏈、`gemini-embedding-001`）、OpenAI-compatible、Ollama、Mock |

---

## 專案目錄結構

```text
AI_Knowledge_Workspace/
├── backend/
│   ├── main.py                    # FastAPI 進入點與靜態資源掛載
│   ├── requirements.txt           # 後端 Python 依賴清單
│   ├── app/
│   │   ├── agent/                 # LangGraph StateGraph (graph.py, nodes.py, state.py, service.py)
│   │   ├── api/v1/                # REST & SSE API (documents, tasks, results, tools, settings)
│   │   ├── core/                  # config.py 環境設定、security.py Prompt Injection 防護
│   │   ├── db/                    # models.py, init_db.py, sync.py, seed_demo.py
│   │   ├── llm/                   # LLM 適配層 (gemini/openai/ollama/mock) 與 embeddings.py
│   │   ├── parsers/               # PDF / DOCX / TXT 解析與 TextChunker
│   │   └── tools/                 # retriever.py, extractor.py, summarizer.py, citation_checker.py
│   ├── sample_docs/               # 雲端啟動自動載入之範例文件與 demo_snapshot.json
│   └── tests/                     # 單元、工具、容錯與雲端初始化測試套件
├── frontend/
│   ├── package.json
│   └── src/
│       ├── api/client.ts          # API 請求與型別定義
│       ├── components/            # KnowledgeGraphView, ResearchChatCopilot, SettingsModal
│       └── pages/                 # Dashboard, KnowledgeBase, ResearchWorkspace, ResearchResults, TaskHistory
├── docs/
│   ├── FEATURE_PROPOSALS.md       # 擴充功能規劃與進度紀錄
│   ├── presentation_template.html # 16:9 專案簡報 HTML 範本（可匯出 PDF）
│   ├── sample_report_airlines.md  # 實測報告：華航 vs. 星宇運送條款比較
│   ├── sample_report_tx_quant.md  # 實測報告：深度學習與另類資料台指期策略
│   └── sample_report_2024_KM.md   # 實測報告：2024 生成式 AI 企業知識管理
├── .env.example                   # 環境變數範本（不含真實金鑰）
├── render.yaml                    # Render Web Service 一鍵部署設定
├── start_all.bat                  # Windows 一鍵啟動前後端腳本
├── start_backend.bat
├── start_frontend.bat
├── AGENTS.md                      # AI Agent 開發規範與架構合約
└── README.md
```

---

## 快速開始（從零安裝與啟動指引）

### 環境需求
- **Python**: 3.10 以上（建議 3.12）
- **Node.js**: 18 以上（含 `npm`）

### 1. 複製專案並設定環境變數
```bash
git clone <你的-GitHub-Repo-網址>
cd AI_Knowledge_Workspace
```
複製 `.env.example` 為 `.env`：
```powershell
copy .env.example .env
```
編輯 `.env`：
- 若想離線免費體驗完整介面與測試流程，保持 `LLM_PROVIDER="mock"` 即可。
- 若要啟用真實 AI 研究分析與跨語言向量檢索，請將 `LLM_PROVIDER` 設為 `"gemini"` 並填入您的 `GEMINI_API_KEY`（也可啟動後在網頁右上角「模型設定」介面直接配置與測試連線）。

### 2. 安裝後端依賴並初始化資料庫
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt

# 初始化 SQLite 資料表
cd backend
python -m app.db.init_db
cd ..
```

### 3. 安裝前端依賴
```powershell
cd frontend
npm install
cd ..
```

### 4. 啟動系統

#### 方式 A：Windows 一鍵啟動
雙擊根目錄下的 [`start_all.bat`](start_all.bat)，會自動開啟後端（`http://127.0.0.1:8000`）與前端（`http://localhost:5173`）並打開瀏覽器。

#### 方式 B：手動分別啟動
**終端機 1（後端 FastAPI）：**
```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "backend"
uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```
- 健康檢查：`http://127.0.0.1:8000/api/health`
- Swagger API 文件：`http://127.0.0.1:8000/docs`

**終端機 2（前端 React + Vite）：**
```powershell
cd frontend
npm run dev
```
- 瀏覽器開啟：`http://localhost:5173`

### ☁️ 雲端一鍵部署（Render Web Service）
專案已內建 [`render.yaml`](render.yaml) 與首次啟動自動載入範例知識庫機制（[`backend/sample_docs/`](backend/sample_docs/) 內含 3 份中英文示範文獻與預設示範報告，其中 `Sun et al. (2024)` 係依 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 開放授權引用）：
1. 在 [Render](https://render.com) 建立 **New → Blueprint**（或 **Web Service**），連結本 GitHub Repo。
2. 若手動建立 Web Service，填入以下設定：
   - **Build Command**: `pip install -r backend/requirements.txt && cd frontend && npm install --include=dev && npm run build`
   - **Start Command**: `PYTHONPATH=backend uvicorn main:app --app-dir backend --host 0.0.0.0 --port $PORT`
   - **Environment Variables**: 設定 `LLM_PROVIDER=gemini`、`GEMINI_MODEL=gemini-3.5-flash-lite`、`GEMINI_API_KEY=<你的金鑰>`
3. 部署完成後，FastAPI 會自動掛載 `frontend/dist` 靜態頁面並提供完整 `/api` 服務。*(註：Render 免費版閒置 15 分鐘會休眠，首次打開約需等待 30～50 秒喚醒。)*

---

## 測試與驗證

```powershell
# 後端測試（於 backend 目錄下執行）
cd backend
..\.venv\Scripts\python.exe -m tests.test_parsers
..\.venv\Scripts\python.exe -m tests.test_hybrid_retrieval
..\.venv\Scripts\python.exe -m tests.test_gemini_retry
..\.venv\Scripts\python.exe -m tests.test_cloud_seed
..\.venv\Scripts\python.exe -m tests.test_tools

# 前端 TypeScript 與建置檢查（於 frontend 目錄下執行）
cd ..\frontend
npm run build
```

---

## 介面預覽與實測研究報告範例

- 📄 **實測研究報告範例 1（可直接於 GitHub 線上閱讀）**：[中華航空與星宇航空國際航線旅客及行李運送條款之權益比較與差異分析（含 18 筆來源查證與 2 輪深度追問紀錄）](docs/sample_report_airlines.md)
- 📄 **實測研究報告範例 2（可直接於 GitHub 線上閱讀）**：[深度學習與另類資料應用於台指期量化交易策略之技術效益、法規遵循與風險權衡分析（含 16 筆跨文獻來源查證）](docs/sample_report_tx_quant.md)
- 📄 **實測研究報告範例 3（可直接於 GitHub 線上閱讀）**：[2024年 生成式 AI 在企業知識管理的架構與挑戰（含 13 筆來源查證與深度追問紀錄）](docs/sample_report_2024_KM.md)
- 🎞️ **專案簡報範本**：[`docs/presentation_template.html`](docs/presentation_template.html)（支援拖曳插入系統截圖並一鍵列印匯出 16:9 簡報 PDF）

---

## 開發階段紀錄

- [x] **第一階段**：專案分析、架構規劃與開發合約制定（`AGENTS.md`）
- [x] **第二階段**：基礎架構搭建（FastAPI + SQLite ORM + React Vite + 健康檢查）
- [x] **第三階段**：文件管理與解析管線（PDF / DOCX / TXT 上傳、頁碼切塊與抽屜預覽）
- [x] **第四階段**：LLM 介面抽象與分析工具基礎（Gemini / OpenAI / Ollama / Mock）
- [x] **第五階段**：LangGraph Agent 核心引擎（StateGraph 自主規劃、SSE 即時日誌推播）
- [x] **第六階段**：跨文獻比對、矛盾缺口挖掘、`CitationChecker` 嚴格核實與審閱入庫
- [x] **第七階段**：系統整合測試與介面打磨
- [x] **進階擴充 01**：互動式知識圖譜可視化（React Flow）
- [x] **進階擴充 03**：深度追問對話（Research Copilot）
- [x] **檢索與分析強化**：Gemini Embedding 跨語言混合檢索、論文首尾骨架掃描、503/429 自動容錯與長篇報告擴寫
- [x] **雲端部署與歷史檢視完善**：Render 一鍵部署（預載 3 份示範文獻與 3 份實測報告快照）、工作區草稿保存與歷史報告切換下拉選單
