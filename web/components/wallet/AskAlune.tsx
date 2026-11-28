import Link from "next/link";

export function AskAlune({ name, questions }: { name: string; questions: string[] }) {
  if (questions.length === 0) return null;

  return (
    <section aria-labelledby="ask-alune" className="rounded-[20px] bg-blush-50 p-5">
      <h2
        id="ask-alune"
        className="font-display text-[22px] leading-tight tracking-tight text-ink"
      >
        Hỏi Alune
      </h2>
      <p className="mt-1 text-[13px] text-muted">Câu hỏi gợi ý cho {name}</p>

      <ul className="mt-4 flex flex-col gap-2">
        {questions.map((question) => (
          <li key={question}>
            <Link
              href="/chat"
              className="block rounded-[14px] border border-hairline bg-canvas px-4 py-3 text-[15px] leading-snug text-ink active:bg-blush-100"
            >
              {question}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}