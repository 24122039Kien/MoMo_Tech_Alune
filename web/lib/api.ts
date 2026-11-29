import type { components } from "./types.gen";

// Type lấy từ types.gen.ts (sinh tự động từ OpenAPI của backend: `npm run gen:types`).
export type HealthResponse = components["schemas"]["HealthResponse"];

const ENV_API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export function getApiUrl(): string {
  if (typeof window !== "undefined") {
    const host = window.location.hostname;
    if (host && host !== "localhost" && host !== "127.0.0.1") {
      try {
        const parsed = new URL(ENV_API_URL);
        if (parsed.hostname === "localhost" || parsed.hostname === "127.0.0.1") {
          parsed.hostname = host;
          return parsed.toString().replace(/\/$/, "");
        }
      } catch {
        return `http://${host}:8000`;
      }
    }
  }
  return ENV_API_URL;
}

export const API_URL = ENV_API_URL;

async function extractErrorMessage(res: Response, fallback: string): Promise<string> {
  const headerReqId = res.headers.get("X-Request-ID");
  try {
    const data = (await res.json()) as {
      detail?: string;
      message?: string;
      error?: { message_vi?: string; request_id?: string };
    };
    const msg = data.error?.message_vi ?? data.message ?? data.detail ?? fallback;
    const reqId = data.error?.request_id ?? headerReqId;
    return reqId ? `${msg} (mã #${reqId})` : msg;
  } catch {
    return headerReqId ? `${fallback} (mã #${headerReqId})` : fallback;
  }
}

export async function apiGet<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${getApiUrl()}${path}`, {
    ...init,
    headers: { Accept: "application/json", ...init?.headers },
  });
  if (!res.ok) {
    throw new Error(await extractErrorMessage(res, `GET ${path} thất bại (${res.status})`));
  }
  return (await res.json()) as T;
}

export async function apiPost<T>(
  path: string,
  body: unknown,
  userId?: string,
  signal?: AbortSignal,
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
  };
  if (userId) headers["X-User-Id"] = userId;

  const res = await fetch(`${getApiUrl()}${path}`, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok) {
    throw new Error(await extractErrorMessage(res, `POST ${path} thất bại (${res.status})`));
  }
  return (await res.json()) as T;
}

export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiGet<HealthResponse>("/api/health", { signal });
}

// ---------- Backend contract types (alune/schemas.py) ----------

export interface EvidenceItem {
  evidence_id: string;
  kind: "feature" | "transactions" | "calculation" | "model_factor" | "scam_signal";
  label_vi: string;
  value?: number | string | null;
  unit?: string | null;
  tx_ids?: string[];
}

export interface AnswerBlock {
  text: string;
  evidence_ids: string[];
}

export interface Recommendation {
  type: "installment" | "pay_now" | "snpl" | "wait" | "block_transfer" | "info";
  title_vi: string;
  option_id?: string | null;
}

export interface ChatCard {
  type: "credit_readiness" | "plan_compare" | "scam_alert" | "tx_list" | "what_if";
  data: Record<string, unknown>;
}

export interface CashflowMonth {
  month: string;
  income_min: number;
  essentials_avg: number;
  payment: number;
  leftover: number;
}

export interface PlanOption {
  option_id: string;
  type: "pay_now" | "snpl" | "installment" | "wait";
  title_vi: string;
  monthly_payment: number;
  months: number;
  total_cost: number;
  fee: number;
  down_payment: number;
  affordable: boolean;
  payment_to_min_income: number;
  cashflow?: CashflowMonth[];
  evidence_ids?: string[];
}

export interface ChatMeta {
  claims_total: number;
  claims_grounded: number;
  regenerated: boolean;
  fallback: boolean;
  tools_called: string[];
  latency_ms: number;
}

export interface ChatResponse {
  conversation_id: string;
  answer_blocks: AnswerBlock[];
  recommendation: Recommendation | null;
  alternatives: PlanOption[];
  cards: ChatCard[];
  evidence: Record<string, EvidenceItem>;
  meta: ChatMeta;
}

export interface ScamSignal {
  source: "rule" | "llm";
  code: string;
  quote: string;
  reason_vi: string;
}

export interface SafeAlternative {
  type: "open_plan" | "call_hotline" | "ask_family";
  title_vi: string;
}

export interface ScamResult {
  check_id: string;
  risk: "low" | "medium" | "high";
  score: number;
  scam_type: string;
  signals: ScamSignal[];
  advice_vi: string;
  safe_alternatives: SafeAlternative[];
  evidence_ids: string[];
}

export interface DecisionReason {
  text_vi: string;
  evidence_id?: string | null;
}

export interface Decision {
  status: "approve" | "counter_offer" | "save_first";
  tier: "T0" | "T1" | "T2";
  max_limit: number;
  allowed_tenors: number[];
  min_down_payment: number;
  reasons: DecisionReason[];
}

export interface PlanResponse {
  decision: Decision;
  options: PlanOption[];
}

export interface CreditFactor {
  feature: string;
  label_vi: string;
  direction: "+" | "-";
  impact: number;
  sentence_vi: string;
  evidence_id: string;
}

export interface CreditResult {
  tier: "T0" | "T1" | "T2";
  pd: number;
  scorecard_points: number;
  model_version: string;
  factors: CreditFactor[];
}

export interface WhatIfChange {
  feature: string;
  label_vi: string;
  from_value: number;
  to_value: number;
  action_vi: string;
}

export interface WhatIfPath {
  changes: WhatIfChange[];
  weeks_needed: number;
  resulting_tier: "T0" | "T1" | "T2";
  resulting_pd: number;
}

export interface CreditReadinessResponse {
  user_id: string;
  credit: CreditResult;
  what_if: WhatIfPath[];
  evidence: Record<string, EvidenceItem>;
}

// ---------- Endpoint helpers ----------

export function sendChat(
  userId: string,
  message: string,
  conversationId?: string,
): Promise<ChatResponse> {
  return apiPost<ChatResponse>(
    "/api/chat",
    { message, conversation_id: conversationId ?? null },
    userId,
  );
}

export function checkScam(
  text: string,
  extra?: { recipientName?: string; recipientAccount?: string; amount?: number },
): Promise<ScamResult> {
  return apiPost<ScamResult>("/api/scam/check", {
    text,
    recipient_name: extra?.recipientName ?? null,
    recipient_account: extra?.recipientAccount ?? null,
    amount: extra?.amount ?? null,
  });
}

export function createPurchasePlan(
  userId: string,
  amount: number,
  item: string,
): Promise<PlanResponse> {
  return apiPost<PlanResponse>("/api/plan", { amount, item }, userId);
}

export function getCreditReadiness(userId: string): Promise<CreditReadinessResponse> {
  return apiGet<CreditReadinessResponse>("/api/credit/readiness", {
    headers: { "X-User-Id": userId },
  });
}

export interface ReceiptScanResponse {
  kind: "expense" | "income";
  amount: number;
  counterparty: string;
  category: string;
  note: string;
  items: string[];
  confidence: number;
  source: "gemini_vision" | "demo_ocr";
}

export function scanReceipt(
  imageBase64: string,
  mimeType: string,
  filename?: string,
): Promise<ReceiptScanResponse> {
  return apiPost<ReceiptScanResponse>("/api/receipt/scan", {
    image_base64: imageBase64,
    mime_type: mimeType,
    filename: filename ?? null,
  });
}
