import { currentLanguage, t } from "./i18n";
import { errorText } from "./serverText";
import type { components } from "./types.gen";

// Types from types.gen.ts (auto-generated from backend OpenAPI: `npm run gen:types`).
export type HealthResponse = components["schemas"]["HealthResponse"];

// Backend URL, set at build time (web/.env.example). Empty string = same origin as web: reverse
// proxy (Caddy, docker-compose.prod.yml) forwards /api/* to the backend.
const ENV_API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

function isLocalHost(host: string): boolean {
  return host === "localhost" || host === "127.0.0.1";
}

export function getApiUrl(): string {
  if (!ENV_API_URL) return "";
  // Testing on a phone over LAN: web is opened via the dev machine's IP, so rewrite localhost backend to that IP
  if (typeof window !== "undefined" && !isLocalHost(window.location.hostname)) {
    try {
      const parsed = new URL(ENV_API_URL);
      if (isLocalHost(parsed.hostname)) {
        parsed.hostname = window.location.hostname;
        return parsed.toString().replace(/\/$/, "");
      }
    } catch {
      // Misconfigured URL: keep original value so the error is visible in the Network tab
    }
  }
  return ENV_API_URL;
}

/** For display (HealthBadge): empty string means same origin as web. */
export const API_URL = ENV_API_URL || "/api (cùng domain)";

let demoTodayChecked = false;

/** Once per app load: web demo date must match backend's, otherwise "this month",
 * "today", and due bills will differ across screens. */
export function checkDemoToday(simToday: string): void {
  if (demoTodayChecked || typeof window === "undefined") return;
  demoTodayChecked = true;
  getHealth()
    .then((health) => {
      if (health.demo_today !== simToday) {
        console.warn(
          `Ngày demo lệch: web NEXT_PUBLIC_DEMO_TODAY=${simToday}, backend DEMO_TODAY=${health.demo_today}`,
        );
      }
    })
    .catch(() => {
      // Backend not running yet: screens report connection errors themselves
    });
}

/** API error carrying a backend error code (errors.py), e.g. "wrong_pin", so the UI can handle it by code. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function errorFrom(res: Response, fallback: string): Promise<ApiError> {
  const headerReqId = res.headers.get("X-Request-ID");
  try {
    const data = (await res.json()) as {
      detail?: string;
      message?: string;
      error?: { code?: string; message_vi?: string; request_id?: string };
    };
    const code = data.error?.code;
    const msg = errorText(code, data.error?.message_vi ?? data.message ?? data.detail ?? fallback);
    const reqId = data.error?.request_id ?? headerReqId;
    const ref = t("mã", "ref");
    return new ApiError(reqId ? `${msg} (${ref} #${reqId})` : msg, res.status, code);
  } catch {
    return new ApiError(
      headerReqId ? `${fallback} (${t("mã", "ref")} #${headerReqId})` : fallback,
      res.status,
    );
  }
}

async function extractErrorMessage(res: Response, fallback: string): Promise<string> {
  return (await errorFrom(res, fallback)).message;
}

// ── Backend sessions (flows.md section 11) ───────────────────────────────────
// Backend resolves the user from the session Bearer token, never trusting client-sent headers.
// Each demo persona gets 1 session, requested automatically on first call and stored in sessionStorage
// (one session per tab so 2 judges don't see each other's actions). Re-requested when expired.
const SESSION_STORAGE_PREFIX = "alune.session.";
const DEFAULT_USER_ID = "u_an";
const pendingSessions = new Map<string, Promise<string>>();
let personaIdsPromise: Promise<Map<string, string>> | null = null;
let lastUserId: string | undefined;

function readStoredToken(userId: string): string | null {
  try {
    const raw = window.sessionStorage.getItem(SESSION_STORAGE_PREFIX + userId);
    if (!raw) return null;
    const { token, expiresAt } = JSON.parse(raw) as { token: string; expiresAt: string };
    return Date.parse(expiresAt) - Date.now() > 60_000 ? token : null;
  } catch {
    return null;
  }
}

function storeToken(userId: string, token: string, expiresAt: string): void {
  try {
    window.sessionStorage.setItem(
      SESSION_STORAGE_PREFIX + userId,
      JSON.stringify({ token, expiresAt }),
    );
  } catch {
    // Browser blocked sessionStorage: token can still be used in tab memory.
  }
}

function forgetToken(userId: string): void {
  pendingSessions.delete(userId);
  try {
    window.sessionStorage.removeItem(SESSION_STORAGE_PREFIX + userId);
  } catch {
    // ignore
  }
}

/** persona_id for a demo user_id (u_an → p_an), fetched from /api/personas. */
async function personaIdFor(userId: string): Promise<string> {
  personaIdsPromise ??= fetch(`${getApiUrl()}/api/personas`, {
    headers: { Accept: "application/json" },
  })
    .then((res) => (res.ok ? res.json() : []))
    .then(
      (list: { persona_id: string; user_id: string }[]) =>
        new Map(list.map((p) => [p.user_id, p.persona_id])),
    )
    .catch(() => {
      personaIdsPromise = null;
      return new Map<string, string>();
    });
  return (await personaIdsPromise).get(userId) ?? `p_${userId.replace(/^u_/, "")}`;
}

async function sessionToken(userId: string): Promise<string> {
  const stored = readStoredToken(userId);
  if (stored) return stored;
  let pending = pendingSessions.get(userId);
  if (!pending) {
    pending = (async () => {
      const res = await fetch(`${getApiUrl()}/api/session`, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ persona_id: await personaIdFor(userId) }),
      });
      if (!res.ok) {
        throw new Error(await extractErrorMessage(res, t(`Không mở được phiên (${res.status})`, `Could not start a session (${res.status})`)));
      }
      const data = (await res.json()) as { token: string; expires_at: string };
      storeToken(userId, data.token, data.expires_at);
      return data.token;
    })();
    pendingSessions.set(userId, pending);
    pending.catch(() => pendingSessions.delete(userId));
  }
  return pending;
}

/** Call API with the persona's Bearer token; if expired (401), request a new session once. */
async function authorizedFetch(path: string, init: RequestInit, userId?: string): Promise<Response> {
  const who = userId ?? lastUserId ?? DEFAULT_USER_ID;
  if (userId) lastUserId = userId;
  const send = async () =>
    fetch(`${getApiUrl()}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...init.headers,
        Authorization: `Bearer ${await sessionToken(who)}`,
      },
    });
  let res = await send();
  if (res.status === 401) {
    forgetToken(who);
    res = await send();
  }
  return res;
}

export async function apiGet<T>(path: string, init?: RequestInit, userId?: string): Promise<T> {
  const res = await authorizedFetch(path, init ?? {}, userId);
  if (!res.ok) {
    throw await errorFrom(res, t(`GET ${path} thất bại (${res.status})`, `GET ${path} failed (${res.status})`));
  }
  return (await res.json()) as T;
}

export async function apiPost<T>(
  path: string,
  body: unknown,
  userId?: string,
  signal?: AbortSignal,
): Promise<T> {
  const res = await authorizedFetch(
    path,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    },
    userId,
  );
  if (!res.ok) {
    throw await errorFrom(res, t(`POST ${path} thất bại (${res.status})`, `POST ${path} failed (${res.status})`));
  }
  return (await res.json()) as T;
}

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  // Public: no session required
  const res = await fetch(`${getApiUrl()}/api/health`, {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) {
    throw new Error(await extractErrorMessage(res, t(`GET /api/health thất bại (${res.status})`, `GET /api/health failed (${res.status})`)));
  }
  return (await res.json()) as HealthResponse;
}

// ---------- Backend contract types (alune/schemas.py) ----------
// Generated from OpenAPI (`npm run gen:types`): if backend schema changes, TypeScript flags it here.
// Legacy web names are kept as aliases so screens don't need to update imports.
type Schemas = components["schemas"];

export type EvidenceItem = Schemas["Evidence"];
export type AnswerBlock = Schemas["AnswerBlock"];
export type Recommendation = Schemas["Recommendation"];
export type ChatCard = Schemas["Card"];
export type CashflowMonth = Schemas["CashflowMonth"];
export type PlanOption = Schemas["PlanOption"];
export type PurchasePlan = Schemas["PurchasePlan"];
export type PurchasePlanStep = Schemas["PurchasePlanStep"];
export type PurchaseAlternative = Schemas["PurchaseAlternative"];
export type ChatStep = Schemas["ChatStep"];
export type ChatMeta = Schemas["ChatMeta"];
export type ChatResponse = Schemas["ChatResponse"];
export type ScamSignal = Schemas["ScamSignal"];
export type SafeAlternative = Schemas["SafeAlternative"];
export type ScamResult = Schemas["ScamResult"];
export type DecisionReason = Schemas["Reason"];
export type Decision = Schemas["Decision"];
export type PlanResponse = Schemas["PlanResponse"];
export type CreditFactor = Schemas["Factor"];
export type CreditResult = Schemas["CreditResult"];
export type WhatIfChange = Schemas["WhatIfChange"];
export type WhatIfPath = Schemas["WhatIfPath"];
export type CreditReadinessResponse = Schemas["CreditReadinessResponse"];

// ---------- Endpoint helpers ----------

export function sendChat(
  userId: string,
  message: string,
  conversationId?: string,
): Promise<ChatResponse> {
  return apiPost<ChatResponse>(
    "/api/chat",
    {
      message,
      conversation_id: conversationId ?? null,
      language: currentLanguage(),
    },
    userId,
  );
}

export function checkScam(
  text: string,
  extra?: { recipientName?: string; recipientAccount?: string; amount?: number },
  userId?: string,
): Promise<ScamResult> {
  return apiPost<ScamResult>(
    "/api/scam/check",
    {
      text,
      recipient_name: extra?.recipientName ?? null,
      recipient_account: extra?.recipientAccount ?? null,
      amount: extra?.amount ?? null,
    },
    userId,
  );
}

export function createPurchasePlan(
  userId: string,
  amount: number,
  item: string,
): Promise<PlanResponse> {
  return apiPost<PlanResponse>("/api/plan", { amount, item }, userId);
}

export function getCreditReadiness(userId: string): Promise<CreditReadinessResponse> {
  return apiGet<CreditReadinessResponse>("/api/credit/readiness", undefined, userId);
}

// ---------- Money actions and demo PIN (alune/actions.py, alune/pin.py) ----------
// Server classifies levels A–D and verifies PIN; UI only displays. Money is simulated.

export type PendingAction = components["schemas"]["PendingAction"];
export type ActionResult = components["schemas"]["ActionResult"];
export type PinStatus = components["schemas"]["PinStatus"];

/** Subset of ActionRequest sent by the transfer screen (type is always "transfer"). */
export type TransferRequest = Pick<
  Schemas["ActionRequest"],
  "amount" | "recipient_name" | "recipient_account" | "note"
>;

export function createTransfer(userId: string, body: TransferRequest): Promise<PendingAction> {
  return apiPost<PendingAction>("/api/actions", { type: "transfer", ...body }, userId);
}

/** 2–5 transfers from a single utterance: all or nothing (PR #22). */
export function createTransferBatch(
  userId: string,
  transfers: TransferRequest[],
): Promise<PendingAction[]> {
  return apiPost<PendingAction[]>(
    "/api/actions/batch",
    { transfers: transfers.map((item) => ({ type: "transfer", ...item })) },
    userId,
  );
}

export function createPiggyDeposit(
  userId: string,
  body: { amount: number; piggy_id?: string | null },
): Promise<PendingAction> {
  return apiPost<PendingAction>(
    "/api/actions",
    { type: "piggy_deposit", amount: body.amount, piggy_id: body.piggy_id ?? null },
    userId,
  );
}

/** Withdraw from piggy bank to wallet: level B, requires PIN. Server logs "Rút heo đất", not counted as income. */
export function createPiggyWithdraw(userId: string, amount: number): Promise<PendingAction> {
  return apiPost<PendingAction>("/api/actions", { type: "piggy_withdraw", amount }, userId);
}

export function createInstallmentAction(
  userId: string,
  body: { amount: number; option_id: string; item?: string | null },
): Promise<PendingAction> {
  return apiPost<PendingAction>(
    "/api/actions",
    {
      type: "installment",
      amount: body.amount,
      option_id: body.option_id,
      item: body.item ?? null,
    },
    userId,
  );
}

export function confirmAction(
  userId: string,
  actionId: string,
  body: { pin: string; reason_vi?: string; confirm_code?: string | null },
): Promise<ActionResult> {
  return apiPost<ActionResult>(`/api/actions/${encodeURIComponent(actionId)}/confirm`, body, userId);
}

export function cancelAction(userId: string, actionId: string): Promise<PendingAction> {
  return apiPost<PendingAction>(`/api/actions/${encodeURIComponent(actionId)}/cancel`, {}, userId);
}

export function undoAction(userId: string, actionId: string): Promise<PendingAction> {
  return apiPost<PendingAction>(`/api/actions/${encodeURIComponent(actionId)}/undo`, {}, userId);
}

export function resetSession(userId: string): Promise<{ ok: boolean }> {
  return apiPost<{ ok: boolean }>("/api/session/reset", {}, userId);
}

export function getPinStatus(userId: string): Promise<PinStatus> {
  return apiGet<PinStatus>("/api/session/pin", undefined, userId);
}

export function setPin(userId: string, pin: string, currentPin?: string): Promise<PinStatus> {
  return apiPost<PinStatus>("/api/session/pin", { pin, current_pin: currentPin ?? null }, userId);
}

export type ReceiptScanResponse = Schemas["ReceiptScanResponse"];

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

// ---------- Transfer from image or message (K2, backend alune/transfer_scan.py) ----------
export type TransferScanResponse = Schemas["TransferScanResponse"];

/**
 * AI extracts bank, account number, name, amount, and note (with per-field confidence) and creates
 * a PENDING transfer awaiting confirmation (level B/C) or blocked (D). Never auto-transfers.
 * If the user edits a field: cancel `action` then call POST /api/actions with the edited fields.
 */
export function scanTransfer(
  input: { text: string } | { qrText: string } | { imageBase64: string; mimeType: string },
  userId?: string,
): Promise<TransferScanResponse> {
  const body =
    "text" in input
      ? { text: input.text }
      : "qrText" in input
        ? { qr_text: input.qrText }
        : { image_base64: input.imageBase64, mime_type: input.mimeType };
  // Image inference can be slow, but don't leave the user waiting forever if network or server hangs
  return apiPost<TransferScanResponse>(
    "/api/transfer/scan",
    body,
    userId,
    AbortSignal.timeout(45_000),
  ).catch((err: unknown) => {
    if (err instanceof DOMException && err.name === "TimeoutError") {
      throw new Error(
        t(
          "Đọc quá lâu, bạn thử lại hoặc nhập tay nhé.",
          "That took too long. Try again or enter it by hand.",
        ),
      );
    }
    throw err;
  });
}

// ---------- Wallet and income/expense records (stored per session on server) ----------
export type WalletResponse = components["schemas"]["WalletResponse"];
export type TransactionPage = components["schemas"]["TransactionPage"];
export type ServerTransaction = components["schemas"]["Transaction"];
export type RecordCreate = components["schemas"]["TransactionCreate"];
export type RecordUpdate = components["schemas"]["TransactionUpdate"];
export type VoiceRecordDraft = components["schemas"]["VoiceRecordDraft"];
export type EvidenceDetail = components["schemas"]["EvidenceDetail"];

export function getWallet(userId: string): Promise<WalletResponse> {
  return apiGet<WalletResponse>("/api/wallet", undefined, userId);
}

export function getEvidenceDetail(
  userId: string,
  evidenceId: string,
): Promise<EvidenceDetail> {
  return apiGet<EvidenceDetail>(
    `/api/evidence/${encodeURIComponent(evidenceId)}`,
    undefined,
    userId,
  );
}

export function getTransactionPage(userId: string, cursor?: string): Promise<TransactionPage> {
  const query = cursor ? `&cursor=${encodeURIComponent(cursor)}` : "";
  return apiGet<TransactionPage>(`/api/transactions?limit=1000${query}`, undefined, userId);
}

export function createRecord(userId: string, body: RecordCreate): Promise<ServerTransaction> {
  return apiPost<ServerTransaction>("/api/transactions", body, userId);
}

export async function updateRecord(userId: string, txId: string, body: RecordUpdate): Promise<void> {
  await apiSend("PUT", `/api/transactions/${encodeURIComponent(txId)}`, userId, body);
}

export async function deleteRecord(userId: string, txId: string): Promise<void> {
  await apiSend("DELETE", `/api/transactions/${encodeURIComponent(txId)}`, userId);
}

async function apiSend(method: "PUT" | "DELETE", path: string, userId: string, body?: unknown) {
  const res = await authorizedFetch(
    path,
    {
      method,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    },
    userId,
  );
  if (!res.ok) {
    throw await errorFrom(res, t(`${method} ${path} thất bại (${res.status})`, `${method} ${path} failed (${res.status})`));
  }
}

export function parseVoiceRecord(userId: string, text: string): Promise<VoiceRecordDraft> {
  return apiPost<VoiceRecordDraft>("/api/voice/record", { text }, userId);
}

// ---------- Voice transfers ----------
// Browser listens and transcribes to text; server only parses that sentence into a form draft.
// Drafts never auto-transfer: they still go through Scam Guard, levels A–D, and PIN just like typing.
export type VoiceDraft = components["schemas"]["VoiceDraft"];
export type VoiceBatchDraft = components["schemas"]["VoiceBatchDraft"];
export type VoiceContact = components["schemas"]["VoiceContact"];

export function parseVoice(userId: string, text: string): Promise<VoiceDraft> {
  return apiPost<VoiceDraft>("/api/voice/parse", { text }, userId);
}

/** Parse an utterance that may contain 1–5 recipients; always goes through confirmation before sending. */
export function parseVoiceMany(userId: string, text: string): Promise<VoiceBatchDraft> {
  return apiPost<VoiceBatchDraft>("/api/voice/parse-many", { text }, userId);
}

// ---------- Spending analytics & forecast (/api/insights, PR #23) ----------
export type InsightsResponse = components["schemas"]["InsightsResponse"];
export type InsightsForecast = components["schemas"]["MonthForecast"];
export type InsightsCategorySpend = components["schemas"]["CategorySpend"];
export type InsightsDailyPoint = components["schemas"]["DailyPoint"];
export type InsightsAnomaly = components["schemas"]["Anomaly"];
export type InsightsBand = components["schemas"]["Band"];

export function getInsights(userId: string, asOf?: string): Promise<InsightsResponse> {
  const query = asOf ? `?as_of=${encodeURIComponent(asOf)}` : "";
  return apiGet<InsightsResponse>(`/api/insights${query}`, undefined, userId);
}

export function getVoiceContacts(userId: string): Promise<VoiceContact[]> {
  return apiGet<VoiceContact[]>("/api/voice/contacts", undefined, userId);
}

// Who reads back the confirmation prompt: server (VieNeu-TTS, only enabled locally) or browser.
export type VoiceEngine = components["schemas"]["VoiceEngine"];

export function getVoiceEngine(userId: string): Promise<VoiceEngine> {
  return apiGet<VoiceEngine>("/api/voice/speech", undefined, userId);
}

/** WAV file for the read-back prompt; on error (503 when VieNeu is off on server), browser speaks it. */
export async function fetchSpeech(userId: string, text: string, signal?: AbortSignal): Promise<Blob> {
  const res = await authorizedFetch(
    "/api/voice/speech",
    {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "audio/wav" },
      body: JSON.stringify({ text }),
      signal,
    },
    userId,
  );
  if (!res.ok) {
    throw await errorFrom(res, t(`POST /api/voice/speech thất bại (${res.status})`, `POST /api/voice/speech failed (${res.status})`));
  }
  return res.blob();
}
