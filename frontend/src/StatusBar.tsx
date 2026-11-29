import { useAuth } from "./auth";
import { LANGS, useLang, useT } from "./i18n";
import { useTrackStore } from "./store";

export function StatusBar() {
  const t = useT();
  const lang = useLang((s) => s.lang);
  const setLang = useLang((s) => s.setLang);
  const count = useTrackStore((s) => Object.keys(s.tracks).length);
  const stale = useTrackStore((s) => Object.values(s.tracks).filter((t) => t.stale).length);
  const connection = useTrackStore((s) => s.connection);
  const unseen = useTrackStore((s) => s.unseen);
  const sensorOn = useTrackStore((s) => s.sensor !== null);
  const trawling = useTrackStore((s) => Object.values(s.tracks).filter((t) => t.trawling).length);
  const darkCount = useTrackStore((s) => s.dark.filter((d) => d.confirmed && d.possible_mmsi === null).length);
  const showDetections = useTrackStore((s) => s.showDetections);
  const toggleDetections = useTrackStore((s) => s.toggleDetections);
  const showDepth = useTrackStore((s) => s.showDepth);
  const authRequired = useAuth((s) => s.required);
  const toggleDepth = useTrackStore((s) => s.toggleDepth);
  return (
    <div className="status">
      <strong>MINI-COP</strong>
      <span className={`dot ${connection}`} />
      <span>{t(`status.${connection}`)}</span>
      <span className="sep">|</span>
      <span>{t("status.ships", { count })}{stale > 0 && t("status.stale", { count: stale })}</span>
      {trawling > 0 && <span className="trawl-count" title={t("status.trawlingHint")}>{t("status.trawling", { count: trawling })}</span>}
      {sensorOn && (
        <>
          <span className="sep">|</span>
          {/* Always labelled: simulated contacts must never pass for real ones. */}
          <span className="sim">{t("status.simulated")}</span>
          {darkCount > 0 && <span className="dark-count">{t("status.dark", { count: darkCount })}</span>}
          <button className="chip" aria-pressed={showDetections} onClick={toggleDetections}>
            {t("status.detections")}
          </button>
        </>
      )}
      <button className="chip" aria-pressed={showDepth} onClick={toggleDepth} title={t("status.depthHint")}>
        {t("status.depth")}
      </button>
      {authRequired && (
        <button className="chip" onClick={() => void useAuth.getState().logout()}>
          {t("status.logout")}
        </button>
      )}
      {unseen > 0 && <span className="badge">{t(unseen > 1 ? "status.newAlerts" : "status.newAlert", { count: unseen })}</span>}
      {/* Language switch (phase 18): EN | PT, remembered in this browser. */}
      <span className="langs" role="group" aria-label={t("status.language")}>
        {LANGS.map((l) => (
          <button key={l} className="chip" aria-pressed={lang === l} onClick={() => setLang(l)}>
            {l.toUpperCase()}
          </button>
        ))}
      </span>
    </div>
  );
}
