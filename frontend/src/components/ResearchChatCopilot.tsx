import React, { useState, useEffect, useRef } from 'react';
import {
  Send,
  Bot,
  User,
  Sparkles,
  Trash2,
  RefreshCw,
  FileText,
  ChevronDown,
  ChevronUp,
  ShieldCheck,
  AlertCircle
} from 'lucide-react';
import {
  getChatHistory,
  getChatSuggestions,
  askFollowUpQuestion,
  clearChatHistory,
  type ChatMessageItem,
  type ChatCitationItem
} from '../api/client';

interface ResearchChatCopilotProps {
  resultId: string;
  topic: string;
  onChunkClick?: (chunkId: string, filename: string, pageNumber: number | null) => void;
}

export const ResearchChatCopilot: React.FC<ResearchChatCopilotProps> = ({
  resultId,
  topic,
  onChunkClick
}) => {
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [inputQuestion, setInputQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [initialLoading, setInitialLoading] = useState(true);
  const [expandedCitations, setExpandedCitations] = useState<Record<string, boolean>>({});

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto scroll to bottom
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  // Load chat history & suggestions
  useEffect(() => {
    if (!resultId) return;

    setInitialLoading(true);
    Promise.all([
      getChatHistory(resultId),
      getChatSuggestions(resultId)
    ])
      .then(([history, suggs]) => {
        setMessages(history);
        setSuggestions(suggs);
      })
      .catch((err) => {
        console.error('載入追問對話失敗:', err);
      })
      .finally(() => {
        setInitialLoading(false);
      });
  }, [resultId]);

  const handleSend = async (questionToSend?: string) => {
    const q = (questionToSend || inputQuestion).trim();
    if (!q || loading) return;

    setInputQuestion('');
    setLoading(true);

    try {
      const res = await askFollowUpQuestion(resultId, q);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
    } catch (err: unknown) {
      console.error('提問失敗:', err);
      const errMsg = err instanceof Error ? err.message : '連線失敗';
      // Append an error message bubble
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          content: `⚠️ 回應失敗：${errMsg}。請確認模型金鑰與後端服務狀態。`,
          citations: [],
          created_at: new Date().toISOString()
        }
      ]);
    } finally {
      setLoading(false);
      textareaRef.current?.focus();
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleClearHistory = async () => {
    if (!confirm('確定要清空此研究成果的追問對話紀錄嗎？')) return;
    try {
      await clearChatHistory(resultId);
      setMessages([]);
    } catch (err) {
      console.error('清空對話失敗:', err);
    }
  };

  const toggleCitation = (msgId: string) => {
    setExpandedCitations((prev) => ({
      ...prev,
      [msgId]: !prev[msgId]
    }));
  };

  if (initialLoading) {
    return (
      <div className="bg-white rounded-xl border border-slate-200/80 p-12 text-center text-slate-400">
        <RefreshCw className="w-6 h-6 animate-spin mx-auto text-indigo-500 mb-2" />
        載入深度追問對話中...
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs flex flex-col h-[700px] overflow-hidden">
      {/* ── Top Header ─────────────────────────────────────────── */}
      <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 text-white flex items-center justify-center shadow-xs">
            <Bot className="w-4 h-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="font-bold text-sm text-slate-900">
                深度追問對話 (Research Copilot)
              </h3>
              <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-full">
                <ShieldCheck className="w-3 h-3 text-emerald-600" />
                已鎖定本篇成果與知識庫
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5 truncate max-w-xl">
              聚焦主題：{topic}
            </p>
          </div>
        </div>

        {messages.length > 0 && (
          <button
            onClick={handleClearHistory}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs text-slate-500 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-all cursor-pointer"
            title="清空此成果之對話歷史"
          >
            <Trash2 className="w-3.5 h-3.5" />
            清空對話
          </button>
        )}
      </div>

      {/* ── Chat Messages Container ────────────────────────────── */}
      <div className="flex-1 overflow-y-auto p-6 space-y-5 bg-slate-50/30">
        {messages.length === 0 ? (
          <div className="py-8 px-4 text-center max-w-lg mx-auto space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto shadow-inner">
              <Sparkles className="w-6 h-6" />
            </div>
            <div>
              <h4 className="font-bold text-slate-800 text-sm">
                開始針對研究成果深入追問
              </h4>
              <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                你可以向 AI 詢問報告中的細部數據、探討矛盾處的落地解法、或是針對特定文獻進行深度對比。系統將嚴格依據文獻依據進行回答。
              </p>
            </div>

            {/* Quick Suggestions Chips */}
            {suggestions.length > 0 && (
              <div className="pt-2 text-left space-y-2">
                <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider block">
                  💡 推薦追問方向（點擊直接發送）：
                </span>
                <div className="space-y-1.5">
                  {suggestions.map((sugg, i) => (
                    <button
                      key={i}
                      onClick={() => handleSend(sugg)}
                      className="w-full text-left p-2.5 bg-white border border-slate-200/90 hover:border-indigo-400 hover:bg-indigo-50/40 rounded-xl text-xs text-slate-700 transition-all shadow-2xs flex items-center justify-between group cursor-pointer"
                    >
                      <span className="truncate pr-2">{sugg}</span>
                      <Send className="w-3 h-3 text-slate-300 group-hover:text-indigo-600 shrink-0 transition-colors" />
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : (
          messages.map((msg) => {
            const isUser = msg.role === 'user';
            const isCitationsOpen = expandedCitations[msg.id];
            return (
              <div
                key={msg.id}
                className={`flex gap-3 max-w-3xl ${
                  isUser ? 'ml-auto flex-row-reverse' : 'mr-auto'
                }`}
              >
                {/* Avatar */}
                <div
                  className={`w-7 h-7 rounded-lg shrink-0 flex items-center justify-center text-xs font-bold ${
                    isUser
                      ? 'bg-indigo-600 text-white'
                      : 'bg-white border border-slate-200 text-indigo-600 shadow-2xs'
                  }`}
                >
                  {isUser ? <User className="w-3.5 h-3.5" /> : <Bot className="w-4 h-4" />}
                </div>

                {/* Message Bubble */}
                <div className="space-y-2 max-w-[85%]">
                  <div
                    className={`rounded-2xl px-4 py-3 text-xs leading-relaxed shadow-xs ${
                      isUser
                        ? 'bg-indigo-600 text-white whitespace-pre-wrap'
                        : 'bg-white border border-slate-200/80 text-slate-800 whitespace-pre-wrap'
                    }`}
                  >
                    {msg.content}
                  </div>

                  {/* Grounded Citations Drawer for Assistant Message */}
                  {!isUser && msg.citations && msg.citations.length > 0 && (
                    <div className="bg-white border border-slate-200/90 rounded-xl overflow-hidden shadow-2xs">
                      <button
                        onClick={() => toggleCitation(msg.id)}
                        className="w-full px-3 py-2 flex items-center justify-between bg-slate-50/80 hover:bg-slate-100/80 text-[11px] font-semibold text-slate-600 transition-colors cursor-pointer"
                      >
                        <span className="flex items-center gap-1.5">
                          <FileText className="w-3.5 h-3.5 text-indigo-600" />
                          參考文獻依據 ({msg.citations.length} 處真實段落)
                        </span>
                        {isCitationsOpen ? (
                          <ChevronUp className="w-3.5 h-3.5 text-slate-400" />
                        ) : (
                          <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
                        )}
                      </button>

                      {isCitationsOpen && (
                        <div className="p-3 space-y-2 bg-slate-50/30 border-t border-slate-100">
                          {msg.citations.map((c: ChatCitationItem, idx: number) => (
                            <div
                              key={idx}
                              onClick={() => {
                                if (c.chunk_id && onChunkClick) {
                                  onChunkClick(c.chunk_id, c.filename, c.page_number ?? null);
                                }
                              }}
                              className={`p-2.5 rounded-lg border border-slate-200/80 bg-white text-xs space-y-1 transition-all ${
                                c.chunk_id && onChunkClick
                                  ? 'hover:border-indigo-400 hover:shadow-xs cursor-pointer'
                                  : ''
                              }`}
                            >
                              <div className="flex items-center justify-between text-[11px]">
                                <span className="font-semibold text-slate-800 truncate">
                                  📄 {c.filename}
                                </span>
                                {c.page_number && (
                                  <span className="text-indigo-600 font-bold bg-indigo-50 px-1.5 py-0.2 rounded shrink-0">
                                    第 {c.page_number} 頁
                                  </span>
                                )}
                              </div>
                              <p className="text-[11px] text-slate-600 leading-relaxed font-mono bg-slate-50 p-2 rounded border border-slate-100">
                                “{c.snippet}”
                              </p>
                              {c.chunk_id && onChunkClick && (
                                <span className="text-[10px] text-indigo-500 font-medium block text-right">
                                  點擊在抽屜中查對完整章節 ↗
                                </span>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}

        {/* Loading Indicator Bubble */}
        {loading && (
          <div className="flex gap-3 max-w-xl mr-auto">
            <div className="w-7 h-7 rounded-lg bg-white border border-slate-200 text-indigo-600 flex items-center justify-center shrink-0">
              <Bot className="w-4 h-4" />
            </div>
            <div className="bg-white border border-slate-200/80 rounded-2xl px-4 py-3 text-xs text-slate-500 flex items-center gap-2 shadow-xs">
              <RefreshCw className="w-3.5 h-3.5 animate-spin text-indigo-600" />
              <span>AI 正在檢索知識庫並深度推論中...</span>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* ── Input Box Section ──────────────────────────────────── */}
      <div className="p-4 border-t border-slate-200 bg-white space-y-2">
        {/* Suggestion tags if there are existing messages */}
        {messages.length > 0 && suggestions.length > 0 && (
          <div className="flex items-center gap-1.5 overflow-x-auto pb-1 text-xs no-scrollbar">
            <span className="text-[11px] text-slate-400 shrink-0 font-medium">
              💡 快捷追問：
            </span>
            {suggestions.slice(0, 3).map((sugg, i) => (
              <button
                key={i}
                onClick={() => handleSend(sugg)}
                className="whitespace-nowrap px-2.5 py-1 bg-slate-50 hover:bg-indigo-50 border border-slate-200 hover:border-indigo-200 text-slate-600 hover:text-indigo-700 rounded-lg text-[11px] transition-all shrink-0 cursor-pointer"
              >
                {sugg}
              </button>
            ))}
          </div>
        )}

        <div className="relative flex items-end gap-2 bg-slate-50 border border-slate-200/90 rounded-2xl p-2 focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-500/10 focus-within:bg-white transition-all">
          <textarea
            ref={textareaRef}
            rows={2}
            value={inputQuestion}
            onChange={(e) => setInputQuestion(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="針對本研究成果深入追問... (Enter 發送，Shift + Enter 換行)"
            disabled={loading}
            className="w-full resize-none bg-transparent border-0 p-1.5 text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none focus:ring-0 leading-relaxed"
          />
          <button
            onClick={() => handleSend()}
            disabled={!inputQuestion.trim() || loading}
            className="p-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:bg-slate-200 text-white rounded-xl transition-all shadow-xs cursor-pointer disabled:cursor-not-allowed shrink-0"
            title="發送追問"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>

        <div className="flex items-center justify-between text-[11px] text-slate-400 px-1">
          <span className="flex items-center gap-1">
            <AlertCircle className="w-3 h-3 text-slate-400" />
            嚴格禁止幻覺捏造，回答均附帶知識庫出處
          </span>
          <span>按 Enter 送出</span>
        </div>
      </div>
    </div>
  );
};
