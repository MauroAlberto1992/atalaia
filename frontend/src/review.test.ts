// Regression tests for the frontend review. Each failed before the fix.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { connectLive } from "./live";
import { useTrackStore } from "./store";
import type { Alert, Track } from "./types";

const s = () => useTrackStore.getState();
const track = (mmsi: number): Track => ({
  mmsi, ship_name: "T", latitude: 37, longitude: -8, sog: 0, cog: 0, true_heading: 511,
  navigational_status: 0, last_seen: "2026-11-28T12:00:00Z", ais_class: "A", stale: false,
  distance_nm: 0, avg_speed_kn: 0,
});
const alert = (mmsi: number): Alert => ({
  id: 1, kind: "loitering", mmsi, ship_name: "T", zone: null, at: "2026-11-28T12:00:00Z",
  message: "m", other_mmsi: null,
});

beforeEach(() => {
  s().cancelDraw();
  useTrackStore.setState({ tracks: {}, selected: null, window: "live", dbRoute: null, dbError: null, historyShip: null });
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {}))); // never resolves: no network in tests
});
afterEach(() => vi.unstubAllGlobals());

describe("drawing", () => {
  it("a double-click does not add the same point twice", () => {
    s().startDraw();
    for (const p of [[36.9, -8.5], [36.9, -8.4], [36.8, -8.45], [36.8, -8.45], [36.8, -8.45]] as const)
      s().addDraftPoint([p[0], p[1]]);
    expect(s().draft).toHaveLength(3);
  });
});

describe("selection", () => {
  it("a ship leaving the map takes its recorded route with it", () => {
    s().applyLive({ type: "snapshot", tracks: [track(1)], alerts: [] });
    useTrackStore.setState({ selected: 1, window: 24, dbRoute: { mmsi: 1, hours: 24, thinned: false, segments: [], stats: { points: 0, distance_nm: 0, moving_time_s: 0, avg_speed_kn: 0, longest_gap_s: 0 } } });
    s().applyLive({ type: "remove", mmsi: 1 });
    expect(s().selected).toBeNull();
    expect(s().dbRoute).toBeNull();
    expect(s().window).toBe("live");
  });

  it("an alert for the selected ship keeps its route window", () => {
    s().applyLive({ type: "snapshot", tracks: [track(1)], alerts: [] });
    useTrackStore.setState({ selected: 1, window: 168 });
    s().focusAlert(alert(1));
    expect(s().window).toBe(168);
    expect(s().focus).toEqual([-8, 37]);
  });
});

describe("live socket", () => {
  it("a socket closed on purpose no longer changes the connection state", () => {
    const sockets: { onopen?: () => void; onclose?: () => void; close: () => void }[] = [];
    class FakeSocket {
      onopen?: () => void;
      onclose?: () => void;
      onmessage?: () => void;
      constructor() {
        sockets.push(this);
      }
      close() {}
    }
    vi.stubGlobal("WebSocket", FakeSocket);
    vi.stubGlobal("location", { protocol: "http:", host: "localhost" });
    vi.stubGlobal("window", { setTimeout: () => 0, clearTimeout: () => {} });
    const stop1 = connectLive("en");
    stop1(); // StrictMode cleanup
    const stop2 = connectLive("en");
    sockets[1]?.onopen?.();
    sockets[0]?.onclose?.(); // the first socket's late close event
    expect(s().connection).toBe("open");
    stop2();
  });
});
