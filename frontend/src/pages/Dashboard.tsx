import React, { useState, useEffect } from 'react';
import { 
  FileText, 
  Sparkles, 
  CheckCircle2, 
  ArrowRight, 
  TrendingUp, 
  Clock 
} from 'lucide-react';
import type { PageId } from '../components/layout/Navbar';
import { getDocuments, getTasks } from '../api/client';
import type { TaskItem } from '../api/client';
import type { DocumentItem } from '../types/document';

interface DashboardProps {
  onNavigate: (page: PageId, taskId?: string) => void;
}

export const Dashboard: React.FC<DashboardProps> = ({ onNavigate }) => {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [tasks, setTasks] = useState<TaskItem[]>([]);

  useEffect(() => {
    getDocuments()
      .then((docs) => setDocuments(docs))
      .catch((err) => console.error('Dashboard load documents error:', err));

    getTasks()
      .then((tList) => setTasks(tList))
      .catch((err) => console.error('Dashboard load tasks error:', err));
  }, []);

  return (
    <div className="space-y-8">
      {/* Welcome Banner */}
      <div className="bg-gradient-to-r from-indigo-700 via-indigo-600 to-blue-600 rounded-2xl p-8 text-white shadow-sm">
        <div className="max-w-2xl">
          <span className="inline-block px-3 py-1 bg-white/20 text-xs font-semibold rounded-full backdrop-blur-sm mb-3">
            AI Personal Knowledge Workspace
          </span>
          <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
            歡迎回到您的個人知識工作站
          </h2>
          <p className="mt-2 text-indigo-100 text-sm leading-relaxed">
            集中管理研究文獻、透過 AI Agent 自主規劃分析多份文獻，產出具有嚴格來源引用的高可信度研究成果。
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <button
              onClick={() => onNavigate('workspace')}
              className="inline-flex items-center gap-2 px-4 py-2.5 bg-white text-indigo-700 font-medium text-sm rounded-lg hover:bg-indigo-50 shadow-sm transition-all cursor-pointer"
            >
              <Sparkles className="w-4 h-4 text-indigo-600" />
              啟動新研究任務
            </button>
            <button
              onClick={() => onNavigate('knowledge-base')}
              className="inline-flex items-center gap-2 px-4 py-2.5 bg-indigo-500/30 text-white font-medium text-sm rounded-lg hover:bg-indigo-500/40 border border-white/20 transition-all cursor-pointer"
            >
              <FileText className="w-4 h-4" />
              管理個人知識庫
            </button>
          </div>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-xs hover:border-slate-300 transition-all">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">知識庫文件</span>
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <FileText className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-4 flex items-baseline gap-2">
            <span className="text-3xl font-bold text-slate-900">{documents.length}</span>
            <span className="text-xs text-slate-500">份文獻已解析</span>
          </div>
          <p className="mt-2 text-xs text-slate-400">支援 PDF、DOCX、TXT 格式</p>
        </div>

        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-xs hover:border-slate-300 transition-all">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">已執行研究任務</span>
            <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
              <Sparkles className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-4 flex items-baseline gap-2">
            <span className="text-3xl font-bold text-slate-900">{tasks.length}</span>
            <span className="text-xs text-slate-500">項自主分析任務</span>
          </div>
          <p className="mt-2 text-xs text-slate-400">單一 Agent + 多工具自主規劃</p>
        </div>

        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-xs hover:border-slate-300 transition-all">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">來源引用查證率</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <CheckCircle2 className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-4 flex items-baseline gap-2">
            <span className="text-3xl font-bold text-slate-900">100%</span>
            <span className="text-xs text-emerald-600 font-medium">嚴格零捏造保障</span>
          </div>
          <p className="mt-2 text-xs text-slate-400">每一項推論必有原始頁碼與引文</p>
        </div>
      </div>

      {/* Two Column Section: Recent Tasks & Knowledge Base Preview */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent Tasks Card */}
        <div className="bg-white rounded-xl border border-slate-200/80 p-6 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                <Clock className="w-4 h-4 text-slate-500" />
                近期研究任務 ({tasks.length})
              </h3>
              <button 
                onClick={() => onNavigate('history')}
                className="text-xs text-indigo-600 hover:text-indigo-700 font-medium flex items-center gap-1 cursor-pointer"
              >
                查看全部 <ArrowRight className="w-3 h-3" />
              </button>
            </div>
            {tasks.length === 0 ? (
              <div className="py-8 text-center text-slate-400 border border-dashed border-slate-200 rounded-lg">
                <p className="text-sm">尚未有研究任務紀錄</p>
                <p className="text-xs text-slate-400 mt-1">進入「研究工作區」開始您的第一個 AI 分析任務</p>
              </div>
            ) : (
              <div className="space-y-2.5">
                {tasks.slice(0, 3).map((t) => (
                  <div 
                    key={t.id} 
                    onClick={() => onNavigate('results', t.id)}
                    className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-100 hover:bg-indigo-50/50 cursor-pointer transition-colors"
                  >
                    <div className="truncate pr-2">
                      <div className="text-xs font-semibold text-slate-800 truncate" title={t.topic}>
                        {t.topic}
                      </div>
                      <div className="text-[11px] text-slate-400 mt-0.5">
                        {t.document_count} 份文獻 · {t.status === 'COMPLETED' || t.status === 'AWAITING_REVIEW' ? '分析完成' : t.status}
                      </div>
                    </div>
                    <ArrowRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Knowledge Base Card */}
        <div className="bg-white rounded-xl border border-slate-200/80 p-6 shadow-xs flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-slate-500" />
                知識庫最新文獻 ({documents.length})
              </h3>
              <button 
                onClick={() => onNavigate('knowledge-base')}
                className="text-xs text-indigo-600 hover:text-indigo-700 font-medium flex items-center gap-1 cursor-pointer"
              >
                前往庫存 <ArrowRight className="w-3 h-3" />
              </button>
            </div>
            {documents.length === 0 ? (
              <div className="py-8 text-center text-slate-400 border border-dashed border-slate-200 rounded-lg">
                <p className="text-sm">知識庫目前為空</p>
                <p className="text-xs text-slate-400 mt-1">上傳 PDF、DOCX 或 TXT 建立您的專屬文獻庫</p>
              </div>
            ) : (
              <div className="space-y-2.5">
                {documents.slice(0, 3).map((doc) => (
                  <div key={doc.id} className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                    <div className="flex items-center gap-2.5 truncate">
                      <span className="text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-700">
                        {doc.file_type}
                      </span>
                      <span className="text-xs font-medium text-slate-800 truncate" title={doc.filename}>
                        {doc.filename}
                      </span>
                    </div>
                    <span className="text-[11px] text-slate-400 font-mono shrink-0">
                      {doc.chunk_count} 區塊
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
