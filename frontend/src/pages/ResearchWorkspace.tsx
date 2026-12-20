import React, { useState, useEffect, useRef } from 'react';
import { 
  Sparkles, 
  Layers, 
  AlertCircle, 
  CheckCircle2, 
  RefreshCw, 
  ArrowRight, 
  Brain, 
  Search, 
  FileText, 
  Check,
  Upload
} from 'lucide-react';
import { getDocuments, startResearchTask, uploadDocuments } from '../api/client';
import type { DocumentItem } from '../types/document';
import type { PageId } from '../components/layout/Navbar';

interface ResearchWorkspaceProps {
  onNavigate?: (page: PageId, taskId?: string) => void;
  onOpenSettings?: () => void;
  llmProvider?: string;
}

interface StepLog {
  step: number;
  node: string;
  tool?: string;
  message: string;
  timestamp: string;
}

const DEFAULT_TOPIC = '2024年 生成式 AI 在企業知識管理的架構與挑戰';
const DEFAULT_QUESTIONS =
  '1. 不同的知識管理架構在檢索精準度上有何優劣？\n2. 本機模型與雲端 API 在隱私與精準度上存在哪些衝突矛盾？\n3. 目前尚有哪些未被解決的研究資訊缺口？';

export const ResearchWorkspace: React.FC<ResearchWorkspaceProps> = ({ 
  onNavigate,
  onOpenSettings,
  llmProvider = 'mock'
}) => {
  const [topic, setTopic] = useState<string>(() => {
    const saved = localStorage.getItem('akw_draft_topic');
    return saved !== null ? saved : DEFAULT_TOPIC;
  });
  const [questions, setQuestions] = useState<string>(() => {
    const saved = localStorage.getItem('akw_draft_questions');
    return saved !== null ? saved : DEFAULT_QUESTIONS;
  });
  const [depth, setDepth] = useState<string>(() => {
    return localStorage.getItem('akw_draft_depth') || 'comprehensive';
  });

  useEffect(() => {
    localStorage.setItem('akw_draft_topic', topic);
  }, [topic]);

  useEffect(() => {
    localStorage.setItem('akw_draft_questions', questions);
  }, [questions]);

  useEffect(() => {
    localStorage.setItem('akw_draft_depth', depth);
  }, [depth]);
  
  // Available documents from Knowledge Base
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(false);

  // Execution state
  const [isExecuting, setIsExecuting] = useState(false);
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const [logs, setLogs] = useState<StepLog[]>([]);
  const [isCompleted, setIsCompleted] = useState(false);
  const [executionError, setExecutionError] = useState<string | null>(null);

  const eventSourceRef = useRef<EventSource | null>(null);
  const logsEndRef = useRef<HTMLDivElement | null>(null);
  const quickUploadRef = useRef<HTMLInputElement | null>(null);
  const [quickUploading, setQuickUploading] = useState(false);

  const handleQuickUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    try {
      setQuickUploading(true);
      const newDocs = await uploadDocuments(Array.from(files));
      setDocuments((prev) => [...newDocs, ...prev.filter((d) => !newDocs.some((nd) => nd.id === d.id))]);
      setSelectedDocIds((prev) => [...prev, ...newDocs.map((nd) => nd.id)]);
    } catch (e) {
      console.error('Quick upload failed:', e);
      alert('上傳文獻失敗。');
    } finally {
      setQuickUploading(false);
      if (quickUploadRef.current) quickUploadRef.current.value = '';
    }
  };

  // Load documents
  useEffect(() => {
    setLoadingDocs(true);
    getDocuments()
      .then((docs) => {
        setDocuments(docs);
        // Default select all available documents
        setSelectedDocIds(docs.map((d) => d.id));
      })
      .catch((err) => console.error('Failed to load docs:', err))
      .finally(() => setLoadingDocs(false));
  }, []);

  // Auto-scroll logs
  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  // Clean up SSE on unmount
  useEffect(() => {
    return () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
    };
  }, []);

  const toggleDocSelection = (id: string) => {
    setSelectedDocIds((prev) => 
      prev.includes(id) ? prev.filter((dId) => dId !== id) : [...prev, id]
    );
  };

  const handleSelectAll = () => {
    if (selectedDocIds.length === documents.length) {
      setSelectedDocIds([]);
    } else {
      setSelectedDocIds(documents.map((d) => d.id));
    }
  };

  const handleStartTask = async () => {
    if (!topic.trim()) return;
    if (selectedDocIds.length === 0) {
      alert('請至少勾選一份知識庫文件作為分析來源。');
      return;
    }

    const questionList = questions
      .split('\n')
      .map((q) => q.trim())
      .filter((q) => q.length > 0);

    try {
      setIsExecuting(true);
      setIsCompleted(false);
      setExecutionError(null);
      setLogs([]);

      const res = await startResearchTask({
        topic,
        research_questions: questionList,
        document_ids: selectedDocIds,
        output_depth: depth,
      });

      const taskId = res.task_id;
      setActiveTaskId(taskId);

      // Connect to SSE event stream
      const sseUrl = `/api/v1/tasks/${taskId}/events`;
      const eventSource = new EventSource(sseUrl);
      eventSourceRef.current = eventSource;
      let hasCompleted = false;

      eventSource.addEventListener('step', (event: MessageEvent) => {
        try {
          const data = JSON.parse(event.data);
          setLogs((prev) => [...prev, data]);
        } catch (e) {
          console.error('Error parsing SSE step data:', e);
        }
      });

      eventSource.addEventListener('complete', () => {
        hasCompleted = true;
        setIsExecuting(false);
        setIsCompleted(true);
        eventSource.close();
      });

      eventSource.addEventListener('error', (event: Event) => {
        if (hasCompleted) return;
        console.error('SSE connection error:', event);
        eventSource.close();
        setIsExecuting(false);
        
        // Check if server pushed custom error payload
        const msgEvent = event as MessageEvent;
        if (msgEvent.data) {
          try {
            const errData = JSON.parse(msgEvent.data);
            setExecutionError(errData.message || 'Agent 執行過程發生錯誤。');
            return;
          } catch {
            setExecutionError(String(msgEvent.data));
            return;
          }
        }
        setExecutionError('任務執行失敗或連線中斷。請檢查模型設定或金鑰有效性。');
      });

    } catch (err: unknown) {
      console.error('Failed to start task:', err);
      const msg = err instanceof Error ? err.message : '啟動任務失敗。';
      setExecutionError(msg);
      setIsExecuting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-xl font-bold text-slate-900 tracking-tight">AI 研究工作區</h2>
        <p className="text-sm text-slate-500">
          設定研究主題與問題，由單一 Agent 自主規劃步驟、調用工具閱讀多份文獻，比對觀點並產出嚴格溯源的研究報告。
        </p>
      </div>

      {/* Global Execution Error Banner */}
      {executionError && (
        <div className="bg-rose-50 border border-rose-200 rounded-xl p-4 flex items-start justify-between text-xs text-rose-800 shadow-xs animate-in fade-in">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold text-rose-900 mb-0.5">研究任務執行中斷：</div>
              <div className="leading-relaxed">{executionError}</div>
            </div>
          </div>
          <button 
            onClick={() => setExecutionError(null)} 
            className="text-rose-500 hover:text-rose-700 font-bold p-1 cursor-pointer"
          >
            ✕
          </button>
        </div>
      )}

      {/* Main Grid or Execution Dashboard */}
      {!isExecuting && !isCompleted ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left 2 Cols: Task Config Form */}
          <div className="lg:col-span-2 space-y-5">
            {/* Research Topic */}
            <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-xs space-y-3">
              <div className="flex items-center justify-between">
                <label className="block text-sm font-semibold text-slate-800">
                  研究主題 (Research Topic)
                </label>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setTopic(DEFAULT_TOPIC);
                      setQuestions(DEFAULT_QUESTIONS);
                    }}
                    className="text-xs text-indigo-600 hover:text-indigo-800 hover:underline cursor-pointer"
                  >
                    填入範例
                  </button>
                  <span className="text-slate-300">|</span>
                  <button
                    type="button"
                    onClick={() => {
                      setTopic('');
                      setQuestions('');
                    }}
                    className="text-xs text-slate-500 hover:text-rose-600 hover:underline cursor-pointer"
                  >
                    清空
                  </button>
                </div>
              </div>
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="例如：2024年 生成式 AI 在企業知識管理的落地架構與挑戰"
                className="w-full px-3.5 py-2.5 text-sm rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500"
              />
            </div>

            {/* Research Questions */}
            <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-xs space-y-3">
              <label className="block text-sm font-semibold text-slate-800">
                具體研究問題 (Specific Research Questions，每行一個)
              </label>
              <textarea
                rows={4}
                value={questions}
                onChange={(e) => setQuestions(e.target.value)}
                placeholder="例如：&#10;1. 不同的架構方案在檢索精準度上有何異同？&#10;2. 文獻中對於隱私保護與 Token 成本控制存在哪些矛盾主張？&#10;3. 目前尚有哪些未被解決的技術缺口？"
                className="w-full px-3.5 py-2.5 text-sm rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 resize-none"
              />
            </div>

            {/* Output Depth Selection */}
            <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-xs space-y-3">
              <label className="block text-sm font-semibold text-slate-800">
                預期產出深度 (Output Depth)
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {[
                  { id: 'quick', title: '快速整理型', desc: '摘要、關鍵要點與快速條列結論' },
                  { id: 'comparative', title: '觀點比較型', desc: '跨文件比較矩陣、共識與分歧分析' },
                  { id: 'comprehensive', title: '深度研究型 (推薦)', desc: '摘要、比較、矛盾、資訊缺口與完整報告' },
                ].map((opt) => (
                  <div
                    key={opt.id}
                    onClick={() => setDepth(opt.id)}
                    className={`p-3.5 rounded-lg border cursor-pointer transition-all ${
                      depth === opt.id
                        ? 'border-indigo-600 bg-indigo-50/50 ring-1 ring-indigo-500'
                        : 'border-slate-200 hover:border-slate-300'
                    }`}
                  >
                    <div className="font-medium text-xs text-slate-900">{opt.title}</div>
                    <div className="text-[11px] text-slate-500 mt-1 leading-normal">{opt.desc}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Right 1 Col: Document Selection & Launch */}
          <div className="space-y-5">
            <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-sm text-slate-900 flex items-center gap-2">
                  <Layers className="w-4 h-4 text-indigo-600" />
                  勾選分析文獻來源
                </h3>
                <div className="flex items-center gap-2">
                  <input
                    type="file"
                    ref={quickUploadRef}
                    onChange={(e) => handleQuickUpload(e.target.files)}
                    multiple
                    accept=".pdf,.docx,.doc,.txt,.md"
                    className="hidden"
                  />
                  <button
                    onClick={() => quickUploadRef.current?.click()}
                    disabled={quickUploading}
                    className="text-xs text-indigo-600 hover:text-indigo-800 font-medium flex items-center gap-1 cursor-pointer"
                  >
                    <Upload className="w-3 h-3" />
                    {quickUploading ? '上傳中...' : '即時上傳'}
                  </button>
                  {documents.length > 0 && (
                    <>
                      <span className="text-slate-300">|</span>
                      <button
                        onClick={handleSelectAll}
                        className="text-xs text-slate-500 hover:text-slate-800 font-medium cursor-pointer"
                      >
                        {selectedDocIds.length === documents.length ? '取消全選' : '全選'}
                      </button>
                    </>
                  )}
                </div>
              </div>

              {loadingDocs ? (
                <div className="py-6 text-center text-slate-400 text-xs">載入知識庫文件中...</div>
              ) : documents.length === 0 ? (
                <div className="border border-slate-200 rounded-lg p-4 text-center text-slate-400 text-xs">
                  知識庫目前為空。請先前往「知識庫管理」上傳 PDF 或 DOCX 文件。
                </div>
              ) : (
                <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                  {documents.map((doc) => {
                    const isSelected = selectedDocIds.includes(doc.id);
                    return (
                      <div
                        key={doc.id}
                        onClick={() => toggleDocSelection(doc.id)}
                        className={`p-2.5 rounded-lg border text-xs flex items-center justify-between cursor-pointer transition-all ${
                          isSelected
                            ? 'border-indigo-500 bg-indigo-50/40 text-indigo-950 font-medium'
                            : 'border-slate-200 text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        <div className="flex items-center gap-2 truncate pr-2">
                          <div
                            className={`w-4 h-4 rounded border flex items-center justify-center shrink-0 ${
                              isSelected
                                ? 'bg-indigo-600 border-indigo-600 text-white'
                                : 'border-slate-300 bg-white'
                            }`}
                          >
                            {isSelected && <Check className="w-3 h-3 stroke-[3]" />}
                          </div>
                          <span className="truncate" title={doc.filename}>{doc.filename}</span>
                        </div>
                        <span className="text-[10px] text-slate-400 font-mono shrink-0">
                          {doc.chunk_count} 塊
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}

              <div className="bg-amber-50 border border-amber-200/80 rounded-lg p-3 flex items-start gap-2 text-xs text-amber-800">
                <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <span>所有分析 100% 來自您勾選的文件，系統嚴格禁止捏造虛假來源。</span>
              </div>

              {/* Active LLM Engine Indicator */}
              <div className="flex items-center justify-between text-xs text-slate-600 bg-slate-50 px-3.5 py-2.5 rounded-lg border border-slate-200/80">
                <span className="flex items-center gap-1.5">
                  <Brain className="w-3.5 h-3.5 text-indigo-600" />
                  運算模型：<strong className="font-mono text-indigo-600 uppercase font-semibold">{llmProvider}</strong>
                </span>
                {onOpenSettings && (
                  <button
                    type="button"
                    onClick={onOpenSettings}
                    className="text-xs text-indigo-600 hover:text-indigo-800 font-medium cursor-pointer hover:underline"
                  >
                    變更引擎 ⚙
                  </button>
                )}
              </div>

              <button 
                onClick={handleStartTask}
                disabled={!topic.trim() || selectedDocIds.length === 0}
                className="w-full py-2.5 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:bg-slate-200 disabled:text-slate-400 text-white font-medium text-sm transition-all flex items-center justify-center gap-2 shadow-sm cursor-pointer disabled:cursor-not-allowed"
              >
                <Sparkles className="w-4 h-4" />
                啟動 AI Agent 自主研究
              </button>
            </div>
          </div>
        </div>
      ) : (
        /* Real-time Agent Execution Dashboard */
        <div className="bg-white rounded-2xl border border-slate-200/80 p-8 shadow-sm space-y-6">
          {/* Header Status */}
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-100 pb-5">
            <div>
              <div className="flex items-center gap-2">
                <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold ${
                  isCompleted 
                    ? 'bg-emerald-50 text-emerald-700' 
                    : 'bg-indigo-50 text-indigo-700'
                }`}>
                  {isCompleted ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                  ) : (
                    <RefreshCw className="w-3.5 h-3.5 animate-spin text-indigo-600" />
                  )}
                  {isCompleted ? '研究任務分析完成' : 'AI Agent 自主執行中...'}
                </span>
                <span className="text-xs text-slate-400 font-mono">
                  Task ID: {activeTaskId?.slice(0, 8)}
                </span>
              </div>
              <h3 className="text-lg font-bold text-slate-900 mt-2">
                {topic}
              </h3>
            </div>

            {isCompleted && (
              <button
                onClick={() => onNavigate && onNavigate('results', activeTaskId || undefined)}
                className="inline-flex items-center gap-2 px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-medium text-sm rounded-lg shadow-sm transition-all cursor-pointer"
              >
                查看研究成果與來源查證
                <ArrowRight className="w-4 h-4" />
              </button>
            )}
          </div>

          {/* Error Banner */}
          {executionError && (
            <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800">
              {executionError}
            </div>
          )}

          {/* Stepper Pipeline Overview */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 py-2">
            {[
              { id: 'PlanNode', title: '1. 研究規劃', icon: Brain },
              { id: 'RetrieveNode', title: '2. 文獻檢索', icon: Search },
              { id: 'ExtractNode', title: '3. 事實抽取', icon: FileText },
              { id: 'AnalyzeContradictionsNode', title: '4. 矛盾與缺口', icon: Layers },
              { id: 'SynthesizeNode', title: '5. 報告編織', icon: Sparkles },
            ].map((st) => {
              const Icon = st.icon;
              const hasRun = logs.some((l) => l.node === st.id);
              const isCurrent = logs.length > 0 && logs[logs.length - 1].node === st.id && !isCompleted;
              return (
                <div
                  key={st.id}
                  className={`p-3 rounded-xl border text-center transition-all ${
                    hasRun 
                      ? 'bg-emerald-50/50 border-emerald-300 text-emerald-900' 
                      : isCurrent
                      ? 'bg-indigo-50 border-indigo-400 text-indigo-900 ring-2 ring-indigo-200'
                      : 'bg-slate-50 border-slate-200 text-slate-400'
                  }`}
                >
                  <Icon className={`w-4 h-4 mx-auto mb-1.5 ${hasRun ? 'text-emerald-600' : isCurrent ? 'text-indigo-600 animate-pulse' : 'text-slate-400'}`} />
                  <div className="text-xs font-semibold">{st.title}</div>
                </div>
              );
            })}
          </div>

          {/* Live Step Logs Feed */}
          <div className="space-y-3 pt-2">
            <h4 className="text-xs font-bold text-slate-500 uppercase tracking-wider">
              Agent 思維推論日誌 (LangGraph Execution Stream)
            </h4>

            <div className="bg-slate-900 rounded-xl p-4 max-h-72 overflow-y-auto space-y-2.5 font-mono text-xs">
              {logs.length === 0 ? (
                <div className="text-slate-500 py-4 text-center">
                  正在建立 Agent StateGraph 並啟動規劃節點...
                </div>
              ) : (
                logs.map((logItem, index) => (
                  <div key={index} className="flex items-start gap-2.5 text-slate-200 leading-relaxed">
                    <span className="text-indigo-400 shrink-0">
                      [步數 #{logItem.step}]
                    </span>
                    <span className="text-emerald-400 shrink-0 font-semibold">
                      [{logItem.node}]
                    </span>
                    <span className="text-slate-300">{logItem.message}</span>
                  </div>
                ))
              )}
              <div ref={logsEndRef} />
            </div>
          </div>

          {/* Reset / Run Another Task button */}
          {isCompleted && (
            <div className="pt-2 flex justify-start">
              <button
                onClick={() => {
                  setIsExecuting(false);
                  setIsCompleted(false);
                  setLogs([]);
                }}
                className="text-xs text-slate-500 hover:text-slate-800 underline cursor-pointer"
              >
                建立另一項研究任務
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
