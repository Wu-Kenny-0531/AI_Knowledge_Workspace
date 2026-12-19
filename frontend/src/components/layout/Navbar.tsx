import React from 'react';
import { 
  LayoutDashboard, 
  Library, 
  Sparkles, 
  FileText, 
  History,
  CheckCircle2,
  XCircle,
  RefreshCw,
  Settings
} from 'lucide-react';

export type PageId = 'dashboard' | 'knowledge-base' | 'workspace' | 'results' | 'history';

interface NavbarProps {
  currentPage: PageId;
  onSelectPage: (page: PageId) => void;
  isBackendConnected: boolean | null;
  llmProvider?: string;
  onRefreshHealth: () => void;
  onOpenSettings?: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({
  currentPage,
  onSelectPage,
  isBackendConnected,
  llmProvider,
  onRefreshHealth,
  onOpenSettings
}) => {
  const navItems = [
    { id: 'dashboard' as PageId, label: '工作空間', icon: LayoutDashboard },
    { id: 'knowledge-base' as PageId, label: '知識庫管理', icon: Library },
    { id: 'workspace' as PageId, label: '研究工作區', icon: Sparkles },
    { id: 'results' as PageId, label: '研究成果', icon: FileText },
    { id: 'history' as PageId, label: '任務紀錄', icon: History },
  ];

  return (
    <aside className="w-64 bg-slate-900 text-slate-100 flex flex-col justify-between border-r border-slate-800">
      <div>
        {/* Workspace Brand Header */}
        <div className="p-6 border-b border-slate-800">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-white shadow-md">
              AI
            </div>
            <div>
              <h1 className="text-base font-semibold text-white tracking-tight">AI Knowledge</h1>
              <p className="text-xs text-slate-400">個人知識工作站</p>
            </div>
          </div>
        </div>

        {/* Navigation Links */}
        <nav className="p-3 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = currentPage === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onSelectPage(item.id)}
                className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  active
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <Icon className={`w-4 h-4 ${active ? 'text-white' : 'text-slate-400'}`} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Backend Status Footer */}
      <div className="p-4 border-t border-slate-800 bg-slate-950/60">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            {isBackendConnected === true && (
              <>
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                <span className="text-xs text-emerald-400 font-medium">後端服務正常</span>
              </>
            )}
            {isBackendConnected === false && (
              <>
                <XCircle className="w-4 h-4 text-rose-400" />
                <span className="text-xs text-rose-400 font-medium">後端未連線</span>
              </>
            )}
            {isBackendConnected === null && (
              <>
                <RefreshCw className="w-4 h-4 text-amber-400 animate-spin" />
                <span className="text-xs text-amber-400 font-medium">連線檢測中...</span>
              </>
            )}
          </div>
          <button 
            onClick={onRefreshHealth}
            title="重新檢查後端連線"
            className="text-slate-400 hover:text-slate-200 p-1 rounded transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
        <button
          onClick={onOpenSettings}
          title="點擊切換模型引擎 (Gemini / OpenAI / Ollama / Mock)"
          className="w-full mt-2 pt-2 border-t border-slate-800/80 flex items-center justify-between text-[11px] hover:bg-slate-800/50 p-1.5 rounded-lg transition-colors cursor-pointer group text-left"
        >
          <span className="text-slate-400 group-hover:text-slate-200 flex items-center gap-1.5">
            <Settings className="w-3 h-3 text-slate-400 group-hover:text-indigo-400 transition-colors" />
            模型引擎:
          </span>
          <span className="font-mono text-indigo-400 font-semibold uppercase group-hover:underline">
            {llmProvider || 'MOCK'} ⚙
          </span>
        </button>
        <p className="text-[10px] text-slate-500 mt-1">SQLite + FastAPI 異步連線</p>
      </div>
    </aside>
  );
};
