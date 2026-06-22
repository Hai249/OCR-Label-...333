import axios from "axios";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
export const API_ORIGIN = BASE_URL.replace(/\/api\/v1\/?$/, "");
const api = axios.create({ baseURL: BASE_URL });

export interface BoundingBox {
  text: string;
  x: number; y: number; w: number; h: number; conf: number;
}

export interface OCRLine extends BoundingBox {
  source: string;
}

export interface ProductFields {
  [key: string]: string | undefined;
  product_name?:       string;
  brand?:              string;
  category?:           string;
  model?:              string;
  manufacturer?:       string;
  batch_number?:       string;
  manufacturing_date?: string;
  expiry_date?:        string;
  net_weight?:         string;
  barcode?:            string;
  origin?:             string;
  distributor?:        string;
  ingredients?:        string;
  usage?:              string;
  storage_conditions?: string;
  warning?:            string;
}

export interface FieldDetail {
  value?: string | null;
  source_text?: string | null;
  confidence?: number;
  need_review?: boolean;
  source?: string;
  warning?: string | null;
}

export interface OCRResult {
  file_id:          string;
  raw_text:         string;
  label_text?:      string;
  bounding_boxes:   BoundingBox[];
  ocr_lines?:        OCRLine[];
  fields:           ProductFields;
  field_details?:   Record<string, FieldDetail>;
  confidence_score: number;
  status?:          string;
  ocr_quality?:     {
    status?: "good" | "fair" | "poor";
    avg_confidence?: number;
    readable_ratio?: number;
    useful_tokens?: number;
    source?: string;
    engines?: string[];
    gemini_vision?: boolean;
    gemini_available?: boolean;
    gemini_transcript_chars?: number;
  };
}

export interface OCRResponse {
  success: boolean;
  data?:   OCRResult;
  error?:  string;
}

export interface SearchItem {
  file_id: string;
  score: number;
  keyword_score?: number;
  semantic_score?: number;
  original_filename?: string;
  image_url?: string;
  confidence_score?: number;
  status?: string;
  product_name?: string;
  brand?: string;
  barcode?: string;
  fields?: Record<string, any>;
  raw_text_preview?: string;
  source_text?: string;
  created_at?: string;
}

export interface SearchResponse {
  success: boolean;
  query: string;
  total: number;
  items: SearchItem[];
}

export interface ChatResponse {
  answer: string;
  sources: SearchItem[];
}

export interface SearchRecord {
  file_id: string;
  original_filename?: string;
  original_path?: string;
  image_url?: string;
  preprocessed_path?: string;
  raw_text?: string;
  bounding_boxes?: BoundingBox[];
  fields?: Record<string, any>;
  confidence_score?: number;
  status?: string;
  searchable_text?: string;
  has_embedding?: boolean;
  created_at?: string;
}

export interface SearchRecordResponse {
  success: boolean;
  data?: SearchRecord;
}

export async function uploadLabel(file: File, geminiApiKey?: string): Promise<OCRResponse> {
  const form = new FormData();
  form.append("file", file);
  if (geminiApiKey?.trim()) {
    form.append("gemini_api_key", geminiApiKey.trim());
  }
  const { data } = await api.post<OCRResponse>("/ocr/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function getResult(fileId: string): Promise<OCRResponse> {
  const { data } = await api.get<OCRResponse>(`/ocr/results/${fileId}`);
  return data;
}

export async function analyzeIndexedImage(fileId: string, geminiApiKey?: string): Promise<OCRResponse> {
  const form = new FormData();
  if (geminiApiKey?.trim()) {
    form.append("gemini_api_key", geminiApiKey.trim());
  }
  const { data } = await api.post<OCRResponse>(`/ocr/analyze/${fileId}`, form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function searchProducts(query: string, limit = 8): Promise<SearchResponse> {
  const { data } = await api.get<SearchResponse>("/search", {
    params: { q: query, limit },
  });
  return data;
}

export async function getSearchRecord(fileId: string): Promise<SearchRecordResponse> {
  const { data } = await api.get<SearchRecordResponse>(`/search/${fileId}`);
  return data;
}

export async function askGemini(
  question: string,
  fileId?: string,
  geminiApiKey?: string,
  allowExternal = false,
): Promise<ChatResponse> {
  const { data } = await api.post<ChatResponse>("/chat", {
    question,
    file_id: fileId,
    gemini_api_key: geminiApiKey?.trim() || undefined,
    allow_external: allowExternal,
  });
  return data;
}

export function toAbsoluteImageUrl(url?: string) {
  if (!url) return "";
  if (/^https?:\/\//i.test(url)) return url;
  return `${API_ORIGIN}${url.startsWith("/") ? "" : "/"}${url}`;
}
