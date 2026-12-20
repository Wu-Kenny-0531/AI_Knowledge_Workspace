import React, { useState, useEffect } from 'react';
import { History, CheckCircle2, AlertCircle, RefreshCw, ChevronDown, ChevronUp, Brain, FileText, Trash2 } from 'lucide-react';
import { getTasks, getTaskDetail, deleteTask } from '../api/client';
import type { TaskItem, TaskDetail } from '../api/client';
import type { PageId } from '../components/layout/Navbar';

interface TaskHistoryProps {
  onNavigate?: (page: PageId, taskId?: string) => void;
}

export const TaskHistory: React.FC<TaskHistoryProps> = ({ onNavigate }) => {
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [expandedTaskId, setExpandedTaskId] = useState<string | null>(null);
  const [taskDetail, setTaskDetail] = useState<TaskDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const loadTasks = () => {
    setLoading(true);
    getTasks()
      .then((data) => setTasks(data))
      .catch((err) => console.error('Failed to load tasks:', err))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadTasks();
  }, []);

  const handleDeleteTask = async (e: React.MouseEvent, taskId: string) => {
    e.stopPropagation();
    if (!window.confirm('確定要刪除這筆歷史任務紀錄嗎？')) return;
    try {
      await deleteTask(taskId);
      loadTasks();
    } catch (err) {
      console.error('Failed to delete task:', err);
    }
  };

  const handleToggleExpand = async (taskId: string) => {
    if (expandedTaskId === taskId) {
      setExpandedTaskId(null);
      setTaskDetail(null);
      return;
    }
    setExpandedTaskId(taskId);
    setDetailLoading(true);
    try {
      const detail = await getTaskDetail(taskId);
      setTaskDetail(detail);
    } catch (e) {
      console.error('Failed to fetch task detail:', e);
    } finally {
      setDetailLoading(false);
    }
  };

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
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">任務紀錄與 Agent 審計日誌</h2>
          <p className="text-sm text-slate-500">
            檢視歷次研究任務紀錄、Agent 思維推論步驟、工具呼叫歷程與產出報告狀態。
          </p>
        </div>
        <button
          onClick={loadTasks}
          title="重新整理"
          className="p-2 text-slate-400 hover:text-slate-600 rounded-lg transition-colors cursor-pointer"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {/* Task List */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs overflow-hidden">
        <div className="p-4 border-b border-slate-100 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <History className="w-4 h-4 text-indigo-600" />
            歷史研究任務 ({tasks.length})
          </h3>
        </div>

        {loading && tasks.length === 0 ? (
          <div className="p-10 text-center text-slate-400 text-sm">
            <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 text-indigo-500" />
            載入歷史任務中...
          </div>
        ) : tasks.length === 0 ? (
          <div className="p-10 text-center text-slate-400 text-sm">
            尚無執行紀錄。在「研究工作區」啟動分析後，所有的自主規劃與工具呼叫過程都會在此完整存檔。
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {tasks.map((task) => {
              const isExpanded = expandedTaskId === task.id;
              return (
                <div key={task.id} className="transition-colors hover:bg-slate-50/50">
                  <div 
                    onClick={() => handleToggleExpand(task.id)}
                    className="p-4 flex items-center justify-between cursor-pointer"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-sm text-slate-900">
                          {task.topic}
                        </span>
                        {task.status === 'COMPLETED' || task.status === 'AWAITING_REVIEW' ? (
                          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded">
                            <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                            已完成 / 待審查
                          </span>
                        ) : task.status === 'RUNNING' ? (
                          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">
                            <RefreshCw className="w-3 h-3 animate-spin text-indigo-600" />
                            執行中
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-rose-700 bg-rose-50 px-2 py-0.5 rounded">
                            <AlertCircle className="w-3 h-3 text-rose-600" />
                            失敗
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-slate-500 flex items-center gap-3">
                        <span>文獻數量：{task.document_count} 份</span>
                        <span>·</span>
                        <span>建立時間：{formatDate(task.created_at)}</span>
                        <span>·</span>
                        <span className="uppercase text-[10px] font-mono text-slate-400">{task.output_depth}</span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        onClick={(e) => handleDeleteTask(e, task.id)}
                        title="刪除此任務紀錄"
                        className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                      {isExpanded ? (
                        <ChevronUp className="w-4 h-4 text-slate-400" />
                      ) : (
                        <ChevronDown className="w-4 h-4 text-slate-400" />
                      )}
                    </div>
                  </div>

                  {/* Expanded Detail Panel */}
                  {isExpanded && (
                    <div className="p-4 bg-slate-50 border-t border-slate-100 space-y-4">
                      {/* Questions */}
                      <div>
                        <div className="text-xs font-semibold text-slate-600 mb-1">研究問題設定：</div>
                        <ul className="text-xs text-slate-700 list-disc list-inside space-y-0.5">
                          {task.research_questions.map((q, i) => (
                            <li key={i}>{q}</li>
                          ))}
                        </ul>
                      </div>

                      {/* Execution Logs */}
                      <div>
                        <div className="text-xs font-semibold text-slate-600 mb-2 flex items-center gap-1.5">
                          <Brain className="w-3.5 h-3.5 text-indigo-600" />
                          Agent 思考與工具執行審計軌跡：
                        </div>

                        {detailLoading ? (
                          <div className="py-4 text-center text-xs text-slate-400">載入軌跡中...</div>
                        ) : taskDetail && taskDetail.executions.length > 0 ? (
                          <div className="bg-slate-900 rounded-lg p-3 text-xs font-mono text-slate-200 space-y-2 max-h-48 overflow-y-auto">
                            {taskDetail.executions.map((e, idx) => (
                              <div key={idx} className="flex items-start gap-2">
                                <span className="text-indigo-400">#{e.step}</span>
                                <span className="text-emerald-400 font-semibold">[{e.node}]</span>
                                {e.tool && <span className="text-amber-400">({e.tool})</span>}
                                <span className="text-slate-300">{e.message}</span>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="text-xs text-slate-400 italic">尚無軌跡紀錄。</div>
                        )}
                      </div>

                      {/* Action buttons */}
                      <div className="flex justify-end pt-1">
                        <button
                          onClick={() => onNavigate && onNavigate('results', task.id)}
                          className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-800 cursor-pointer"
                        >
                          <FileText className="w-3.5 h-3.5" />
                          前往成果頁面檢視完整報告
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
