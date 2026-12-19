import React, { useState, useEffect, useCallback, useRef } from 'react';
import { 
  Upload, 
  Search, 
  Trash2, 
  FileText, 
  CheckCircle, 
  AlertCircle, 
  RefreshCw, 
  Eye, 
  X, 
  Layers,
  Sparkles,
  FolderSync
} from 'lucide-react';
import { 
  getDocuments, 
  uploadDocuments, 
  deleteDocument, 
  getDocumentDetail, 
  summarizeDocument,
  syncStorageDocuments 
} from '../api/client';
import type { DocumentSummary } from '../api/client';
import type { DocumentItem, DocumentDetail } from '../types/document';

export const KnowledgeBase: React.FC = () => {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [selectedDoc, setSelectedDoc] = useState<DocumentDetail | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [isDragOver, setIsDragOver] = useState(false);

  // Summary state inside preview modal
  const [activeTab, setActiveTab] = useState<'chunks' | 'summary'>('chunks');
  const [summary, setSummary] = useState<DocumentSummary | null>(null);
  const [summarizing, setSummarizing] = useState(false);

  // Storage sync state
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // Fetch document list
  const loadDocuments = useCallback(async (query?: string) => {
    try {
      setLoading(true);
      const data = await getDocuments(query);
      setDocuments(data);
    } catch (err: unknown) {
      console.error('Failed to load documents:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  const handleSyncStorage = async () => {
    try {
      setSyncing(true);
      setSyncMessage(null);
      const res = await syncStorageDocuments();
      setSyncMessage(`硬碟同步成功：新發現並索引 ${res.synced} 篇，目前總計 ${res.total} 篇文件。`);
      await loadDocuments();
      setTimeout(() => setSyncMessage(null), 5000);
    } catch (err: unknown) {
      console.error('Storage sync failed:', err);
      setUploadError('掃描硬碟 uploads 資料夾失敗，請確認後端服務是否正常。');
    } finally {
      setSyncing(false);
    }
  };

  useEffect(() => {
    loadDocuments(searchQuery);
  }, [loadDocuments, searchQuery]);

  // Handle file uploads
  const handleFileUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;

    try {
      setUploading(true);
      setUploadError(null);
      const fileArray = Array.from(files);
      await uploadDocuments(fileArray);
      await loadDocuments();
    } catch (err: unknown) {
      console.error('Upload failed:', err);
      const errorMessage = err instanceof Error ? err.message : '上傳或解析失敗，請確認檔案格式是否支援。';
      setUploadError(errorMessage);
    } finally {
      setUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  // Handle Drag & Drop
  const onDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(true);
  };

  const onDragLeave = () => {
    setIsDragOver(false);
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    handleFileUpload(e.dataTransfer.files);
  };

  // Handle Delete
  const handleDelete = async (id: string, filename: string) => {
    if (!window.confirm(`確定要刪除「${filename}」嗎？這將會一併移除該文件的所有解析區塊與索引。`)) {
      return;
    }
    try {
      await deleteDocument(id);
      setDocuments((prev) => prev.filter((d) => d.id !== id));
      if (selectedDoc && selectedDoc.id === id) {
        setSelectedDoc(null);
      }
    } catch (err: unknown) {
      console.error('Delete failed:', err);
      alert('刪除失敗，請稍後重試。');
    }
  };

  // Handle Preview
  const handleOpenPreview = async (docId: string) => {
    try {
      setPreviewLoading(true);
      setActiveTab('chunks');
      setSummary(null);
      const detail = await getDocumentDetail(docId);
      setSelectedDoc(detail);
    } catch (err: unknown) {
      console.error('Failed to fetch document detail:', err);
      alert('無法取得文件詳細內容。');
    } finally {
      setPreviewLoading(false);
    }
  };

  // Handle Generate AI Summary
  const handleGenerateSummary = async () => {
    if (!selectedDoc) return;
    try {
      setSummarizing(true);
      const res = await summarizeDocument(selectedDoc.id);
      setSummary(res);
      setActiveTab('summary');
    } catch (err: unknown) {
      console.error('Summarize failed:', err);
      alert('摘要生成失敗。');
    } finally {
      setSummarizing(false);
    }
  };

  // Format bytes
  const formatBytes = (bytes: number): string => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
  };

  // Format date
  const formatDate = (isoString: string): string => {
    const d = new Date(isoString);
    return d.toLocaleString('zh-TW', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">個人知識庫管理</h2>
          <p className="text-sm text-slate-500">
            集中管理研究文獻（PDF、DOCX、TXT）。上傳後系統自動抽取文字並以精確頁碼切塊，作為後續 AI 研究推論的嚴格佐證。
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input
            type="file"
            ref={fileInputRef}
            onChange={(e) => handleFileUpload(e.target.files)}
            multiple
            accept=".pdf,.docx,.doc,.txt,.md"
            className="hidden"
          />
          <button
            onClick={handleSyncStorage}
            disabled={syncing || uploading}
            title="掃描 backend/storage/uploads/ 實體檔案並同步回資料庫"
            className="inline-flex items-center gap-2 px-3.5 py-2 bg-slate-100 text-slate-700 font-medium text-sm rounded-lg hover:bg-slate-200 border border-slate-200 shadow-2xs transition-all cursor-pointer disabled:opacity-50"
          >
            <FolderSync className={`w-4 h-4 text-indigo-600 ${syncing ? 'animate-spin' : ''}`} />
            {syncing ? '硬碟同步中...' : '同步硬碟資料夾'}
          </button>
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading || syncing}
            className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white font-medium text-sm rounded-lg hover:bg-indigo-700 shadow-sm transition-all cursor-pointer disabled:bg-slate-300"
          >
            {uploading ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                正在解析切塊中...
              </>
            ) : (
              <>
                <Upload className="w-4 h-4" />
                上傳新文件
              </>
            )}
          </button>
        </div>
      </div>

      {/* Sync Success Banner */}
      {syncMessage && (
        <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-3.5 flex items-center justify-between text-xs text-emerald-800">
          <div className="flex items-center gap-2">
            <CheckCircle className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{syncMessage}</span>
          </div>
          <button onClick={() => setSyncMessage(null)} className="text-emerald-600 hover:text-emerald-800">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Upload Error Banner */}
      {uploadError && (
        <div className="bg-rose-50 border border-rose-200 rounded-lg p-3.5 flex items-center justify-between text-xs text-rose-800">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
            <span>{uploadError}</span>
          </div>
          <button onClick={() => setUploadError(null)} className="text-rose-600 hover:text-rose-800">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Interactive Drag & Drop Area */}
      <div
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`bg-white rounded-xl border-2 border-dashed p-8 text-center cursor-pointer transition-all ${
          isDragOver
            ? 'border-indigo-600 bg-indigo-50/50 scale-[1.005]'
            : 'border-slate-300 hover:border-indigo-400 hover:bg-slate-50/50'
        }`}
      >
        <div className="w-12 h-12 rounded-full bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto mb-3">
          <Upload className={`w-6 h-6 transition-transform ${isDragOver ? 'scale-110 text-indigo-700' : ''}`} />
        </div>
        <h4 className="text-sm font-semibold text-slate-800">
          {uploading ? '檔案上傳與自動解析中...' : '拖曳 PDF / DOCX / TXT 檔案至此，或點擊此處瀏覽檔案'}
        </h4>
        <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
          檔案將完整保存在本機 <code className="text-indigo-600 bg-slate-100 px-1 py-0.5 rounded">backend/storage/uploads/</code>，並自動為每一段文字標註精準頁碼。
        </p>
      </div>

      {/* Search Bar */}
      <div className="bg-white p-3.5 rounded-xl border border-slate-200/80 shadow-xs flex items-center justify-between gap-3">
        <div className="flex items-center gap-3 flex-1">
          <Search className="w-4 h-4 text-slate-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="搜尋知識庫文件名稱..."
            className="w-full text-sm outline-none placeholder:text-slate-400 text-slate-800"
          />
        </div>
        <button
          onClick={() => loadDocuments(searchQuery)}
          title="重新整理清單"
          className="text-slate-400 hover:text-slate-600 p-1.5 rounded-lg transition-colors cursor-pointer"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {/* Documents Table */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
        <div className="p-4 border-b border-slate-100 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <Layers className="w-4 h-4 text-indigo-600" />
            知識庫文件列表 ({documents.length})
          </h3>
        </div>

        {loading && documents.length === 0 ? (
          <div className="p-10 text-center text-slate-400 text-sm">
            <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 text-indigo-500" />
            載入知識庫文件中...
          </div>
        ) : documents.length === 0 ? (
          <div className="p-10 text-center text-slate-400 text-sm">
            {searchQuery ? '沒有找到符合搜尋條件的文件。' : '知識庫尚無文獻。請拖曳或上傳第一份文件開始累積個人知識庫！'}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50/80 text-slate-500 uppercase tracking-wider border-b border-slate-100">
                <tr>
                  <th className="py-3 px-4 font-semibold">文件名稱</th>
                  <th className="py-3 px-3 font-semibold">格式</th>
                  <th className="py-3 px-3 font-semibold">大小</th>
                  <th className="py-3 px-3 font-semibold">文字切塊數</th>
                  <th className="py-3 px-3 font-semibold">解析狀態</th>
                  <th className="py-3 px-3 font-semibold">上傳時間</th>
                  <th className="py-3 px-4 text-right font-semibold">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {documents.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50/60 transition-colors">
                    <td className="py-3.5 px-4 font-medium text-slate-900 flex items-center gap-2.5">
                      {doc.file_type === 'pdf' && (
                        <div className="w-7 h-7 rounded bg-rose-50 text-rose-600 flex items-center justify-center shrink-0 font-bold text-[10px]">
                          PDF
                        </div>
                      )}
                      {doc.file_type === 'docx' && (
                        <div className="w-7 h-7 rounded bg-blue-50 text-blue-600 flex items-center justify-center shrink-0 font-bold text-[10px]">
                          DOC
                        </div>
                      )}
                      {doc.file_type !== 'pdf' && doc.file_type !== 'docx' && (
                        <div className="w-7 h-7 rounded bg-slate-100 text-slate-600 flex items-center justify-center shrink-0 font-bold text-[10px]">
                          TXT
                        </div>
                      )}
                      <span className="truncate max-w-xs" title={doc.filename}>
                        {doc.filename}
                      </span>
                    </td>
                    <td className="py-3.5 px-3 uppercase text-slate-500 font-mono text-[11px]">
                      {doc.file_type}
                    </td>
                    <td className="py-3.5 px-3 text-slate-500 font-mono">
                      {formatBytes(doc.file_size)}
                    </td>
                    <td className="py-3.5 px-3">
                      <span className="inline-flex items-center gap-1 font-semibold text-slate-800">
                        {doc.chunk_count} <span className="text-slate-400 font-normal">塊</span>
                      </span>
                    </td>
                    <td className="py-3.5 px-3">
                      {doc.parse_status === 'COMPLETED' && (
                        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded">
                          <CheckCircle className="w-3 h-3 text-emerald-600" />
                          已就緒
                        </span>
                      )}
                      {doc.parse_status === 'PARSING' && (
                        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-amber-700 bg-amber-50 px-2 py-0.5 rounded">
                          <RefreshCw className="w-3 h-3 animate-spin text-amber-600" />
                          解析中
                        </span>
                      )}
                      {doc.parse_status === 'FAILED' && (
                        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-rose-700 bg-rose-50 px-2 py-0.5 rounded">
                          <AlertCircle className="w-3 h-3 text-rose-600" />
                          解析失敗
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-3 text-slate-500">
                      {formatDate(doc.created_at)}
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => handleOpenPreview(doc.id)}
                          disabled={previewLoading}
                          title="預覽解析切塊內容"
                          className="p-1.5 text-indigo-600 hover:bg-indigo-50 rounded-md transition-colors cursor-pointer disabled:opacity-50"
                        >
                          <Eye className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleDelete(doc.id, doc.filename)}
                          title="刪除此文件"
                          className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-md transition-colors cursor-pointer"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Document Detail & Chunks Preview Drawer / Modal */}
      {selectedDoc && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-3xl w-full max-h-[85vh] flex flex-col shadow-2xl border border-slate-200">
            {/* Modal Header */}
            <div className="p-5 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="font-bold text-slate-900 text-base flex items-center gap-2">
                  <FileText className="w-5 h-5 text-indigo-600" />
                  {selectedDoc.filename}
                </h3>
                <p className="text-xs text-slate-400 mt-1">
                  格式：{selectedDoc.file_type.toUpperCase()} · 大小：{formatBytes(selectedDoc.file_size)} · 共有 {selectedDoc.chunks.length} 個切塊
                </p>
              </div>
              <button
                onClick={() => setSelectedDoc(null)}
                className="text-slate-400 hover:text-slate-600 p-1 rounded-lg cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Navigation Tabs */}
            <div className="flex items-center justify-between px-5 pt-3 border-b border-slate-100 bg-slate-50/50">
              <div className="flex gap-2">
                <button
                  onClick={() => setActiveTab('chunks')}
                  className={`px-3 py-2 text-xs font-semibold border-b-2 transition-all cursor-pointer ${
                    activeTab === 'chunks'
                      ? 'border-indigo-600 text-indigo-700'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  }`}
                >
                  文字切塊與頁碼 ({selectedDoc.chunks.length})
                </button>
                <button
                  onClick={() => {
                    setActiveTab('summary');
                    if (!summary && !summarizing) {
                      handleGenerateSummary();
                    }
                  }}
                  className={`px-3 py-2 text-xs font-semibold border-b-2 transition-all cursor-pointer flex items-center gap-1.5 ${
                    activeTab === 'summary'
                      ? 'border-indigo-600 text-indigo-700'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
                  AI 智能摘要
                </button>
              </div>

              {activeTab === 'summary' && (
                <button
                  onClick={handleGenerateSummary}
                  disabled={summarizing}
                  className="text-xs text-indigo-600 hover:text-indigo-800 font-medium flex items-center gap-1 cursor-pointer disabled:opacity-50"
                >
                  <RefreshCw className={`w-3 h-3 ${summarizing ? 'animate-spin' : ''}`} />
                  重新摘要
                </button>
              )}
            </div>

            {/* Modal Body */}
            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {activeTab === 'chunks' ? (
                <>
                  <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">
                    解析切塊內容 (精確頁碼記錄)
                  </div>
                  {selectedDoc.chunks.length === 0 ? (
                    <div className="text-center py-8 text-slate-400 text-sm">
                      此文件無文字切塊內容。
                    </div>
                  ) : (
                    selectedDoc.chunks.map((chunk) => (
                      <div
                        key={chunk.id}
                        className="bg-slate-50/70 border border-slate-200/80 rounded-xl p-4 space-y-2 hover:border-slate-300 transition-colors"
                      >
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-bold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">
                            區塊 #{chunk.chunk_index + 1}
                          </span>
                          {chunk.page_number && (
                            <span className="text-slate-500 font-medium bg-white border border-slate-200 px-2 py-0.5 rounded text-[11px]">
                              第 {chunk.page_number} 頁
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-700 leading-relaxed font-mono whitespace-pre-wrap">
                          {chunk.content}
                        </p>
                      </div>
                    ))
                  )}
                </>
              ) : (
                /* AI Summary Tab */
                <div>
                  {summarizing ? (
                    <div className="py-12 text-center text-slate-400 text-sm space-y-2">
                      <RefreshCw className="w-6 h-6 animate-spin mx-auto text-indigo-600" />
                      <p className="font-medium text-slate-700">AI 正在深入閱讀此文件並生成結構化摘要...</p>
                      <p className="text-xs text-slate-400">嚴格依據原始文件段落抽取事實，不捏造來源。</p>
                    </div>
                  ) : summary ? (
                    <div className="space-y-5">
                      {/* Executive Summary */}
                      <div className="bg-indigo-50/60 border border-indigo-100 rounded-xl p-4">
                        <div className="text-xs font-bold uppercase tracking-wider text-indigo-800 mb-1 flex items-center gap-1.5">
                          <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
                          核心概述 (Executive Summary)
                        </div>
                        <p className="text-xs text-slate-800 leading-relaxed mt-1">
                          {summary.executive_summary}
                        </p>
                      </div>

                      {/* Key Findings */}
                      <div>
                        <div className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-2">
                          主要研究發現 (Key Findings)
                        </div>
                        <ul className="space-y-1.5">
                          {summary.key_findings.map((finding, idx) => (
                            <li key={idx} className="text-xs text-slate-700 flex items-start gap-2 bg-slate-50 p-2 rounded-lg border border-slate-100">
                              <span className="w-4 h-4 rounded-full bg-indigo-100 text-indigo-700 flex items-center justify-center font-bold text-[10px] shrink-0 mt-0.5">
                                {idx + 1}
                              </span>
                              <span>{finding}</span>
                            </li>
                          ))}
                        </ul>
                      </div>

                      {/* Main Topics */}
                      {summary.main_topics && summary.main_topics.length > 0 && (
                        <div>
                          <div className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-2">
                            涵蓋核心主題 (Main Topics)
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {summary.main_topics.map((t, idx) => (
                              <span key={idx} className="text-[11px] font-medium bg-slate-100 text-slate-700 px-2 py-0.5 rounded-full border border-slate-200">
                                #{t}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Conclusions */}
                      {summary.conclusions && (
                        <div className="border-t border-slate-100 pt-3">
                          <div className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
                            文獻結論 (Conclusions)
                          </div>
                          <p className="text-xs text-slate-600 leading-relaxed">
                            {summary.conclusions}
                          </p>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="py-10 text-center text-slate-400 text-sm">
                      點擊上方按鈕開始生成此文件的 AI 結構化摘要。
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="p-4 border-t border-slate-100 flex justify-end">
              <button
                onClick={() => setSelectedDoc(null)}
                className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium text-xs rounded-lg transition-colors cursor-pointer"
              >
                關閉
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
