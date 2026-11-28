"use client";

import { useRouter } from "next/navigation";

import { IconChevronRight } from "@/components/icons";
import { Badge } from "@/components/ui";
import { PERSONAS } from "@/lib/data";
import { setPersonaId, usePersonaId } from "@/lib/session";
import type { Persona } from "@/lib/types";

export function PersonaPicker() {
  const router = useRouter();
  const currentId = usePersonaId();

  function choose(persona: Persona) {
    setPersonaId(persona.persona_id);
    router.push("/wallet");
  }

  return (
    <ul className="flex flex-col gap-3">
      {PERSONAS.map((persona) => (
        <li key={persona.persona_id}>
          <button
            type="button"
            onClick={() => choose(persona)}
            className="flex w-full items-start gap-4 rounded-[20px] border border-hairline-strong bg-canvas p-5 text-left active:bg-blush-50"
          >
            <span
              aria-hidden="true"
              className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-blush-100 font-display text-[24px] text-rose-deep"
            >
              {persona.avatar}
            </span>
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-center gap-2">
                <span className="font-display text-[22px] leading-tight text-ink">
                  {persona.display_name}
                </span>
                {currentId === persona.persona_id ? (
                  <Badge tone="rose">Đang dùng</Badge>
                ) : null}
              </span>
              <span className="mt-0.5 block text-[13px] text-muted">
                {persona.university}, năm {persona.study_year}
              </span>
              <span className="mt-2 block text-[14px] leading-relaxed text-body">
                {persona.story_vi}
              </span>
            </span>
            <IconChevronRight className="mt-3 h-5 w-5 shrink-0 text-muted" />
          </button>
        </li>
      ))}
    </ul>
  );
}