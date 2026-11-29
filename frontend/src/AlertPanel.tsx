import { useState } from "react";
import {
  ALERT_GROUPS,
  attentionList,
  type AlertGroup,
  countByGroup,
  filterAlerts,
  loadShownGroups,
  saveShownGroups,
} from "./alertFilter";
import { useT } from "./i18n";
import { useNow } from "./ShipPanel";
import { Term } from "./Term";
import { useTrackStore } from "./store";
import type { Alert } from "./types";

const ICON: Record<Alert["kind"], string> = {
  enter: "▶",
  exit: "◀",
  speeding: "⚡",
  dark: "◼",
  loitering: "↻",
  rendezvous: "⇄",
  reappeared: "◉",
  spoofing: "⚠",
  coverage_lost: "⊘",
  coverage_restored: "⊕",
  dark_vessel: "◆",
  dark_in_zone: "◆",
  impossible_position: "⛔",
  implausible_static: "?",
  type_mismatch: "≠",
};

function hhmm(iso: string): string {
  // 24h clock: compact and unambiguous in an operations view.
  return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
}

export function AlertPanel() {
  const t = useT();
  const alerts = useTrackStore((s) => s.alerts);
  const focusAlert = useTrackStore((s) => s.focusAlert);
  const markSeen = useTrackStore((s) => s.markSeen);
  // Lazy initialiser: read storage once, not on every render.
  const [shown, setShown] = useState<Set<AlertGroup>>(() => loadShownGroups());
  const [attention, setAttention] = useState(false);
  const now = useNow(30_000); // the "last hour" window moves even without new alerts
  if (alerts.length === 0) return null;

  const update = (next: Set<AlertGroup>) => {
    setShown(next);
    saveShownGroups(next);
  };
  const toggle = (g: AlertGroup) => {
    const next = new Set(shown);
    if (next.has(g)) next.delete(g);
    else next.add(g);
    update(next);
  };
  const counts = countByGroup(alerts);
  const visible = attention ? attentionList(alerts, now) : filterAlerts(alerts, shown);
  const allShown = shown.size === ALERT_GROUPS.length;

  return (
    // Hovering or touching the panel counts as "seen". The filter only affects
    // this list: the "new alerts" badge still counts everything.
    <section className="alerts" onMouseEnter={markSeen} onTouchStart={markSeen}>
      <header>
        <h3>{t("alerts.title")}</h3>
        <div className="filters" role="group" aria-label={t("alerts.filter")}>
          <Term term="attention">
            <button className="chip attention" aria-pressed={attention} onClick={() => setAttention(!attention)} title={t("alerts.attentionHint")}>
              {t("alerts.attention")}
            </button>
          </Term>
          {ALERT_GROUPS.map((g) => (
            <button
              key={g}
              className={`chip ${g}`}
              aria-pressed={shown.has(g)}
              onClick={() => toggle(g)}
            >
              {t(`alerts.group.${g}`)} {counts[g]}
            </button>
          ))}
          {!allShown && (
            <button className="chip all" onClick={() => update(new Set(ALERT_GROUPS))}>
              {t("alerts.all")}
            </button>
          )}
        </div>
      </header>
      <ul>
        {visible.map((a) => (
          <li key={a.id}>
            <button className={`alert ${a.kind}`} onClick={() => focusAlert(a)}>
              <span className="icon">{ICON[a.kind]}</span>
              <span className="time">{hhmm(a.at)}</span>
              {attention && <span className="prio" title={(a.reasons ?? []).join("\n")}>{a.priority}</span>}
              <span className="msg">
                {a.message}
                {attention && a.reasons && <span className="reasons">{a.reasons.join(" · ")}</span>}
              </span>
            </button>
          </li>
        ))}
        {visible.length === 0 && (
          <li className="empty">{t(attention ? "alerts.emptyAttention" : "alerts.emptyGroups")}</li>
        )}
      </ul>
    </section>
  );
}
