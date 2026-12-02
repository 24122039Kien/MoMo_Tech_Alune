import { describe, expect, it } from "vitest";

import { dayDiff, dayLabel, formatDayMonth, formatSignedVND, formatVND, SIM_TODAY } from "@/lib/format";

describe("money", () => {
  it("writes VND with dots and đ", () => {
    expect(formatVND(1_800_000)).toBe("1.800.000đ");
    expect(formatVND(-45_000)).toBe("45.000đ");
  });

  it("signs income and spending", () => {
    expect(formatSignedVND(-45_000)).toBe("−45.000đ");
    expect(formatSignedVND(850_000)).toBe("+850.000đ");
    expect(formatSignedVND(0)).toBe("0đ");
  });
});

describe("dates", () => {
  it("counts days on the date part only", () => {
    expect(dayDiff("2026-11-29T23:59:00+07:00", "2026-11-30T00:01:00+07:00")).toBe(1);
    expect(dayDiff("2026-11-01", "2026-12-01")).toBe(30);
  });

  it("shows day/month", () => {
    expect(formatDayMonth("2026-11-29T09:00:00+07:00")).toBe("29/11");
  });

  it("names today and yesterday relative to the demo date", () => {
    expect(dayLabel(SIM_TODAY)).toBe("Hôm nay");
    expect(dayLabel("2026-11-29")).toBe("Hôm qua");
    expect(dayLabel("2026-11-20")).toBe("20/11");
  });
});
