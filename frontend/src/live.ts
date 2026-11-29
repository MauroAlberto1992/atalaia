import { useAuth } from "./auth";
import type { Lang } from "./i18n";
import { useTrackStore } from "./store";
import type { LiveMessage } from "./types";

const RECONNECT_DELAY_MS = 3000;

// Opens WS /live and feeds the store. Reconnects forever; each new connection
// starts with a snapshot, so the state is rebuilt without any extra logic.
// Returns a function that stops it (used by React's effect cleanup).
export function connectLive(lang: Lang): () => void {
  const { applyLive, setConnection } = useTrackStore.getState();
  let ws: WebSocket | null = null;
  let retryTimer: number | undefined;
  let stopped = false;

  const open = () => {
    setConnection("connecting");
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${scheme}://${location.host}/live?lang=${lang}`);
    // A socket closed on purpose (cleanup, e.g. React StrictMode's double
    // mount) must not touch the state any more: its late "close" used to set
    // "Disconnected" while the new socket was streaming (review).
    ws.onopen = () => {
      if (!stopped) setConnection("open");
    };
    // Trusted source (our own backend), so no runtime schema validation;
    // the cast is the contract with backend/src/minicop/api.py.
    ws.onmessage = (e: MessageEvent<string>) => {
      if (!stopped) applyLive(JSON.parse(e.data) as LiveMessage);
    };
    ws.onclose = () => {
      if (stopped) return;
      setConnection("closed");
      // Refused or dropped: if it's because the session ended, show the login.
      void useAuth.getState().check();
      retryTimer = window.setTimeout(open, RECONNECT_DELAY_MS);
    };
  };

  open();
  return () => {
    stopped = true;
    window.clearTimeout(retryTimer);
    ws?.close();
  };
}
