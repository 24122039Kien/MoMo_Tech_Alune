import { currentLanguage, t } from "./i18n";
import { errorText } from "./serverText";
import type { components } from "./types.gen";

// Type lấy từ types.gen.ts (sinh tự động từ OpenAPI của backend: `npm run gen:types`).
export type HealthResponse = components["schemas"]["HealthResponse"];

// Địa chỉ backend, đặt lúc build (web/.env.example). Chuỗi rỗng = cùng domain với web: reverse
// proxy (Caddy, docker-compose.prod.yml) chuyển /api/* sang backend.
const ENV_API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

function isLocalHost(host: string): boolean {
  return host === "localhost" || host === "127.0.0.1";
}

export function getApiUrl(): string {
  if (!ENV_API_URL) return "";
  // Thử trên điện thoại cùng mạng LAN: web mở bằng IP máy dev, backend localhost đổi sang IP đó
  if (typeof window !== "undefined" && !isLocalHost(window.location.hostname)) {
    try {
      const parsed = new URL(ENV_API_URL);
      if (isLocalHost(parsed.hostname)) {
        parsed.hostname = window.location.hostname;
        return parsed.toString().replace(/\/$/, "");
      }
    } catch {
      // URL sai cấu hình: dùng nguyên giá trị để lỗi hiện rõ trong tab Network
    }
  }
  return ENV_API_URL;
}

/** Để hiển thị (HealthBadge): chuỗi rỗng nghĩa là cùng domain với web. */
export const API_URL = ENV_API_URL || "/api (cùng domain)";

let demoTodayChecked = false;

/** Một lần mỗi lần mở app: ngày demo của web phải trùng của backend, nếu không "tháng này",
 * "hôm nay" và hóa đơn đến hạn hiện khác nhau giữa các màn hình. */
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
      // Backend chưa chạy: các màn hình tự báo lỗi kết nối
    });
}

/** Lỗi API có mã của backend (errors.py), ví dụ "wrong_pin", để giao diện xử lý theo mã. */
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

// ── Phiên backend (flows.md mục 11) ──────────────────────────────────────────
// Backend lấy người dùng từ Bearer token của phiên, không tin header do client gửi.
// Mỗi nhân vật demo có 1 phiên, xin tự động ở lần gọi đầu và lưu trong sessionStorage
// (mỗi tab một phiên, nên 2 giám khảo không thấy hành động của nhau). Hết hạn thì xin lại.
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
    // Trình duyệt chặn sessionStorage: vẫn dùng được token trong bộ nhớ của tab.
  }
}

function forgetToken(userId: string): void {
  pendingSessions.delete(userId);
  try {
    window.sessionStorage.removeItem(SESSION_STORAGE_PREFIX + userId);
  } catch {
    // bỏ qua
  }
}

/** persona_id của một user_id demo (u_an → p_an), lấy từ /api/personas. */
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

/** Gọi API kèm Bearer token của nhân vật; token hết hạn (401) thì xin phiên mới 1 lần. */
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
  // Công khai: không cần phiên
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
// Sinh từ OpenAPI (`npm run gen:types`): backend đổi schema thì TypeScript báo lỗi ở đây.
// Tên cũ của web được giữ làm alias để các màn hình không phải đổi import.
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

// ---------- Hành động có tiền và PIN demo (alune/actions.py, alune/pin.py) ----------
// Server xếp mức A–D và kiểm PIN; giao diện chỉ hiển thị. Tiền là tiền mô phỏng.

export type PendingAction = components["schemas"]["PendingAction"];
export type ActionResult = components["schemas"]["ActionResult"];
export type PinStatus = components["schemas"]["PinStatus"];

/** Phần của ActionRequest mà màn chuyển tiền gửi (type luôn là "transfer"). */
export type TransferRequest = Pick<
  Schemas["ActionRequest"],
  "amount" | "recipient_name" | "recipient_account" | "note"
>;

export function createTransfer(userId: string, body: TransferRequest): Promise<PendingAction> {
  return apiPost<PendingAction>("/api/actions", { type: "transfer", ...body }, userId);
}

/** 2–5 lệnh chuyển tiền từ một câu nói: tất cả hoặc không gì (PR #22). */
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

/** Rút tiền heo đất về ví: mức B, cần PIN. Server ghi khoản "Rút heo đất", không tính là thu nhập. */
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

// ---------- Chuyển tiền từ ảnh hoặc tin nhắn (K2, backend alune/transfer_scan.py) ----------
export type TransferScanResponse = Schemas["TransferScanResponse"];

/**
 * AI đọc ngân hàng, số tài khoản, tên, số tiền, nội dung (kèm độ tin cậy từng trường) và tạo
 * lệnh chuyển ĐANG CHỜ xác nhận (mức B/C) hoặc bị chặn (D). Không bao giờ tự chuyển.
 * Người dùng sửa một trường: hủy `action` rồi gọi POST /api/actions với các trường đã sửa.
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
  // Ảnh qua model có thể chậm, nhưng không để người dùng chờ mãi khi mạng hoặc server treo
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

// ---------- Ví và ghi chép thu chi (lưu theo phiên ở server) ----------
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

// ---------- Chuyển tiền bằng giọng nói ----------
// Trình duyệt nghe và đổi thành chữ; server chỉ đọc câu đó thành bản nháp cho form.
// Bản nháp không bao giờ tự chuyển: vẫn qua Scam Guard, mức A–D và PIN như gõ tay.
export type VoiceDraft = components["schemas"]["VoiceDraft"];
export type VoiceBatchDraft = components["schemas"]["VoiceBatchDraft"];
export type VoiceContact = components["schemas"]["VoiceContact"];

export function parseVoice(userId: string, text: string): Promise<VoiceDraft> {
  return apiPost<VoiceDraft>("/api/voice/parse", { text }, userId);
}

/** Đọc một câu nói có thể chứa 1–5 người nhận; luôn qua bước xác nhận trước khi gửi. */
export function parseVoiceMany(userId: string, text: string): Promise<VoiceBatchDraft> {
  return apiPost<VoiceBatchDraft>("/api/voice/parse-many", { text }, userId);
}

// ---------- Phân tích & dự báo chi tiêu (/api/insights, PR #23) ----------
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

// Ai đọc lại câu xác nhận: server (VieNeu-TTS, chỉ bật khi chạy local) hay trình duyệt.
export type VoiceEngine = components["schemas"]["VoiceEngine"];

export function getVoiceEngine(userId: string): Promise<VoiceEngine> {
  return apiGet<VoiceEngine>("/api/voice/speech", undefined, userId);
}

/** File WAV của câu đọc lại; lỗi (503 khi server tắt VieNeu) thì trình duyệt tự đọc. */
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
