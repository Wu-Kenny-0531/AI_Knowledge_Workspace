import axios from 'axios';
import type { DocumentItem, DocumentDetail, DocumentChunk } from '../types/document';

export const apiClient = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  database: string;
  llm_provider?: string;
}

export interface DocumentSummary {
  executive_summary: string;
  key_findings: string[];
  main_topics: string[];
  conclusions: string;
}

export interface StartTaskParams {
  topic: string;
  research_questions: string[];
  document_ids: string[];
  output_depth?: string;
}

export interface TaskItem {
  id: string;
  topic: string;
  research_questions: string[];
  output_depth: string;
  status: string;
  document_count: number;
  created_at: string;
}

export interface ExecutionLogItem {
  step: number;
  node: string;
  tool: string | null;
  message: string;
  created_at: string;
}

export interface TaskDetail extends TaskItem {
  has_result: boolean;
  executions: ExecutionLogItem[];
}

export interface CitationDetail {
  id: string;
  citation_index: number;
  chunk_id: string | null;
  document_id: string;
  filename: string | null;
  page_number: number | null;
  quoted_snippet: string;
  claim_text: string | null;
  confidence_score: number;
  is_verified: boolean;
  status_message: string;
}

export interface ResultDetail {
  id: string;
  task_id: string;
  topic: string;
  executive_summary: string | null;
  comparative_analysis: string | null;
  contradictions: string | null;
  information_gaps: string | null;
  full_markdown_report: string;
  action_recommendations: string | null;
  review_status: 'DRAFT' | 'CONFIRMED';
  created_at: string;
  updated_at: string;
  citations: CitationDetail[];
}

export const checkHealth = async (): Promise<HealthResponse> => {
  const response = await apiClient.get<HealthResponse>('/health');
  return response.data;
};

// Document APIs
export const getDocuments = async (query?: string): Promise<DocumentItem[]> => {
  const params = query ? { query } : {};
  const response = await apiClient.get<DocumentItem[]>('/v1/documents', { params });
  return response.data;
};

export const getDocumentDetail = async (id: string): Promise<DocumentDetail> => {
  const response = await apiClient.get<DocumentDetail>(`/v1/documents/${id}`);
  return response.data;
};

export const getDocumentChunks = async (id: string): Promise<DocumentChunk[]> => {
  const response = await apiClient.get<DocumentChunk[]>(`/v1/documents/${id}/chunks`);
  return response.data;
};

export const uploadDocuments = async (files: File[]): Promise<DocumentItem[]> => {
  const formData = new FormData();
  files.forEach((file) => {
    formData.append('files', file);
  });

  const response = await apiClient.post<{ message: string; documents: DocumentItem[] }>(
    '/v1/documents/upload',
    formData,
    {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    }
  );
  return response.data.documents;
};

export const deleteDocument = async (id: string): Promise<void> => {
  await apiClient.delete(`/v1/documents/${id}`);
};

export interface StorageSyncResponse {
  message: string;
  synced: number;
  removed: number;
  total: number;
}

export const syncStorageDocuments = async (): Promise<StorageSyncResponse> => {
  const response = await apiClient.post<StorageSyncResponse>('/v1/documents/sync');
  return response.data;
};

// Tool APIs
export const summarizeDocument = async (documentId: string): Promise<DocumentSummary> => {
  const response = await apiClient.post<DocumentSummary>(`/v1/tools/summarize/${documentId}`);
  return response.data;
};

// Task & Agent APIs
export const startResearchTask = async (params: StartTaskParams): Promise<{ message: string; task_id: string; status: string }> => {
  const response = await apiClient.post('/v1/tasks/start', params);
  return response.data;
};

export const getTasks = async (): Promise<TaskItem[]> => {
  const response = await apiClient.get<TaskItem[]>('/v1/tasks');
  return response.data;
};

export const getTaskDetail = async (taskId: string): Promise<TaskDetail> => {
  const response = await apiClient.get<TaskDetail>(`/v1/tasks/${taskId}`);
  return response.data;
};

export const deleteTask = async (taskId: string): Promise<void> => {
  await apiClient.delete(`/v1/tasks/${taskId}`);
};

// Results & Citation APIs
export const getLatestResult = async (): Promise<ResultDetail> => {
  const response = await apiClient.get<ResultDetail>('/v1/results/latest');
  return response.data;
};

export const getResultByTask = async (taskId: string): Promise<ResultDetail> => {
  const response = await apiClient.get<ResultDetail>(`/v1/results/${taskId}`);
  return response.data;
};

export const updateResult = async (resultId: string, data: { full_markdown_report: string; executive_summary?: string }): Promise<ResultDetail> => {
  const response = await apiClient.put<ResultDetail>(`/v1/results/${resultId}`, data);
  return response.data;
};

export const confirmResult = async (resultId: string): Promise<ResultDetail> => {
  const response = await apiClient.post<ResultDetail>(`/v1/results/${resultId}/confirm`);
  return response.data;
};

// Knowledge Graph API
export interface GraphNodeData {
  label: string;
  citation_index?: number;
  chunk_id?: string | null;
  page_number?: number | null;
  filename?: string | null;
  quoted_snippet?: string | null;
  node_type: string;
}

export interface GraphNode {
  id: string;
  type: string;
  label: string;
  data: GraphNodeData;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
}

export interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export const getResultGraph = async (resultId: string): Promise<GraphData> => {
  const response = await apiClient.get<GraphData>(`/v1/results/${resultId}/graph`);
  return response.data;
};

// ── Research Copilot / Follow-up Q&A APIs ─────────────────────────────────
export interface ChatCitationItem {
  chunk_id?: string | null;
  filename: string;
  page_number?: number | null;
  snippet: string;
}

export interface ChatMessageItem {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations: ChatCitationItem[];
  created_at: string;
}

export interface AskQuestionResponse {
  user_message: ChatMessageItem;
  assistant_message: ChatMessageItem;
}

export const getChatHistory = async (resultId: string): Promise<ChatMessageItem[]> => {
  const response = await apiClient.get<ChatMessageItem[]>(`/v1/results/${resultId}/chat`);
  return response.data;
};

export const getChatSuggestions = async (resultId: string): Promise<string[]> => {
  const response = await apiClient.get<{ suggestions: string[] }>(`/v1/results/${resultId}/chat/suggestions`);
  return response.data.suggestions;
};

export const askFollowUpQuestion = async (resultId: string, question: string): Promise<AskQuestionResponse> => {
  const response = await apiClient.post<AskQuestionResponse>(`/v1/results/${resultId}/chat`, { question });
  return response.data;
};

export const clearChatHistory = async (resultId: string): Promise<void> => {
  await apiClient.delete(`/v1/results/${resultId}/chat`);
};

// Settings APIs
export interface LLMSettings {
  provider: 'mock' | 'gemini' | 'openai' | 'ollama';
  gemini_api_key_configured: boolean;
  gemini_model: string;
  openai_api_key_configured: boolean;
  openai_model: string;
  openai_base_url?: string;
  ollama_base_url: string;
  ollama_model: string;
}

export interface UpdateLLMSettingsPayload {
  provider: string;
  gemini_api_key?: string;
  gemini_model?: string;
  openai_api_key?: string;
  openai_model?: string;
  openai_base_url?: string;
  ollama_base_url?: string;
  ollama_model?: string;
}

export const getLLMSettings = async (): Promise<LLMSettings> => {
  const response = await apiClient.get<LLMSettings>('/v1/settings/llm');
  return response.data;
};

export const updateLLMSettings = async (payload: UpdateLLMSettingsPayload): Promise<{ message: string; current_provider: string }> => {
  const response = await apiClient.post('/v1/settings/llm', payload);
  return response.data;
};

export const testLLMConnection = async (payload: { provider: string; api_key?: string; model?: string; base_url?: string }): Promise<{ status: string; message: string }> => {
  const response = await apiClient.post('/v1/settings/test', payload);
  return response.data;
};
