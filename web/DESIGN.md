---
version: 1
name: Alune design system
description: Mobile-first design language for Alune, a Vietnamese AI finance and payment assistant for students inside a demo e-wallet. Calm jade brand on quiet neutral surfaces, rounded cards, tabular money figures, and a strict three-level severity system so that red is rare and always means "stop". Every number the assistant shows can be tapped to see its proof.

colors:
  # brand: the single identity and primary-action colour
  brand: "#0b6e5f"
  on-brand: "#ffffff"
  brand-strong: "#064e44"
  brand-pale: "#e3f4ef"
  # surfaces and text
  canvas: "#ffffff"
  canvas-soft: "#f4f6f5"
  line: "#e2e6e4"
  ink: "#111816"
  body: "#3d4744"
  mute: "#66706d"
  # severity (notifications, alerts, confirm cards): text on its own background
  info: "#1d4ed8"
  info-bg: "#eaf1fe"
  warning: "#92400e"
  warning-bg: "#fff6e0"
  warning-line: "#f5c451"
  danger: "#b42318"
  danger-bg: "#fdecea"
  on-danger: "#ffffff"
  positive: "#166534"
  positive-bg: "#e8f6ec"
  # dark mode
  dark-canvas: "#0f1513"
  dark-surface: "#1a2220"
  dark-line: "#2a3431"
  dark-ink: "#e8eeec"
  dark-mute: "#a3aeab"
  dark-brand: "#5fd3bd"
  dark-on-brand: "#0f1513"

typography:
  fontFamily: Be Vietnam Pro, system-ui, sans-serif   # full Vietnamese diacritics
  money-xl:   { fontSize: 32px, fontWeight: 700, lineHeight: 40px, fontVariant: tabular-nums }
  title-lg:   { fontSize: 24px, fontWeight: 700, lineHeight: 32px }
  title-md:   { fontSize: 20px, fontWeight: 600, lineHeight: 28px }
  body-md:    { fontSize: 16px, fontWeight: 400, lineHeight: 24px }
  body-strong:{ fontSize: 16px, fontWeight: 600, lineHeight: 24px }
  body-sm:    { fontSize: 14px, fontWeight: 400, lineHeight: 20px }
  caption:    { fontSize: 12px, fontWeight: 500, lineHeight: 16px }
  money-row:  { fontSize: 16px, fontWeight: 600, lineHeight: 24px, fontVariant: tabular-nums }

rounded: { sm: 8px, md: 12px, lg: 16px, xl: 24px, pill: 9999px }
spacing: { xs: 4px, sm: 8px, md: 12px, lg: 16px, xl: 24px, 2xl: 32px }
shadow:
  card: "0 1px 2px rgba(17,24,22,.06)"
  sheet: "0 -8px 24px rgba(17,24,22,.12)"
---

# Alune DESIGN.md

> Read by AI coding agents and by people before building any screen in `web/`. Tokens above are wired into `app/globals.css` (Tailwind v4 `@theme`), so use classes such as `bg-brand`, `text-mute`, `bg-danger-bg`, `rounded-xl`; never hard-code a hex value in a component.
> Format inspired by the DESIGN.md convention (awesome-design-md, MIT). The colours, components and rules are Alune's own.

## 1. Overview

Alune is a wallet companion that **dares to say "yes", "not yet" or "don't", and always proves why**. The interface has to feel calm and trustworthy at the moment a student is about to spend or about to be scammed.

- **One brand colour.** Jade `brand` marks the primary action and the brand. There is no second accent.
- **Quiet surfaces.** White cards on `canvas-soft`; elevation comes from surface contrast, not heavy shadows.
- **Numbers are the hero.** Money uses tabular figures, so columns of amounts line up, and every number in an answer can be tapped (evidence chip).
- **Red is rare.** Three severity levels; `danger` appears only when Alune blocks something. If red were everywhere, users would learn to ignore it.
- **Never pretend to be MoMo.** It is "ví demo của Alune" (Alune's demo wallet): no MoMo logo, no MoMo pink (#a50064 family), and a visible "Mô phỏng" (Simulation) badge.

## 2. Colours

| Token | Use | Never |
|---|---|---|
| `brand` / `on-brand` | Primary button, active tab, FAB, links | Success state (use `positive`), backgrounds of large areas |
| `brand-pale` / `brand-strong` | Evidence chips, selected option, tier T1/T2 badge | Body text on white |
| `canvas`, `canvas-soft`, `line` | Cards, page background, dividers | |
| `ink`, `body`, `mute` | Titles, text, captions and timestamps | `mute` for anything the user must read to decide |
| `info` + `info-bg` | Neutral information, tips | |
| `warning` + `warning-bg` + `warning-line` | Level C confirmation, over affordability threshold, scam `medium` | Decorative highlights |
| `danger` + `danger-bg` / `on-danger` | Level D block, scam `high`, irreversible delete | Any other purpose |
| `positive` + `positive-bg` | Money in (+), goal reached, approve | Primary buttons |

Money direction: income `+1.200.000đ` in `positive`, spending `−350.000đ` in `ink` (not red: spending is normal, not an error).

All text/background pairs above meet WCAG AA (contrast ≥ 4.5:1; checked 28/11). Never convey meaning by colour alone: always add an icon and a word ("Nguy hiểm" / Danger, "Cần xác nhận" / Confirmation required).

## 3. Typography

- One family: **Be Vietnam Pro** (already loaded in `app/layout.tsx` with the `vietnamese` subset).
- Weights 400 / 600 / 700 only. No light weights: thin Vietnamese diacritics become hard to read.
- Money always with `tabular-nums` (`money-xl`, `money-row`).
- Minimum size 14 px for anything the user must read to decide; 12 px `caption` only for timestamps and labels.

## 4. Layout

- **Mobile first**, designed at 390 px. App column max width 430 px, side padding `lg` 16 px.
- **Desktop (≥ 1024 px): two columns.** Left: the app column (phone width). Right: the "Cách Alune hoạt động" (How Alune works) panel showing, for the current answer, the agents that ran, the tools called, the evidence and the verifier result (from `ChatResponse.meta` and `evidence`). Judges review on laptops, so this panel shows them what happens behind each answer.
- Spacing scale 4/8/12/16/24/32. Card padding `lg`; gap between cards `md`.
- Touch targets ≥ 44 × 44 px. Bottom tab bar + floating AI button (FAB) bottom right, above the tab bar.

## 5. Shapes and elevation

- Cards `rounded-lg` 16 px, buttons `rounded-md` 12 px, chips and badges `rounded-pill`, bottom sheets `rounded-xl` 24 px on the top corners only.
- Shadows: `card` only on cards on `canvas-soft`; `sheet` for bottom sheets. No other shadows.

## 6. Components

### 6.1 Base
| Component | Spec |
|---|---|
| `Button` primary | `bg-brand text-on-brand`, height 48 px, `rounded-md`, `body-strong`. One primary button per screen. |
| `Button` secondary | `bg-canvas-soft text-ink`, same size |
| `Button` danger | `bg-danger text-on-danger`; only inside a Level D card or for delete |
| `Card` | `bg-canvas rounded-lg p-4 shadow-card` |
| `Badge` | pill, `caption`, padded 4/8 |
| `MockBadge` | "Mô phỏng" pill in `info-bg`/`info`, always in the app header |
| `TierBadge` | T0 `canvas-soft`/`body`, T1 `brand-pale`/`brand-strong`, T2 `brand`/`on-brand` |

### 6.2 Wallet
| Component | Spec |
|---|---|
| `BalanceCard` | Label "Số dư" (Balance) in `mute`, amount in `money-xl`, tier badge, one primary action "Chuyển tiền" (Transfer) |
| `TxRow` | Icon of category, counterparty in `body-strong`, date in `caption` `mute`, amount right-aligned `money-row`. Tap opens the transaction; rows cited as evidence show a small 📎 |
| `PiggyCard` | Goal name, progress bar in `brand`, "đã có X / mục tiêu Y" ("saved X / target Y") |

### 6.3 Chat (the core)
| Component | Spec |
|---|---|
| `ChatBubble` user | right, `bg-brand text-on-brand`, `rounded-lg` |
| `AnswerBlock` assistant | left, `bg-canvas`, text `body-md`; each `answer_block` is its own paragraph followed by its evidence chips |
| `EvidenceChip` | pill `bg-brand-pale text-brand-strong`, "📎 6/6 tháng có thu nhập" ("6/6 months with income", `label_vi`). Tap opens `EvidenceDrawer` |
| `EvidenceDrawer` | Bottom sheet: what the number is, how it was computed, the list of source transactions (`TxRow`) |
| `RecommendationCard` | Title = the decision in one line ("Trả góp 3 kỳ" / "3-month installments", "Chưa nên mua lúc này" / "Better not buy right now"), 2–3 key numbers, one primary button |
| `PlanCompare` | Options side by side (pay now / save first / installments), monthly amount and % of the lowest monthly income; options over the threshold are shown, greyed, with the reason |
| `CreditReadinessCard` | Tier, top 3 positive and top 3 negative factors as rows with direction icons ▲▼ (not colour alone) |
| `WhatIfCard` | Steps as a checklist: action, amount per week, number of weeks, resulting tier |
| `ThinkingRow` | While waiting: "Đang kiểm tra lịch sử giao dịch…" ("Checking transaction history…"), "Đang tính phương án…" ("Calculating options…") from the agents being run. Never a spinner alone for more than 2 s |
| `FallbackNote` | If `meta.fallback`, a `caption` "Trả lời nhanh từ dữ liệu, không qua AI" ("Quick answer from data, without AI") — honest, not an error |
| `QuickReplies` | Persona's `suggested_questions` as chips under the input |

### 6.4 Actions with money: confirmation by level
The assistant never acts on its own. Each `pending_action` has a level (decided by code, decisions_2811.md 2.2):

| Level | Component | Content |
|---|---|---|
| A. Automatic | `Toast` with **Hoàn tác** (Undo) (10 s) | "Đã bỏ 50.000đ vào heo Laptop. Hoàn tác" ("Added 50,000đ to the Laptop piggy bank. Undo") |
| B. 1-tap | `ConfirmCard` | Amount (`money-xl`), recipient, fee, term; buttons "Xác nhận" (Confirm, primary) and "Huỷ" (Cancel) |
| C. Enhanced | `ConfirmCard` warning | `warning-bg` + `warning-line` border, ⚠️ "Cần xác nhận"; the reasons; a required question "Bạn chuyển khoản này để làm gì?" ("What is this transfer for?"); the confirm button enables after a 10 s countdown shown on the button |
| D. Block | `ScamAlert` | `danger-bg`, ⛔ "Nguy hiểm — Alune đã chặn" ("Danger — Alune blocked this"); warning signs quoted from the message; the safe options (block, report, call a relative or the bank hotline). **No button to continue** |

Levels B and C end with `PinPad`: the session's 6-digit demo PIN (set on first use, entered twice), checked by the server, 5 wrong tries lock confirmation for 5 minutes. It always says it is a demo PIN, never a bank PIN.

### 6.5 Notifications: always 4 parts
1. **What happened** — one sentence, decision first.
2. **Why** — 1–3 signs or numbers, with evidence chips.
3. **What to do** — exactly one primary button.
4. **Way out** — the safe alternative, or Undo.

Three levels: info (`info`), warning (`warning`), danger (`danger`, Level D only). Alerts use `role="alert"` / `aria-live="assertive"`; normal updates `aria-live="polite"`.

## 7. Content and tone (Vietnamese)

- Address the user as "bạn", the assistant says "mình". Friendly, short, no slang in the assistant's own text.
- **Decision first, then why.** "Chưa nên trả góp lúc này. 2/6 tháng gần đây bạn chi nhiều hơn thu." ("Better not use installments right now. In 2 of the last 6 months, you spent more than you earned.")
- **Describe behaviour with numbers, never judge the person.** ✅ "Mua sắm bốc đồng chiếm 38% chi tiêu." ("Impulse shopping accounts for 38% of spending.") ❌ "Bạn tiêu hoang quá." ("You spend too recklessly.")
- Money: `1.800.000đ` in cards and tables; `1,8 triệu` ("1.8 million") allowed in sentences. Dates `dd/mm/yyyy`; relative ("hôm qua" / "yesterday") only within 7 days.
- Avoid jargon or explain it once: "PD" never appears; say "khả năng trả đúng hạn" ("likelihood of paying on time").
- Always say it is a simulation where a decision could be mistaken for a real loan: "Kết quả mô phỏng, không phải khoản vay thật." ("Simulated result, not a real loan.")

## 8. Motion and accessibility

- Transitions 150–200 ms ease-out; bottom sheets slide up. Respect `prefers-reduced-motion` (no slide, no countdown animation, the countdown text still shows).
- Focus ring 2 px `brand` with 2 px offset on every interactive element.
- Every icon-only button has an `aria-label` in Vietnamese.
- Dark mode via the `dark-*` tokens; check contrast again if a new pair is added.

## 9. Do and don't

**Do**
- One primary action per screen, in `brand`.
- Show the proof: every number in an answer has an evidence chip.
- Show the agents' progress while waiting (`ThinkingRow`).
- Give a way out next to every "no": a cheaper path, a saving plan, a safe contact.

**Don't**
- Don't use `danger` red for anything but a block or a delete.
- Don't hide a refusal in small grey text; "not yet" is a full answer with its own card.
- Don't put a "continue anyway" button on a Level D scam block.
- Don't use MoMo's logo, name as the app's own, or its pink.
- Don't hard-code colours or sizes; use the tokens.
