"use client";

interface HighlightedScamTextProps {
  text: string;
  quotes: string[];
  className?: string;
}

interface Span {
  start: number;
  end: number;
}

/**
 * Tô đậm trực tiếp các đoạn `signal.quote` nguyên văn ngay trong tin nhắn gốc
 * để người dùng thấy rõ chính xác cụm từ nào có dấu hiệu lừa đảo.
 */
export function HighlightedScamText({
  text,
  quotes,
  className = "",
}: HighlightedScamTextProps) {
  const cleanQuotes = quotes
    .map((q) => q.trim())
    .filter((q) => q.length >= 2)
    .sort((a, b) => b.length - a.length);

  if (!text || cleanQuotes.length === 0) {
    return <p className={className}>{text}</p>;
  }

  const lower = text.toLowerCase();
  const rawSpans: Span[] = [];

  for (const quote of cleanQuotes) {
    const needle = quote.toLowerCase();
    let idx = lower.indexOf(needle);
    while (idx !== -1) {
      rawSpans.push({ start: idx, end: idx + quote.length });
      idx = lower.indexOf(needle, idx + needle.length);
    }
  }

  if (rawSpans.length === 0) {
    return <p className={className}>{text}</p>;
  }

  // Sắp xếp theo vị trí bắt đầu, ưu tiên đoạn dài hơn nếu trùng đầu, rồi loại chồng lấn
  rawSpans.sort((a, b) => a.start - b.start || b.end - a.end);
  const merged: Span[] = [];
  for (const span of rawSpans) {
    const prev = merged[merged.length - 1];
    if (!prev || span.start >= prev.end) {
      merged.push(span);
    }
  }

  const parts: { text: string; hit: boolean }[] = [];
  let cursor = 0;
  for (const span of merged) {
    if (span.start > cursor) {
      parts.push({ text: text.slice(cursor, span.start), hit: false });
    }
    parts.push({ text: text.slice(span.start, span.end), hit: true });
    cursor = span.end;
  }
  if (cursor < text.length) {
    parts.push({ text: text.slice(cursor), hit: false });
  }

  return (
    <p className={`whitespace-pre-wrap break-words leading-relaxed ${className}`}>
      {parts.map((part, i) =>
        part.hit ? (
          <mark
            key={i}
            className="rounded-md bg-danger/12 px-1 py-0.5 font-semibold text-danger underline decoration-danger/45 underline-offset-2"
          >
            {part.text}
          </mark>
        ) : (
          <span key={i}>{part.text}</span>
        ),
      )}
    </p>
  );
}
