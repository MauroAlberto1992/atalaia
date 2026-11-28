import { describe, expect, it } from "vitest";
import { attentionList, countByGroup, filterAlerts, type AlertGroup } from "./alertFilter";
import type { Alert } from "./types";

const alert = (id: number, kind: Alert["kind"]): Alert => ({
  id, kind, mmsi: 1, ship_name: "T", zone: null, at: "2026-11-25T08:00:00Z", message: "m",
  other_mmsi: null,
});

const ALL: Alert[] = [
  alert(1, "enter"), alert(2, "dark"), alert(3, "loitering"), alert(4, "spoofing"), alert(5, "speeding"),
  alert(6, "coverage_lost"),
];

describe("alert filter", () => {
  it("counts alerts per group", () => {
    expect(countByGroup(ALL)).toEqual({ zones: 3, behaviour: 2, system: 1 });
  });

  it("shows only the selected groups, keeping order", () => {
    const behaviour = new Set<AlertGroup>(["behaviour"]);
    expect(filterAlerts(ALL, behaviour).map((a) => a.id)).toEqual([3, 4]);
  });

  it("shows nothing when no group is selected", () => {
    expect(filterAlerts(ALL, new Set())).toEqual([]);
  });
});

describe("attentionList (phase 17b)", () => {
  const now = Date.parse("2026-11-29T12:00:00Z");
  const at = (minAgo: number) => new Date(now - minAgo * 60_000).toISOString();
  const a = (id: number, priority: number, minAgo: number) => ({ ...alert(id, "dark_vessel"), priority, at: at(minAgo) });

  it("keeps the last hour, highest priority first, newest first among equals", () => {
    const list = attentionList([a(1, 30, 5), a(2, 80, 50), a(3, 80, 10), a(4, 99, 90), a(5, 0, 1)], now);
    expect(list.map((x) => x.id)).toEqual([3, 2, 1]); // 4 is older than an hour, 5 has no priority
  });

  it("stops at the limit", () => {
    const many = Array.from({ length: 15 }, (_, i) => a(i + 1, 50, i));
    expect(attentionList(many, now)).toHaveLength(10);
  });
});
