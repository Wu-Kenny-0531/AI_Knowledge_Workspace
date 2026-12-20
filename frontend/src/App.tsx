import React, { useState, useEffect, useCallback } from 'react';
import { Navbar } from './components/layout/Navbar';
import type { PageId } from './components/layout/Navbar';
import { Dashboard } from './pages/Dashboard';
import { KnowledgeBase } from './pages/KnowledgeBase';
import { ResearchWorkspace } from './pages/ResearchWorkspace';
import { ResearchResults } from './pages/ResearchResults';
import { TaskHistory } from './pages/TaskHistory';
import { SettingsModal } from './components/SettingsModal';
import { checkHealth } from './api/client';
import { AlertCircle } from 'lucide-react';

export const App: React.FC = () => {
  const [currentPage, setCurrentPage] = useState<PageId>('dashboard');
  const [selectedResultTaskId, setSelectedResultTaskId] = useState<string | null>(null);
  const [isBackendConnected, setIsBackendConnected] = useState<boolean | null>(null);
  const [llmProvider, setLlmProvider] = useState<string>('mock');
  const [isSettingsOpen, setIsSettingsOpen] = useState<boolean>(false);

  const handleNavigate = useCallback((page: PageId, taskId?: string) => {
    if (taskId) {
      setSelectedResultTaskId(taskId);
    }
    setCurrentPage(page);
  }, []);

  const fetchHealth = useCallback(async () => {
    try {
      setIsBackendConnected(null);
      const data = await checkHealth();
      if (data.status === 'healthy') {
        setIsBackendConnected(true);
        if (data.llm_provider) {
          setLlmProvider(data.llm_provider);
        }
      } else {
        setIsBackendConnected(false);
      }
    } catch {
      setIsBackendConnected(false);
    }
  }, []);

  useEffect(() => {
    fetchHealth();
  }, [fetchHealth]);

  return (
    <div className="flex h-screen bg-slate-50 text-slate-900 font-sans antialiased overflow-hidden">
      {/* Sidebar Navigation */}
      <Navbar
        currentPage={currentPage}
        onSelectPage={setCurrentPage}
        isBackendConnected={isBackendConnected}
        llmProvider={llmProvider}
        onRefreshHealth={fetchHealth}
        onOpenSettings={() => setIsSettingsOpen(true)}
      />

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col overflow-hidden">
        {/* Top Notification if backend is offline */}
        {isBackendConnected === false && (
          <div className="bg-rose-50 border-b border-rose-200 px-6 py-2.5 flex items-center justify-between text-xs text-rose-800">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
              <span>無法連線至後端服務 (http://127.0.0.1:8000)。請確認後端 FastAPI 服務已啟動。</span>
            </div>
            <button
              onClick={fetchHealth}
              className="text-rose-700 underline font-medium hover:text-rose-900 cursor-pointer"
            >
              重試連線
            </button>
          </div>
        )}

        {/* Dynamic Page Content */}
        <div className="flex-1 overflow-y-auto p-8">
          <div className="max-w-6xl mx-auto">
            {currentPage === 'dashboard' && (
              <Dashboard onNavigate={handleNavigate} />
            )}
            {currentPage === 'knowledge-base' && <KnowledgeBase />}
            {currentPage === 'workspace' && (
              <ResearchWorkspace 
                onNavigate={handleNavigate} 
                onOpenSettings={() => setIsSettingsOpen(true)}
                llmProvider={llmProvider}
              />
            )}
            {currentPage === 'results' && (
              <ResearchResults
                selectedTaskId={selectedResultTaskId}
                onSelectTaskId={setSelectedResultTaskId}
              />
            )}
            {currentPage === 'history' && <TaskHistory onNavigate={handleNavigate} />}
          </div>
        </div>
      </main>

      {/* Global LLM Settings Modal */}
      <SettingsModal
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        onSettingsSaved={(newProvider) => {
          setLlmProvider(newProvider);
          fetchHealth();
        }}
      />
    </div>
  );
};

export default App;
