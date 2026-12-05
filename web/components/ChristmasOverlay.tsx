"use client";

import { useEffect, useState } from "react";

import {
  DEFAULT_FESTIVE_SETTINGS,
  FESTIVE_CONFIGS,
  FESTIVE_EVENT,
  loadFestiveSettings,
  resolveActiveFestival,
  type FestiveSettings,
} from "@/lib/festive";

interface ParticleSpec {
  id: number;
  left: number;
  size: number;
  duration: number;
  delay: number;
  opacity: number;
}

// Fixed positions and speeds (avoid Math.random during render to prevent hydration mismatch)
const PARTICLES: ParticleSpec[] = [
  { id: 1, left: 3, size: 12, duration: 11, delay: -2, opacity: 0.58 },
  { id: 2, left: 8, size: 10, duration: 14, delay: -7, opacity: 0.45 },
  { id: 3, left: 13, size: 15, duration: 12.5, delay: -4, opacity: 0.62 },
  { id: 4, left: 18, size: 11, duration: 16, delay: -11, opacity: 0.44 },
  { id: 5, left: 23, size: 13, duration: 10.5, delay: -1, opacity: 0.6 },
  { id: 6, left: 28, size: 10, duration: 15, delay: -9, opacity: 0.48 },
  { id: 7, left: 33, size: 16, duration: 13, delay: -5, opacity: 0.56 },
  { id: 8, left: 38, size: 12, duration: 17, delay: -13, opacity: 0.42 },
  { id: 9, left: 43, size: 11, duration: 12, delay: -3, opacity: 0.52 },
  { id: 10, left: 48, size: 14, duration: 14.5, delay: -8, opacity: 0.6 },
  { id: 11, left: 53, size: 10, duration: 11.5, delay: -6, opacity: 0.46 },
  { id: 12, left: 58, size: 15, duration: 13.5, delay: -10, opacity: 0.58 },
  { id: 13, left: 63, size: 11, duration: 16.5, delay: -2.5, opacity: 0.48 },
  { id: 14, left: 68, size: 13, duration: 11, delay: -7.5, opacity: 0.62 },
  { id: 15, left: 73, size: 11, duration: 15.5, delay: -12, opacity: 0.46 },
  { id: 16, left: 78, size: 16, duration: 12.8, delay: -4.5, opacity: 0.56 },
  { id: 17, left: 83, size: 10, duration: 14, delay: -9.5, opacity: 0.48 },
  { id: 18, left: 88, size: 14, duration: 10.8, delay: -1.5, opacity: 0.6 },
  { id: 19, left: 93, size: 12, duration: 16, delay: -6.5, opacity: 0.46 },
  { id: 20, left: 97, size: 13, duration: 13.2, delay: -11.5, opacity: 0.52 },
  { id: 21, left: 16, size: 12, duration: 18, delay: -14, opacity: 0.4 },
  { id: 22, left: 46, size: 13, duration: 15.2, delay: -5.5, opacity: 0.48 },
  { id: 23, left: 75, size: 13, duration: 17.5, delay: -8.5, opacity: 0.44 },
];

/** Delicate SVG corner flourish hugging the 4 corners so it doesn't cover buttons. */
function CornerFlourish({
  color,
  className,
}: {
  color: string;
  className: string;
}) {
  return (
    <svg
      viewBox="0 0 64 64"
      fill="none"
      className={`pointer-events-none fixed h-6 w-6 opacity-70 md:h-9 md:w-9 ${className}`}
      aria-hidden="true"
    >
      <path
        d="M4 44 V16 Q4 4 16 4 H44"
        stroke={color}
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <path
        d="M10 34 V18 Q10 10 18 10 H34"
        stroke={color}
        strokeWidth="1.2"
        strokeDasharray="3 3"
        strokeLinecap="round"
        opacity="0.65"
      />
      <circle cx="16" cy="16" r="2" fill={color} opacity="0.8" />
    </svg>
  );
}

/**
 * App-wide festive overlay (Christmas, Tet, Valentine's, Mar 8, Oct 20,
 * Mid-Autumn, Apr 30 & Sep 2, User's Birthday).
 * Respects prefers-reduced-motion, uses pointer-events-none so it never blocks clicks,
 * and is toggled in General Settings so no floating button overlaps the UI.
 */
export function ChristmasOverlay() {
  const [settings, setSettings] = useState<FestiveSettings>(DEFAULT_FESTIVE_SETTINGS);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    const sync = () => {
      setSettings(loadFestiveSettings());
      setHydrated(true);
    };
    const timer = setTimeout(sync, 0);
    window.addEventListener(FESTIVE_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      clearTimeout(timer);
      window.removeEventListener(FESTIVE_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  const activeId = hydrated ? resolveActiveFestival(settings) : null;
  const theme = activeId ? FESTIVE_CONFIGS[activeId] : null;

  if (!theme) return null;

  return (
    <div
      aria-hidden="true"
      className="christmas-layer no-print pointer-events-none fixed inset-0 z-30 overflow-hidden"
    >
      {/* Thin border frame hugging screen edges, never crossing buttons */}
      <div
        className="fixed inset-0 border-2 md:inset-0.5 md:rounded-[12px] md:border-[1.5px]"
        style={{
          borderColor: theme.borderColor,
          boxShadow: `inset 0 0 18px ${theme.glowColor}`,
        }}
      />
      <div
        className="fixed inset-1.5 hidden rounded-[10px] border border-dashed md:block"
        style={{
          borderColor: theme.borderColor,
          opacity: 0.28,
        }}
      />

      {/* 4 SVG corner flourishes tucked neatly into the corners */}
      <CornerFlourish color={theme.lightColors[0]} className="left-0.5 top-0.5" />
      <CornerFlourish
        color={theme.lightColors[1]}
        className="right-0.5 top-0.5 rotate-90"
      />
      <CornerFlourish
        color={theme.lightColors[2]}
        className="bottom-0.5 left-0.5 -rotate-90 hidden md:block"
      />
      <CornerFlourish
        color={theme.lightColors[3]}
        className="bottom-0.5 right-0.5 rotate-180 hidden md:block"
      />

      {/* Thin festive string lights along the top edge (does not cover header/buttons) */}
      <div className="relative w-full">
        <svg
          viewBox="0 0 1200 18"
          preserveAspectRatio="none"
          className="h-[11px] w-full md:h-[15px]"
        >
          <path
            d="M0 2 Q100 16 200 2 T400 2 T600 2 T800 2 T1000 2 T1200 2"
            fill="none"
            stroke={theme.borderColor}
            strokeWidth="1.4"
          />
        </svg>
        <div className="absolute inset-x-3 top-0.5 flex items-start justify-around">
          {Array.from({ length: 16 }).map((_, idx) => {
            const color = theme.lightColors[idx % theme.lightColors.length];
            return (
              <span
                key={idx}
                className={`christmas-bulb inline-block h-1.5 w-1.5 rounded-full md:h-[7px] md:w-[7px] ${
                  idx % 2 === 1 ? "hidden sm:inline-block" : ""
                }`}
                style={{
                  backgroundColor: color,
                  boxShadow: `0 0 8px 1.5px ${color}`,
                  marginTop: idx % 2 === 1 ? "4px" : "0px",
                  animationDelay: `${(idx % 6) * 0.45}s`,
                }}
              />
            );
          })}
        </div>
      </div>

      {/* Tiny corner icons shown only on larger screens to avoid overlapping buttons on mobile */}
      <span className="fixed bottom-2.5 left-2.5 hidden select-none text-[12px] opacity-65 md:inline">
        {theme.corners[2]}
      </span>
      <span className="fixed bottom-2.5 right-2.5 hidden select-none text-[12px] opacity-65 md:inline">
        {theme.corners[3]}
      </span>

      {/* Gently falling festive particles (toggled in General Settings) */}
      {settings.fallingParticles
        ? PARTICLES.map((p, idx) => (
            <span
              key={`${theme.id}_${p.id}`}
              className="christmas-flake absolute -top-6 select-none"
              style={{
                left: `${p.left}%`,
                fontSize: `${p.size}px`,
                opacity: p.opacity,
                animationDuration: `${p.duration}s`,
                animationDelay: `${p.delay}s`,
              }}
            >
              {theme.glyphs[idx % theme.glyphs.length]}
            </span>
          ))
        : null}
    </div>
  );
}
