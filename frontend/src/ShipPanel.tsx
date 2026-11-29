import { type ReactNode, useEffect, useState } from "react";
import { t, typeLabel, useLang, useT, type Key } from "./i18n";
import { useTrackStore } from "./store";
import { Term, type GlossKey } from "./Term";
import type { HistoryWindow } from "./types";

// AIS navigational status codes (ITU-R M.1371): labels in i18n.ts, "nav.<code>".
const NAV_CODES = new Set([0, 1, 2, 3, 4, 5, 6, 7, 8, 14, 15]);

export function useNow(intervalMs = 1000): number {
  // Lazy initialiser: Date.now() runs once, not on every render.
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);
  return now;
}

export function ago(iso: string, now: number): string {
  const s = Math.max(0, Math.round((now - Date.parse(iso)) / 1000));
  // t(), not useT(): callers are components that already re-render on a language change.
  if (s < 60) return t("time.agoS", { s });
  if (s < 3600) return t("time.agoM", { m: Math.floor(s / 60), s: s % 60 });
  return t("time.agoH", { h: Math.floor(s / 3600), m: Math.floor((s % 3600) / 60) });
}

function duration(seconds: number): string {
  const m = Math.round(seconds / 60);
  return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`;
}

const WINDOWS: { value: HistoryWindow; label: string }[] = [
  { value: "live", label: "" }, // translated: "ship.window.live"
  { value: 1, label: "1 h" },
  { value: 6, label: "6 h" },
  { value: 24, label: "24 h" },
  { value: 168, label: "7 d" },
];

export function ShipPanel() {
  const tr = useT();
  const lang = useLang((s) => s.lang);
  const track = useTrackStore((s) => (s.selected === null ? undefined : s.tracks[s.selected]));
  const historyShip = useTrackStore((s) => s.historyShip);
  const window = useTrackStore((s) => s.window);
  const dbRoute = useTrackStore((s) => s.dbRoute);
  const dbError = useTrackStore((s) => s.dbError);
  const select = useTrackStore((s) => s.select);
  const setWindow = useTrackStore((s) => s.setWindow);
  const now = useNow();
  if (!track && !historyShip) return null;

  // Labels with a glossary entry get a "*" and an explanation (phase 20).
  const term = (key: GlossKey, label: string): ReactNode => (
    <Term term={key} align="end">{label}</Term>
  );
  const rows: [ReactNode, string][] = track
    ? [
        [term("mmsi", tr("ship.mmsi")), String(track.mmsi)],
        [term("aisClass", tr("ship.aisClass")), track.ais_class === "B" ? tr("ship.classB") : "A"],
        [tr("ship.type"), track.ship_type_label ? typeLabel(lang, track.ship_type_label) : tr("ship.notReported")],
        [term("draught", tr("ship.draught")), track.draught_m != null ? tr("ship.declared", { value: track.draught_m.toFixed(1) }) : tr("ship.notReported")],
        [tr("ship.length"), track.length_m != null ? tr("ship.declared", { value: track.length_m.toFixed(0) }) : tr("ship.notReported")],
        // EMODnet grid, ~115 m cells: approximate, and not for navigation.
        [term("depth", tr("ship.depth")), track.depth_m != null ? tr("ship.depthValue", { value: track.depth_m.toFixed(0) }) : tr("ship.na")],
        // A hint from the last hour of positions, not a verdict (see context.toml).
        [term("trawling", tr("ship.behaviour")), track.trawling ? tr("ship.trawling") : "—"],
        [
          term("source", tr("ship.source")),
          // Confirmed by the (simulated) sensor in the last 2 minutes.
          track.sensor_seen && now - Date.parse(track.sensor_seen) < 120_000
            ? tr("ship.sourceFused")
            : "AIS",
        ],
        [tr("ship.position"), `${track.latitude.toFixed(5)}, ${track.longitude.toFixed(5)}`],
        // Units stay "kn" and "nm" in both languages (as at sea).
        [term("sog", tr("ship.speed")), `${track.sog.toFixed(1)} kn`],
        [term("cog", tr("ship.course")), track.cog < 360 ? `${track.cog.toFixed(1)}°` : tr("ship.na")],
        [term("heading", tr("ship.heading")), track.true_heading === 511 ? tr("ship.na") : `${track.true_heading}°`],
        [
          tr("ship.status"),
          NAV_CODES.has(track.navigational_status)
            ? tr(`nav.${track.navigational_status}` as Key)
            : tr("ship.statusCode", { code: track.navigational_status }),
        ],
        [tr("ship.lastSeen"), ago(track.last_seen, now) + (track.stale ? tr("ship.staleSuffix") : "")],
      ]
    : historyShip
      ? [
          // Not on the live map: only what the database knows.
          [term("mmsi", tr("ship.mmsi")), String(historyShip.mmsi)],
          [term("aisClass", tr("ship.aisClass")), historyShip.ais_class === "B" ? tr("ship.classB") : "A"],
          [tr("ship.lastSeen"), tr("ship.notLive", { ago: ago(historyShip.last_seen, now) })],
        ]
      : [];

  if (window === "live" && track) {
    rows.push([tr("ship.distance"), `${track.distance_nm.toFixed(2)} nm`]);
    rows.push([tr("ship.avgSpeed"), `${track.avg_speed_kn.toFixed(1)} kn`]);
  } else if (dbRoute) {
    const st = dbRoute.stats;
    rows.push([tr("ship.points"), `${st.points}${dbRoute.thinned ? tr("ship.thinned") : ""}`]);
    rows.push([tr("ship.distance"), `${st.distance_nm.toFixed(1)} nm`]);
    rows.push([tr("ship.avgSpeed"), tr("ship.moving", { value: st.avg_speed_kn.toFixed(1) })]);
    rows.push([tr("ship.longestGap"), st.longest_gap_s > 0 ? duration(st.longest_gap_s) : tr("ship.none")]);
  }

  const name = track?.ship_name || historyShip?.name || tr("ship.unknown");
  return (
    <aside className="panel">
      <header>
        <h2>{name}</h2>
        <button onClick={() => select(null)} aria-label={tr("ship.close")}>×</button>
      </header>
      <div className="windows" role="group" aria-label={tr("ship.window")}>
        {WINDOWS.map((w) => (
          <button
            key={String(w.value)}
            className="chip"
            aria-pressed={window === w.value}
            onClick={() => setWindow(w.value)}
          >
            {w.value === "live" ? tr("ship.window.live") : w.label}
          </button>
        ))}
      </div>
      {window !== "live" && !dbRoute && !dbError && <p className="note">{tr("ship.loadingRoute")}</p>}
      {dbError && <p className="note error">{dbError}</p>}
      <dl>
        {rows.map(([k, v], i) => (
          <div key={i}><dt>{k}</dt><dd>{v}</dd></div>
        ))}
      </dl>
    </aside>
  );
}
