import { useEffect } from "react";
import { AlertPanel } from "./AlertPanel";
import { useAuth } from "./auth";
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
  useEffect(() => connectLive(), []); // returns the cleanup that closes the socket
  return (
    <>
      <MapView />
      <StatusBar />
      <ShipPanel />
      <AlertPanel />
      <div className="left-stack">
        <RecentShips />
        <button className="home-button" onClick={() => useTrackStore.getState().goHome()}>
          ⌂ Whole area
        </button>
        <DrawArea />
      </div>
    </>
  );
}
