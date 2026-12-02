import { afterEach, describe, expect, it } from "vitest";

import { setCurrentLanguage } from "@/lib/i18n";
import { errorText, serverText } from "@/lib/serverText";

afterEach(() => setCurrentLanguage("vi"));

describe("server sentences", () => {
  it("are shown as sent in Vietnamese mode", () => {
    expect(serverText("Heo đất: Laptop")).toBe("Heo đất: Laptop");
    expect(serverText(null)).toBe("");
  });

  it("are translated in English mode", () => {
    setCurrentLanguage("en");
    expect(serverText("Heo đất: Quỹ dự phòng")).toMatch(/^Piggy bank: /);
  });
});

describe("API errors", () => {
  it("use the Vietnamese message from the server in Vietnamese mode", () => {
    expect(errorText("wrong_pin", "PIN chưa đúng")).toBe("PIN chưa đúng");
  });

  it("use the English text of the code and keep the support reference", () => {
    setCurrentLanguage("en");
    expect(errorText("receipt_unreadable", "Không thấy số tiền (mã #a1b2c3d4)")).toBe(
      "Alune could not read an amount in this photo. Please type it in. (ref #a1b2c3d4)",
    );
  });

  it("fall back to the server message for an unknown code", () => {
    setCurrentLanguage("en");
    expect(errorText("something_new", "Lỗi mới")).toBe("Lỗi mới");
  });
});
