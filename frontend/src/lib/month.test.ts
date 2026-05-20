import { describe, expect, it } from "vitest";
import { previousMonth } from "./month";

describe("previousMonth", () => {
  it("正常月份回退一个月", () => {
    expect(previousMonth("2026-05")).toBe("2026-04");
  });

  it("1 月跨年回到上一年 12 月", () => {
    expect(previousMonth("2026-01")).toBe("2025-12");
  });

  it("12 月回到 11 月", () => {
    expect(previousMonth("2026-12")).toBe("2026-11");
  });

  it("2 月回到 1 月时补零", () => {
    expect(previousMonth("2026-02")).toBe("2026-01");
  });

  it("10 月回到 9 月时补零", () => {
    expect(previousMonth("2026-10")).toBe("2026-09");
  });
});
