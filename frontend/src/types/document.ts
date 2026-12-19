export interface DocumentChunk {
  id: string;
  chunk_index: number;
  page_number: number | null;
  start_char: number | null;
  end_char: number | null;
  content: string;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  file_type: string;
  file_size: number;
  file_hash: string;
  parse_status: 'PENDING' | 'PARSING' | 'COMPLETED' | 'FAILED';
  error_message: string | null;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentDetail extends DocumentItem {
  chunks: DocumentChunk[];
  preview_text: string | null;
}
