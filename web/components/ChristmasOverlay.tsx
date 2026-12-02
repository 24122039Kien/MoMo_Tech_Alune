"use client";

import { useEffect, useState } from "react";

import {
  DEFAULT_FESTIVE_SETTINGS,
  FESTIVE_CONFIGS,
  FESTIVE_EVENT,
  loadFestiveSettings,
  resolveActiveFestival,
  saveFestiveSettings,
  type FestiveSettings,
} from "@/lib/festive";
import { useLanguage } from "@/lib/i18n";

interface ParticleSpec {
  id: number;
  left: number;
  size: number;
  duration: number;
  delay: number;
  opacity: number;
}

// Vị trí và tốc độ cố định (không dùng Math.random khi render để tránh lệch hydration)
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

/** Hoa văn góc viền mảnh tinh tế bằng SVG, tự xoay cho cả 4 góc màn hình. */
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
      className={`pointer-events-none fixed h-12 w-12 opacity-80 ${className}`}
      aria-hidden="true"
    >
      <path
        d="M4 44 V16 Q4 4 16 4 H44"
        stroke={color}
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <path
        d="M10 34 V18 Q10 10 18 10 H34"
        stroke={color}
        strokeWidth="1.2"
        strokeDasharray="3 3"
        strokeLinecap="round"
        opacity="0.7"
      />
      <circle cx="16" cy="16" r="2.2" fill={color} opacity="0.85" />
    </svg>
  );
}

/**
 * Lớp phủ hiệu ứng lễ hội toàn ứng dụng (Giáng sinh, Tết, Valentine, 8/3, 20/10,
 * Trung thu, 30/4 & 2/9, Sinh nhật người dùng).
 * Tôn trọng prefers-reduced-motion, pointer-events-none để không cản thao tác.
 */
export function ChristmasOverlay() {
  const en = useLanguage() === "en";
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

  function quickToggle() {
    const nextMode = settings.mode === "off" ? "auto" : "off";
    const next: FestiveSettings = { ...settings, mode: nextMode };
    setSettings(next);
    saveFestiveSettings(next);
  }

  function toggleFalling() {
    const next: FestiveSettings = {
      ...settings,
      fallingParticles: !settings.fallingParticles,
    };
    setSettings(next);
    saveFestiveSettings(next);
  }

  return (
    <>
      {theme ? (
        <div
          aria-hidden="true"
          className="christmas-layer no-print pointer-events-none fixed inset-0 z-30 overflow-hidden"
        >
          {/* Khung viền kép phát sáng dịu: viền ngoài mượt + viền chỉ nét đứt mảnh bên trong */}
          <div
            className="fixed inset-1.5 rounded-[20px] border-[1.5px]"
            style={{
              borderColor: theme.borderColor,
              boxShadow: `inset 0 0 32px ${theme.glowColor}, 0 0 16px ${theme.glowColor}`,
            }}
          />
          <div
            className="fixed inset-2.5 hidden rounded-[16px] border border-dashed md:block"
            style={{
              borderColor: theme.borderColor,
              opacity: 0.45,
            }}
          />

          {/* 4 góc hoa văn SVG tinh tế tự đổi màu theo lễ hội */}
          <CornerFlourish color={theme.lightColors[0]} className="left-1.5 top-1.5" />
          <CornerFlourish
            color={theme.lightColors[1]}
            className="right-1.5 top-1.5 rotate-90"
          />
          <CornerFlourish
            color={theme.lightColors[2]}
            className="bottom-1.5 left-1.5 -rotate-90 hidden md:block"
          />
          <CornerFlourish
            color={theme.lightColors[3]}
            className="bottom-1.5 right-1.5 rotate-180 hidden md:block"
          />

          {/* Dây treo cong mềm mại + bóng đèn lễ hội dọc mép trên */}
          <div className="relative w-full">
            <svg
              viewBox="0 0 1200 24"
              preserveAspectRatio="none"
              className="h-[20px] w-full"
            >
              <path
                d="M0 4 Q100 22 200 4 T400 4 T600 4 T800 4 T1000 4 T1200 4"
                fill="none"
                stroke={theme.borderColor}
                strokeWidth="1.6"
              />
            </svg>
            <div className="absolute inset-x-4 top-1 flex items-start justify-around">
              {Array.from({ length: 18 }).map((_, idx) => {
                const color = theme.lightColors[idx % theme.lightColors.length];
                return (
                  <span
                    key={idx}
                    className="christmas-bulb inline-block h-2 w-2 rounded-full"
                    style={{
                      backgroundColor: color,
                      boxShadow: `0 0 10px 2px ${color}`,
                      marginTop: idx % 2 === 1 ? "7px" : "0px",
                      animationDelay: `${(idx % 6) * 0.45}s`,
                    }}
                  />
                );
              })}
            </div>
          </div>

          {/* 4 cụm biểu tượng nhỏ lồng gọn trong góc hoa văn */}
          <span className="fixed left-5 top-4 select-none text-[15px] opacity-80 drop-shadow-sm">
            {theme.corners[0]}
          </span>
          <span className="fixed right-5 top-4 select-none text-[15px] opacity-80 drop-shadow-sm">
            {theme.corners[1]}
          </span>
          <span className="fixed bottom-4 left-5 hidden select-none text-[15px] opacity-75 drop-shadow-sm md:inline">
            {theme.corners[2]}
          </span>
          <span className="fixed bottom-12 right-5 hidden select-none text-[14px] opacity-70 drop-shadow-sm md:bottom-14 md:inline">
            {theme.corners[3]}
          </span>

          {/* Hạt hiệu ứng lễ hội rơi nhẹ (bật/tắt trong Cài đặt) */}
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
      ) : null}

      {/* Nút bật/tắt nhanh hiệu ứng lễ hội & hiệu ứng rơi ở góc dưới */}
      {hydrated ? (
        <div className="no-print fixed bottom-20 right-3 z-40 flex items-center gap-1.5 md:bottom-4 md:right-4">
          {theme ? (
            <button
              type="button"
              onClick={toggleFalling}
              aria-pressed={settings.fallingParticles}
              title={
                settings.fallingParticles
                  ? en
                    ? "Turn off falling particles"
                    : "Tắt hiệu ứng rơi xuống"
                  : en
                    ? "Turn on falling particles"
                    : "Bật hiệu ứng rơi xuống"
              }
              className={`inline-flex h-8 items-center gap-1 rounded-full border px-2.5 text-[11px] font-semibold shadow-sm transition-transform hover:scale-105 active:scale-95 ${
                settings.fallingParticles
                  ? "border-rose/50 bg-white text-ink"
                  : "border-hairline-strong bg-white text-muted opacity-80"
              }`}
            >
              <span aria-hidden>{settings.fallingParticles ? "❄️" : "⏸️"}</span>
              <span className="hidden sm:inline">
                {settings.fallingParticles
                  ? en
                    ? "Falling: ON"
                    : "Rơi: Bật"
                  : en
                    ? "Falling: OFF"
                    : "Rơi: Tắt"}
              </span>
            </button>
          ) : null}
          <button
            type="button"
            onClick={quickToggle}
            aria-pressed={theme !== null}
            title={
              theme
                ? en
                  ? "Pause festive effects"
                  : "Tắt hiệu ứng lễ hội"
                : en
                  ? "Enable festive effects"
                  : "Bật hiệu ứng lễ hội"
            }
            className="inline-flex h-8 items-center gap-1 rounded-full border border-hairline-strong bg-white px-2.5 text-[11px] font-semibold text-ink shadow-sm transition-transform hover:scale-105 active:scale-95"
          >
            <span aria-hidden>{theme ? theme.icon : "✨"}</span>
            <span className="hidden sm:inline">
              {theme
                ? en
                  ? theme.labelEn
                  : theme.labelVi
                : en
                  ? "Festive FX"
                  : "Bật lễ hội"}
            </span>
          </button>
        </div>
      ) : null}
    </>
  );
}
