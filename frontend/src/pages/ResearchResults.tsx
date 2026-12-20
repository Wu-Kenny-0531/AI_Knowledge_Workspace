import React, { useState, useEffect } from 'react';
import { 
  BookOpen, 
  Save, 
  Check, 
  CheckCircle2, 
  AlertCircle, 
  RefreshCw, 
  Edit3, 
  Eye, 
  ShieldCheck,
  FileText,
  Copy,
  Download,
  Network,
  FileBarChart2,
  MessageSquare,
  History
} from 'lucide-react';
import { getLatestResult, getResultByTask, getTasks, updateResult, confirmResult } from '../api/client';
import type { ResultDetail, CitationDetail, TaskItem } from '../api/client';
import { KnowledgeGraphView } from '../components/KnowledgeGraphView';
import { ResearchChatCopilot } from '../components/ResearchChatCopilot';

interface ResearchResultsProps {
  selectedTaskId?: string | null;
  onSelectTaskId?: (taskId: string | null) => void;
}

export const ResearchResults: React.FC<ResearchResultsProps> = ({
  selectedTaskId = null,
  onSelectTaskId,
}) => {
  const [result, setResult] = useState<ResultDetail | null>(null);
  const [availableTasks, setAvailableTasks] = useState<TaskItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedCitationIndex, setSelectedCitationIndex] = useState<number | null>(null);
  const [activeTab, setActiveTab] = useState<'report' | 'graph' | 'chat'>('report');

  // graph node click → jump to citation in report tab
  const handleGraphChunkClick = (chunkId: string, _filename: string, _pageNumber: number | null) => {
    // Find citation with matching chunk_id and switch to report tab
    if (!result) return;
    const found = result.citations.find((c) => c.chunk_id === chunkId);
    if (found) {
      setSelectedCitationIndex(found.citation_index);
      setActiveTab('report');
    }
  };

  // Edit Mode state
  const [isEditing, setIsEditing] = useState(false);
  const [editContent, setEditContent] = useState('');
  const [saving, setSaving] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [copied, setCopied] = useState(false);

  const handleCopyMarkdown = () => {
    if (!result) return;
    navigator.clipboard.writeText(result.full_markdown_report);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleExportMarkdown = () => {
    if (!result) return;
    const blob = new Blob([result.full_markdown_report], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${result.topic.slice(0, 30).replace(/[^\w\s-]/g, '_')}_Report.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const loadResult = (taskIdToLoad: string | null) => {
    setLoading(true);
    setIsEditing(false);
    const req = taskIdToLoad ? getResultByTask(taskIdToLoad) : getLatestResult();
    req
      .then((data) => {
        setResult(data);
        setEditContent(data.full_markdown_report);
        if (data.citations && data.citations.length > 0) {
          setSelectedCitationIndex(data.citations[0].citation_index);
        } else {
          setSelectedCitationIndex(null);
        }
      })
      .catch((err) => {
        console.error('Failed to load result:', err);
        if (taskIdToLoad) {
          // Fallback to latest if requested task has no result yet
          getLatestResult()
            .then((data) => {
              setResult(data);
              setEditContent(data.full_markdown_report);
              setSelectedCitationIndex(data.citations?.[0]?.citation_index ?? null);
            })
            .catch(() => {});
        }
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    getTasks()
      .then((tasks) => {
        const done = tasks.filter(
          (t) => t.status === 'COMPLETED' || t.status === 'AWAITING_REVIEW'
        );
        setAvailableTasks(done);
      })
      .catch((err) => console.error('Failed to load tasks list:', err));
  }, []);

  useEffect(() => {
    loadResult(selectedTaskId);
  }, [selectedTaskId]);

  const handleSaveEdit = async () => {
    if (!result) return;
    try {
      setSaving(true);
      const updated = await updateResult(result.id, {
        full_markdown_report: editContent,
      });
      setResult(updated);
      setIsEditing(false);
    } catch (e) {
      console.error('Update failed:', e);
      alert('更新成果失敗。');
    } finally {
      setSaving(false);
    }
  };

  const handleConfirm = async () => {
    if (!result) return;
    try {
      setConfirming(true);
      const confirmed = await confirmResult(result.id);
      setResult(confirmed);
    } catch (e) {
      console.error('Confirm failed:', e);
      alert('確認入庫失敗。');
    } finally {
      setConfirming(false);
    }
  };

  // Render report content with interactive citation tags
  const renderInteractiveText = (text: string) => {
    // Split by citation markers like [1], [2], [3]
    const parts = text.split(/(\[\d+\])/g);
    return parts.map((part, i) => {
      const match = part.match(/\[(\d+)\]/);
      if (match) {
        const citeIndex = parseInt(match[1], 10);
        const isSelected = selectedCitationIndex === citeIndex;
        return (
          <button
            key={i}
            onClick={() => setSelectedCitationIndex(citeIndex)}
            className={`inline-flex items-center text-xs font-bold px-1.5 py-0.5 mx-0.5 rounded transition-all cursor-pointer ${
              isSelected
                ? 'bg-indigo-600 text-white shadow-xs scale-105'
                : 'text-indigo-600 bg-indigo-50 hover:bg-indigo-100 hover:text-indigo-800'
            }`}
            title={`點擊查證第 [${citeIndex}] 項原始引文與頁碼`}
          >
            [{citeIndex}]
          </button>
        );
      }
      return <span key={i}>{part}</span>;
    });
  };

  const selectedCitation: CitationDetail | undefined = result?.citations.find(
    (c) => c.citation_index === selectedCitationIndex
  );

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">研究成果與來源查證</h2>
          <p className="text-sm text-slate-500">
            檢閱 AI Agent 生成之結構化研究成果。點擊文中的引用標籤可立即在右側檢閱原始段落、頁碼與程式碼嚴格核實狀態。
          </p>
        </div>
        
        {result && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={handleCopyMarkdown}
              className="inline-flex items-center gap-1.5 px-3 py-2 bg-white border border-slate-200 text-slate-700 font-medium text-xs rounded-lg hover:bg-slate-50 transition-all cursor-pointer shadow-xs"
              title="複製 Markdown 到剪貼簿"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? '已複製！' : '複製內文'}
            </button>

            <button
              onClick={handleExportMarkdown}
              className="inline-flex items-center gap-1.5 px-3 py-2 bg-white border border-slate-200 text-slate-700 font-medium text-xs rounded-lg hover:bg-slate-50 transition-all cursor-pointer shadow-xs"
              title="匯出為 .md 檔案"
            >
              <Download className="w-3.5 h-3.5" />
              匯出 .md
            </button>

            <button
              onClick={() => setIsEditing(!isEditing)}
              className="inline-flex items-center gap-1.5 px-3 py-2 bg-white border border-slate-200 text-slate-700 font-medium text-xs rounded-lg hover:bg-slate-50 transition-all cursor-pointer shadow-xs"
            >
              {isEditing ? (
                <>
                  <Eye className="w-3.5 h-3.5" />
                  切換回預覽
                </>
              ) : (
                <>
                  <Edit3 className="w-3.5 h-3.5" />
                  編輯成果
                </>
              )}
            </button>

            {result.review_status !== 'CONFIRMED' ? (
              <button
                onClick={handleConfirm}
                disabled={confirming}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-emerald-600 text-white font-medium text-xs rounded-lg hover:bg-emerald-700 shadow-sm transition-all cursor-pointer disabled:opacity-50"
              >
                <Save className="w-3.5 h-3.5" />
                {confirming ? '保存中...' : '確認並保存成果'}
              </button>
            ) : (
              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-50 text-emerald-700 font-semibold text-xs rounded-lg border border-emerald-200">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                已確認入庫
              </span>
            )}
          </div>
        )}
      </div>

      {loading ? (
        <div className="bg-white rounded-xl p-16 text-center text-slate-400 border border-slate-200">
          <RefreshCw className="w-6 h-6 animate-spin mx-auto text-indigo-500 mb-2" />
          載入最新研究成果中...
        </div>
      ) : !result ? (
        <div className="bg-white rounded-xl p-16 text-center text-slate-400 border border-slate-200 space-y-2">
          <FileText className="w-10 h-10 text-slate-300 mx-auto mb-2" />
          <h4 className="font-semibold text-slate-700 text-sm">尚無研究成果</h4>
          <p className="text-xs text-slate-400 max-w-sm mx-auto">
            您尚未完成任何研究任務。請前往「AI 研究工作區」設定研究主題並啟動分析！
          </p>
        </div>
      ) : (
        <div className="space-y-5">
          {/* ── Tab Switcher & Report Switcher ───────────────────────── */}
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
            <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl w-fit">
              <button
                onClick={() => setActiveTab('report')}
                className={`flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                  activeTab === 'report'
                    ? 'bg-white text-indigo-700 shadow-xs border border-slate-200'
                    : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                <FileBarChart2 className="w-3.5 h-3.5" />
                📄 詳細報告
              </button>
              <button
                onClick={() => setActiveTab('graph')}
                className={`flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                  activeTab === 'graph'
                    ? 'bg-white text-indigo-700 shadow-xs border border-slate-200'
                    : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                <Network className="w-3.5 h-3.5" />
                🧠 知識圖譜
              </button>
              <button
                onClick={() => setActiveTab('chat')}
                className={`flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                  activeTab === 'chat'
                    ? 'bg-white text-indigo-700 shadow-xs border border-slate-200'
                    : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                <MessageSquare className="w-3.5 h-3.5 text-indigo-600" />
                💬 深度追問 (Copilot)
              </button>
            </div>

            {availableTasks.length > 1 && (
              <div className="flex items-center gap-2 bg-white border border-slate-200 rounded-xl px-3 py-1.5 shadow-2xs">
                <History className="w-3.5 h-3.5 text-indigo-600 shrink-0" />
                <span className="text-xs font-medium text-slate-500 shrink-0">切換報告：</span>
                <select
                  value={result.task_id}
                  onChange={(e) => {
                    const nextTaskId = e.target.value;
                    if (onSelectTaskId) {
                      onSelectTaskId(nextTaskId);
                    } else {
                      loadResult(nextTaskId);
                    }
                  }}
                  className="text-xs font-semibold text-slate-800 bg-transparent outline-none cursor-pointer max-w-[260px] sm:max-w-xs truncate"
                >
                  {availableTasks.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.topic}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          {/* ── Deep Follow-up Q&A Tab ───────────────────────────────── */}
          {activeTab === 'chat' && (
            <ResearchChatCopilot
              resultId={result.id}
              topic={result.topic}
              onChunkClick={handleGraphChunkClick}
            />
          )}

          {/* ── Knowledge Graph Tab ──────────────────────────────────── */}
          {activeTab === 'graph' && (
            <KnowledgeGraphView
              resultId={result.id}
              onChunkClick={handleGraphChunkClick}
            />
          )}

          {/* ── Report Tab ───────────────────────────────────────────── */}
          {activeTab === 'report' && (
        /* Main 2-Column Split View: Report (Left) + Citation Inspector (Right) */
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">          {/* Report Content Panel (2 Cols) */}
          <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200/80 p-7 shadow-xs space-y-6">
            <div className="border-b border-slate-100 pb-4 flex items-start justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <span className={`text-xs font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded ${
                    result.review_status === 'CONFIRMED'
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                      : 'bg-indigo-50 text-indigo-700 border border-indigo-100'
                  }`}>
                    {result.review_status === 'CONFIRMED' ? '已審查入庫 (Confirmed)' : '待審查成果初稿 (Draft)'}
                  </span>
                  <span className="text-xs text-slate-400">
                    引用來源：{result.citations.length} 處
                  </span>
                </div>
                <h3 className="text-xl font-bold text-slate-900 mt-2.5">
                  {result.topic}
                </h3>
              </div>
            </div>

            {/* Executive Summary */}
            {result.executive_summary && (
              <div className="bg-slate-50 border border-slate-200/80 rounded-xl p-4">
                <div className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-1.5 flex items-center gap-1.5">
                  <BookOpen className="w-3.5 h-3.5 text-indigo-600" />
                  一、核心概述 (Executive Summary)
                </div>
                <p className="text-xs text-slate-800 leading-relaxed whitespace-pre-wrap">
                  {renderInteractiveText(result.executive_summary)}
                </p>
              </div>
            )}

            {/* Contradictions & Information Gaps Section */}
            {(result.contradictions || result.information_gaps) && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {result.contradictions && (
                  <div className="bg-amber-50/70 border border-amber-200/80 rounded-xl p-4 space-y-1.5">
                    <div className="text-xs font-bold text-amber-900 flex items-center gap-1.5">
                      <AlertCircle className="w-3.5 h-3.5 text-amber-600" />
                      跨文獻矛盾與觀點衝突
                    </div>
                    <div className="text-xs text-amber-900/90 leading-relaxed whitespace-pre-wrap font-sans">
                      {renderInteractiveText(result.contradictions)}
                    </div>
                  </div>
                )}

                {result.information_gaps && (
                  <div className="bg-blue-50/70 border border-blue-200/80 rounded-xl p-4 space-y-1.5">
                    <div className="text-xs font-bold text-blue-900 flex items-center gap-1.5">
                      <BookOpen className="w-3.5 h-3.5 text-blue-600" />
                      待補足資訊缺口
                    </div>
                    <div className="text-xs text-blue-900/90 leading-relaxed whitespace-pre-wrap font-sans">
                      {renderInteractiveText(result.information_gaps)}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Main Markdown Body */}
            <div>
              <div className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-2">
                二、完整研究報告內容
              </div>

              {isEditing ? (
                <div className="space-y-3">
                  <textarea
                    rows={16}
                    value={editContent}
                    onChange={(e) => setEditContent(e.target.value)}
                    className="w-full p-4 rounded-xl border border-slate-300 font-mono text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500"
                  />
                  <div className="flex justify-end gap-2">
                    <button
                      onClick={() => setIsEditing(false)}
                      className="px-3 py-1.5 text-xs text-slate-600 hover:bg-slate-100 rounded-lg"
                    >
                      取消
                    </button>
                    <button
                      onClick={handleSaveEdit}
                      disabled={saving}
                      className="px-4 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-medium text-xs rounded-lg cursor-pointer"
                    >
                      {saving ? '保存中...' : '儲存修改'}
                    </button>
                  </div>
                </div>
              ) : (
                <div className="prose prose-sm max-w-none text-xs text-slate-800 leading-relaxed bg-white border border-slate-100 rounded-xl p-5 shadow-xs whitespace-pre-wrap font-sans">
                  {renderInteractiveText(result.full_markdown_report)}
                </div>
              )}
            </div>
          </div>

          {/* Citation Inspector Panel (1 Col) */}
          <div className="space-y-4">
            <div className="bg-white rounded-xl border border-slate-200/80 p-5 shadow-xs space-y-4 sticky top-6">
              <div className="border-b border-slate-100 pb-3 flex items-center justify-between">
                <h3 className="font-semibold text-sm text-slate-900 flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-emerald-600" />
                  嚴格引用查證 (Citation Inspector)
                </h3>
              </div>

              {/* Citations Selector Strip */}
              {result.citations.length > 0 && (
                <div className="flex flex-wrap gap-1.5 border-b border-slate-100 pb-3">
                  {result.citations.map((c) => {
                    const isSelected = selectedCitationIndex === c.citation_index;
                    return (
                      <button
                        key={c.id}
                        onClick={() => setSelectedCitationIndex(c.citation_index)}
                        className={`text-xs px-2.5 py-1 rounded-md font-bold transition-all cursor-pointer ${
                          isSelected
                            ? 'bg-indigo-600 text-white shadow-xs'
                            : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                        }`}
                      >
                        [{c.citation_index}]
                      </button>
                    );
                  })}
                </div>
              )}

              {/* Selected Citation Card */}
              {selectedCitation ? (
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">
                      引用來源標籤 [{selectedCitation.citation_index}]
                    </span>
                    {selectedCitation.page_number && (
                      <span className="text-xs text-slate-600 font-semibold bg-slate-100 px-2 py-0.5 rounded">
                        第 {selectedCitation.page_number} 頁
                      </span>
                    )}
                  </div>

                  <div className="text-xs text-slate-500">
                    來源文獻：
                    <span className="font-semibold text-slate-800 ml-1">
                      {selectedCitation.filename || '知識庫文件'}
                    </span>
                  </div>

                  {/* Quoted Snippet */}
                  <div className="space-y-1.5">
                    <div className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                      原始文件文字片段 (Verbatim Quote)：
                    </div>
                    <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs text-slate-800 leading-relaxed font-mono whitespace-pre-wrap">
                      “{selectedCitation.quoted_snippet}”
                    </div>
                  </div>

                  {/* Claim Text */}
                  {selectedCitation.claim_text && (
                    <div className="text-xs text-slate-600 bg-slate-50/50 p-2.5 rounded-lg border border-slate-100">
                      <span className="font-semibold text-slate-700">對應推論主張：</span>
                      <p className="mt-0.5">{selectedCitation.claim_text}</p>
                    </div>
                  )}

                  {/* Strict Verification Status */}
                  <div className="pt-2 border-t border-slate-100 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] text-slate-500">字串精準匹配度</span>
                      <span className="text-xs font-bold text-slate-800 font-mono">
                        {Math.round(selectedCitation.confidence_score * 100)}%
                      </span>
                    </div>

                    <div className="w-full bg-slate-100 h-1.5 rounded-full overflow-hidden">
                      <div 
                        className={`h-full rounded-full ${
                          selectedCitation.is_verified ? 'bg-emerald-500' : 'bg-rose-500'
                        }`}
                        style={{ width: `${Math.round(selectedCitation.confidence_score * 100)}%` }}
                      />
                    </div>

                    <div className={`text-[11px] font-medium flex items-center gap-1.5 mt-1 ${
                      selectedCitation.is_verified ? 'text-emerald-700' : 'text-rose-700'
                    }`}>
                      {selectedCitation.is_verified ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                          <span>{selectedCitation.status_message}</span>
                        </>
                      ) : (
                        <>
                          <AlertCircle className="w-3.5 h-3.5 text-rose-600 shrink-0" />
                          <span>{selectedCitation.status_message}</span>
                        </>
                      )}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="py-10 text-center text-slate-400 text-xs">
                  點選報告中的藍色引用標籤（如 <span className="text-indigo-600 font-semibold">[1]</span>），即可在此處即時查對原始文獻與頁碼。
                </div>
              )}
            </div>
          </div>
        </div>
          )}
        </div>
      )}
    </div>
  );
};
