import { useEffect } from "react";
import { AlertPanel } from "./AlertPanel";
import { useAuth } from "./auth";
import { useLang, useT } from "./i18n";
import { Login } from "./Login";
import { DrawArea } from "./DrawArea";
import { connectLive } from "./live";
import { MapView } from "./MapView";
import { RecentShips } from "./RecentShips";
import { ShipPanel } from "./ShipPanel";
import { StatusBar } from "./StatusBar";
import { useTrackStore } from "./store";

export function App() {
  const auth = useAuth((s) => s.state);
  useEffect(() => void useAuth.getState().check(), []);
  if (auth === "checking") return null;
  if (auth === "login") return <Login />;
  return <LiveApp />;
}

function LiveApp() {
  const t = useT();
  // Reconnects when the language changes: /live renders our alert texts in
  // ?lang=, and the new snapshot replaces what is on screen (phase 18).
  const lang = useLang((s) => s.lang);
  useEffect(() => connectLive(lang), [lang]); // returns the cleanup that closes the socket
  return (
    <>
      <MapView />
      <StatusBar />
      <ShipPanel />
      <AlertPanel />
      <div className="left-stack">
        <RecentShips />
        <button className="home-button" onClick={() => useTrackStore.getState().goHome()}>
          {t("home.whole")}
        </button>
        <DrawArea />
      </div>
    </>
  );
}
