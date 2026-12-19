import React, { useState, useEffect } from 'react';
import { 
  X, 
  Settings as SettingsIcon, 
  CheckCircle2, 
  AlertCircle, 
  RefreshCw, 
  Cpu, 
  Cloud, 
  Bot, 
  Server,
  Key,
  ShieldCheck,
  Eye,
  EyeOff
} from 'lucide-react';
import { getLLMSettings, updateLLMSettings, testLLMConnection } from '../api/client';
import type { LLMSettings } from '../api/client';

interface SettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSettingsSaved: (newProvider: string) => void;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  isOpen,
  onClose,
  onSettingsSaved
}) => {
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  // Form states
  const [provider, setProvider] = useState<'mock' | 'gemini' | 'openai' | 'ollama'>('mock');
  const [geminiKey, setGeminiKey] = useState('');
  const [geminiModel, setGeminiModel] = useState('gemini-3.5-flash-lite');
  const [geminiKeyConfigured, setGeminiKeyConfigured] = useState(false);

  const [openaiKey, setOpenaiKey] = useState('');
  const [openaiModel, setOpenaiModel] = useState('gpt-4o-mini');
  const [openaiBaseUrl, setOpenaiBaseUrl] = useState('https://api.openai.com/v1');
  const [openaiKeyConfigured, setOpenaiKeyConfigured] = useState(false);

  const [ollamaBaseUrl, setOllamaBaseUrl] = useState('http://localhost:11434');
  const [ollamaModel, setOllamaModel] = useState('llama3.2');

  const [showGeminiKey, setShowGeminiKey] = useState(false);
  const [showOpenaiKey, setShowOpenaiKey] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    const fetchCurrent = async () => {
      try {
        setLoading(true);
        setStatusMessage(null);
        const data: LLMSettings = await getLLMSettings();
        setProvider(data.provider);
        setGeminiModel(data.gemini_model || 'gemini-3.5-flash-lite');
        setGeminiKeyConfigured(data.gemini_api_key_configured);
        setOpenaiModel(data.openai_model || 'gpt-4o-mini');
        setOpenaiBaseUrl(data.openai_base_url || 'https://api.openai.com/v1');
        setOpenaiKeyConfigured(data.openai_api_key_configured);
        setOllamaBaseUrl(data.ollama_base_url || 'http://localhost:11434');
        setOllamaModel(data.ollama_model || 'llama3.2');
      } catch (err: unknown) {
        console.error('Failed to load settings:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchCurrent();
  }, [isOpen]);

  if (!isOpen) return null;

  const handleTestConnection = async () => {
    try {
      setTesting(true);
      setStatusMessage(null);
      let payload: { provider: string; api_key?: string; model?: string; base_url?: string } = { provider };
      if (provider === 'gemini') {
        payload = { provider: 'gemini', api_key: geminiKey, model: geminiModel };
      } else if (provider === 'openai') {
        payload = { provider: 'openai', api_key: openaiKey, model: openaiModel, base_url: openaiBaseUrl };
      } else if (provider === 'ollama') {
        payload = { provider: 'ollama', base_url: ollamaBaseUrl, model: ollamaModel };
      }
      const res = await testLLMConnection(payload);
      setStatusMessage({ type: 'success', text: res.message });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '連線失敗，請檢查設定與網路連線。';
      setStatusMessage({ type: 'error', text: msg });
    } finally {
      setTesting(false);
    }
  };

  const handleSave = async () => {
    try {
      setSaving(true);
      setStatusMessage(null);
      await updateLLMSettings({
        provider,
        gemini_api_key: geminiKey,
        gemini_model: geminiModel,
        openai_api_key: openaiKey,
        openai_model: openaiModel,
        openai_base_url: openaiBaseUrl,
        ollama_base_url: ollamaBaseUrl,
        ollama_model: ollamaModel,
      });
      setStatusMessage({ type: 'success', text: `已成功切換並儲存為 ${provider.toUpperCase()} 引擎！` });
      onSettingsSaved(provider);
      setTimeout(() => {
        onClose();
      }, 900);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : '儲存失敗';
      setStatusMessage({ type: 'error', text: msg });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="p-5 border-b border-slate-100 flex items-center justify-between bg-slate-50/70">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-indigo-600 text-white flex items-center justify-center">
              <SettingsIcon className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-800">模型引擎設定 (LLM Settings)</h3>
              <p className="text-xs text-slate-500">切換真實雲端 API、本地 Ollama 或是模擬測試模式</p>
            </div>
          </div>
          <button 
            onClick={onClose}
            className="text-slate-400 hover:text-slate-600 p-1.5 rounded-lg hover:bg-slate-200/60 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 max-h-[75vh] overflow-y-auto space-y-6">
          {loading ? (
            <div className="p-8 text-center text-slate-400 text-sm">
              <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-indigo-600" />
              正在載入目前設定...
            </div>
          ) : (
            <>
              {/* Provider Selection Cards */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2.5">
                  選擇運算引擎 (Provider)
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                  {/* Mock Card */}
                  <div
                    onClick={() => setProvider('mock')}
                    className={`p-3 rounded-xl border-2 cursor-pointer transition-all ${
                      provider === 'mock'
                        ? 'border-indigo-600 bg-indigo-50/60 shadow-xs'
                        : 'border-slate-200 hover:border-slate-300 bg-white'
                    }`}
                  >
                    <div className="flex items-center gap-2 mb-1.5">
                      <Cpu className={`w-4 h-4 ${provider === 'mock' ? 'text-indigo-600' : 'text-slate-500'}`} />
                      <span className="text-xs font-bold text-slate-800">Mock 測試</span>
                    </div>
                    <p className="text-[11px] text-slate-500 leading-tight">
                      免金鑰、零成本、離線快速除錯與流程驗證
                    </p>
                  </div>

                  {/* Gemini Card */}
                  <div
                    onClick={() => setProvider('gemini')}
                    className={`p-3 rounded-xl border-2 cursor-pointer transition-all ${
                      provider === 'gemini'
                        ? 'border-indigo-600 bg-indigo-50/60 shadow-xs'
                        : 'border-slate-200 hover:border-slate-300 bg-white'
                    }`}
                  >
                    <div className="flex items-center gap-2 mb-1.5">
                      <Cloud className={`w-4 h-4 ${provider === 'gemini' ? 'text-indigo-600' : 'text-slate-500'}`} />
                      <span className="text-xs font-bold text-slate-800">Gemini</span>
                    </div>
                    <p className="text-[11px] text-slate-500 leading-tight">
                      Google 雲端 API，速度極快且免費額度豐富
                    </p>
                  </div>

                  {/* OpenAI Card */}
                  <div
                    onClick={() => setProvider('openai')}
                    className={`p-3 rounded-xl border-2 cursor-pointer transition-all ${
                      provider === 'openai'
                        ? 'border-indigo-600 bg-indigo-50/60 shadow-xs'
                        : 'border-slate-200 hover:border-slate-300 bg-white'
                    }`}
                  >
                    <div className="flex items-center gap-2 mb-1.5">
                      <Bot className={`w-4 h-4 ${provider === 'openai' ? 'text-indigo-600' : 'text-slate-500'}`} />
                      <span className="text-xs font-bold text-slate-800">OpenAI</span>
                    </div>
                    <p className="text-[11px] text-slate-500 leading-tight">
                      GPT-4o 或 DeepSeek 等相容端點
                    </p>
                  </div>

                  {/* Ollama Card */}
                  <div
                    onClick={() => setProvider('ollama')}
                    className={`p-3 rounded-xl border-2 cursor-pointer transition-all ${
                      provider === 'ollama'
                        ? 'border-indigo-600 bg-indigo-50/60 shadow-xs'
                        : 'border-slate-200 hover:border-slate-300 bg-white'
                    }`}
                  >
                    <div className="flex items-center gap-2 mb-1.5">
                      <Server className={`w-4 h-4 ${provider === 'ollama' ? 'text-indigo-600' : 'text-slate-500'}`} />
                      <span className="text-xs font-bold text-slate-800">本機 Ollama</span>
                    </div>
                    <p className="text-[11px] text-slate-500 leading-tight">
                      100% 離線私密、不聯網、無資安隱憂
                    </p>
                  </div>
                </div>
              </div>

              {/* Dynamic Parameter Settings */}
              <div className="bg-slate-50/60 border border-slate-200/80 rounded-xl p-4.5 space-y-4">
                {provider === 'mock' && (
                  <div className="flex items-start gap-3 text-xs text-slate-600">
                    <ShieldCheck className="w-5 h-5 text-indigo-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold text-slate-800 mb-1">Mock 模擬模式特點：</p>
                      <ul className="list-disc list-inside space-y-1 text-slate-600">
                        <li>無需設定任何 API Key，也無需在本機下載大型模型。</li>
                        <li>自動從上傳文件中擷取真實段落，模擬完整的 Agent 規劃、檢索與嚴格引用查證。</li>
                        <li>適合介面操作體驗、流程展示與離線快速測試。</li>
                      </ul>
                    </div>
                  </div>
                )}

                {provider === 'gemini' && (
                  <div className="space-y-3.5">
                    <div>
                      <div className="flex items-center justify-between mb-1">
                        <label className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                          <Key className="w-3.5 h-3.5 text-indigo-600" />
                          Gemini API Key
                        </label>
                        {geminiKeyConfigured && (
                          <span className="text-[11px] text-emerald-600 font-medium">✓ 已配置過金鑰 (留空則保持原金鑰)</span>
                        )}
                      </div>
                      <div className="relative">
                        <input
                          type={showGeminiKey ? 'text' : 'password'}
                          value={geminiKey}
                          onChange={(e) => setGeminiKey(e.target.value)}
                          placeholder={geminiKeyConfigured ? '•••••••••••••••••••••••• (如需更換請輸入新金鑰)' : '輸入 AIzaSy 開頭的 Gemini API Key'}
                          className="w-full text-xs px-3 py-2 pr-9 bg-white border border-slate-200 rounded-lg outline-none focus:border-indigo-600 font-mono"
                        />
                        <button
                          type="button"
                          onClick={() => setShowGeminiKey(!showGeminiKey)}
                          className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-600"
                        >
                          {showGeminiKey ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                        </button>
                      </div>
                      <p className="text-[11px] text-slate-500 mt-1">
                        可至 Google AI Studio 免費申請 API Key。
                      </p>
                    </div>

                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">模型名稱 (Model Name)</label>
                      <select
                        value={geminiModel}
                        onChange={(e) => setGeminiModel(e.target.value)}
                        className="w-full text-xs px-3 py-2 bg-white border border-slate-200 rounded-lg outline-none focus:border-indigo-600 font-mono"
                      >
                        <option value="gemini-3.5-flash-lite">gemini-3.5-flash-lite (推薦：額度最高、極速輕量)</option>
                        <option value="gemini-3.1-flash-lite">gemini-3.1-flash-lite (高額度、高性價比)</option>
                        <option value="gemini-3-flash-preview">gemini-3-flash-preview (標準 Flash 預覽版)</option>
                        <option value="gemini-2.5-pro">gemini-2.5-pro (強大推理、長上下文)</option>
                        <option value="gemini-1.5-flash">gemini-1.5-flash (舊版相容)</option>
                      </select>
                    </div>
                  </div>
                )}

                {provider === 'openai' && (
                  <div className="space-y-3.5">
                    <div>
                      <div className="flex items-center justify-between mb-1">
                        <label className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                          <Key className="w-3.5 h-3.5 text-indigo-600" />
                          OpenAI / 相容 API Key
                        </label>
                        {openaiKeyConfigured && (
                          <span className="text-[11px] text-emerald-600 font-medium">✓ 已配置過金鑰 (留空則保持原金鑰)</span>
                        )}
                      </div>
                      <div className="relative">
                        <input
                          type={showOpenaiKey ? 'text' : 'password'}
                          value={openaiKey}
                          onChange={(e) => setOpenaiKey(e.target.value)}
                          placeholder={openaiKeyConfigured ? '•••••••••••••••••••••••• (如需更換請輸入新金鑰)' : '輸入 sk-... API Key'}
                          className="w-full text-xs px-3 py-2 pr-9 bg-white border border-slate-200 rounded-lg outline-none focus:border-indigo-600 font-mono"
                        />
                        <button
                          type="button"
                          onClick={() => setShowOpenaiKey(!showOpenaiKey)}
                          className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-600"
                        >
                          {showOpenaiKey ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                        </button>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">模型名稱</label>
                        <input
                          type="text"
                          value={openaiModel}
                          onChange={(e) => setOpenaiModel(e.target.value)}
                          placeholder="gpt-4o-mini 或 deepseek-chat"
                          className="w-full text-xs px-3 py-2 bg-white border border-slate-200 rounded-lg outline-none focus:border-indigo-600 font-mono"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">Base URL (選填)</label>
                        <input
                          type="text"
                          value={openaiBaseUrl}
                          onChange={(e) => setOpenaiBaseUrl(e.target.value)}
                          placeholder="https://api.openai.com/v1"
                          className="w-full text-xs px-3 py-2 bg-white border border-slate-200 rounded-lg outline-none focus:border-indigo-600 font-mono"
                        />
                      </div>
                    </div>
                  </div>
                )}

                {provider === 'ollama' && (
                  <div className="space-y-3.5">
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">Ollama 服務位址</label>
                        <input
                          type="text"
                          value={ollamaBaseUrl}
                          onChange={(e) => setOllamaBaseUrl(e.target.value)}
                          placeholder="http://localhost:11434"
                          className="w-full text-xs px-3 py-2 bg-white border border-slate-200 rounded-lg outline-none focus:border-indigo-600 font-mono"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">本機模型名稱</label>
                        <input
                          type="text"
                          value={ollamaModel}
                          onChange={(e) => setOllamaModel(e.target.value)}
                          placeholder="llama3.2 或 qwen2.5"
                          className="w-full text-xs px-3 py-2 bg-white border border-slate-200 rounded-lg outline-none focus:border-indigo-600 font-mono"
                        />
                      </div>
                    </div>
                    <p className="text-[11px] text-slate-500">
                      請確認本機已執行 <code className="bg-slate-200 px-1 py-0.5 rounded">ollama run {ollamaModel || 'llama3.2'}</code>
                    </p>
                  </div>
                )}
              </div>

              {/* Status Banner */}
              {statusMessage && (
                <div className={`p-3 rounded-lg text-xs flex items-center gap-2 ${
                  statusMessage.type === 'success' 
                    ? 'bg-emerald-50 border border-emerald-200 text-emerald-800' 
                    : 'bg-rose-50 border border-rose-200 text-rose-800'
                }`}>
                  {statusMessage.type === 'success' ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  ) : (
                    <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                  )}
                  <span>{statusMessage.text}</span>
                </div>
              )}
            </>
          )}
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-slate-100 bg-slate-50/70 flex items-center justify-between">
          <div>
            {provider !== 'mock' && (
              <button
                type="button"
                onClick={handleTestConnection}
                disabled={testing || saving}
                className="px-3.5 py-1.5 bg-white border border-slate-200 text-slate-700 hover:bg-slate-100 rounded-lg text-xs font-medium transition-colors cursor-pointer disabled:opacity-50 flex items-center gap-1.5"
              >
                {testing ? <RefreshCw className="w-3.5 h-3.5 animate-spin text-indigo-600" /> : null}
                {testing ? '連線測試中...' : '測試連線'}
              </button>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 border border-slate-200 text-slate-700 hover:bg-slate-100 rounded-lg text-xs font-medium transition-colors cursor-pointer"
            >
              取消
            </button>
            <button
              type="button"
              onClick={handleSave}
              disabled={saving}
              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-medium shadow-xs transition-colors cursor-pointer disabled:opacity-50 flex items-center gap-1.5"
            >
              {saving ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : null}
              {saving ? '正在儲存...' : '儲存並即時套用'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
