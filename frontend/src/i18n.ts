import { create } from "zustand";

// Our own texts in English and Portuguese (phase 18). Data from outside
// (ship names, AIS fields, port and area names) is passed in as parameters and
// never translated. Templates use {name} placeholders.
//
// `pt` is typed as Record<Key, string>: a key missing in Portuguese is a type
// error, so `npm run build` (tsc -b) fails on an incomplete translation.

export type Lang = "en" | "pt";
export const LANGS: Lang[] = ["en", "pt"];

const en = {
  // status bar
  "status.connecting": "Connecting…",
  "status.open": "Live",
  "status.closed": "Disconnected",
  "status.ships": "{count} ships",
  "status.stale": " ({count} stale)",
  "status.trawling": "{count} trawling-like",
  "status.trawlingHint": "Behaviour compatible with trawling (orange ring)",
  "status.simulated": "SIMULATED sensor",
  "status.dark": "{count} dark",
  "status.detections": "Detections",
  "status.depth": "Depth",
  "status.depthHint": "Sea depth, EMODnet (not for navigation)",
  "status.logout": "Log out",
  "status.newAlert": "{count} new alert",
  "status.newAlerts": "{count} new alerts",
  "status.language": "Language",
  // alerts panel
  "alerts.title": "Alerts",
  "alerts.filter": "Filter alerts",
  "alerts.attention": "Attention",
  "alerts.attentionHint": "Last hour, highest priority first",
  "alerts.group.zones": "Zones",
  "alerts.group.behaviour": "Behaviour",
  "alerts.group.system": "System",
  "alerts.all": "All",
  "alerts.emptyAttention": "Nothing in the last hour",
  "alerts.emptyGroups": "No alerts in the selected groups",
  // login
  "login.password": "Password",
  "login.submit": "Log in",
  // left stack
  "home.whole": "⌂ Whole area",
  "recent.title": "Recent ships (24 h)",
  "recent.loading": "Loading…",
  "recent.sort": "Sort ships",
  "recent.sort.recent": "Recent",
  "recent.sort.live": "Live first",
  "recent.sort.points": "Points",
  "recent.live": "live",
  "recent.points": "{count} pts",
  // drawing
  "draw.button": "✎ Draw area",
  "draw.hint":
    "Click on the map to add points ({count} so far). Double-click, or click the first point, to close the area. Esc cancels.",
  "draw.name": "Name",
  "draw.kind": "Area kind",
  "draw.kind.watch": "watch",
  "draw.kind.restricted": "restricted",
  "draw.alerts": "Alerts when a ship or a dark contact enters. Ships already inside are not alerted.",
  "draw.save": "Save",
  "draw.cancel": "Cancel",
  "draw.created": '"{name}" created. Ships already inside are not alerted.',
  "draw.createdNotSaved": '"{name}" created, but not saved (no database): lost on restart.',
  // map popups
  "map.zoneInfo": "Drawn area ({kind}): alerts when a ship or a dark contact enters.",
  "map.deleteArea": "Delete area",
  "map.deleteFailed": "Could not delete: {error}",
  "map.showMmsi": "Show MMSI {mmsi}",
  "map.noData": "No data for {duration}",
  "map.depthCredit": "Depth: {link} DTM 2024, EU, CC BY 4.0. Not for navigation.",
  "dark.moving": "~{sog} kn heading {cog}°",
  "dark.still": "speed not yet known",
  "dark.seen": "{count} sensor detections, {motion}",
  "dark.possibleTitle": "{id}: possibly an AIS ship",
  "dark.possibleLine": "{name} (MMSI {mmsi}), last AIS {age} min ago, could be here.",
  "dark.unnamed": "unnamed",
  "dark.possibleNote": "Not dark: no alert. SIMULATED sensor.",
  "dark.title": "{id}: dark contact",
  "dark.noShip": "No AIS ship seen in the last hour could be here.",
  "dark.note": "SIMULATED sensor.",
  // ship panel
  "ship.close": "Close",
  "ship.window": "Route window",
  "ship.window.live": "Live",
  "ship.loadingRoute": "Loading route…",
  "ship.unknown": "Unknown",
  "ship.mmsi": "MMSI",
  "ship.aisClass": "AIS class",
  "ship.classB": "B (small craft)",
  "ship.type": "Type",
  "ship.draught": "Draught",
  "ship.length": "Length",
  "ship.declared": "{value} m (declared)",
  "ship.notReported": "not reported",
  "ship.depth": "Depth here",
  "ship.depthValue": "~{value} m (EMODnet)",
  "ship.na": "n/a",
  "ship.behaviour": "Behaviour",
  "ship.trawling": "compatible with trawling",
  "ship.source": "Source",
  "ship.sourceFused": "AIS + sensor (SIMULATED)",
  "ship.position": "Position",
  "ship.speed": "Speed",
  "ship.course": "Course",
  "ship.heading": "Heading",
  "ship.status": "Status",
  "ship.statusCode": "Code {code}",
  "ship.lastSeen": "Last seen",
  "ship.staleSuffix": " (stale)",
  "ship.notLive": "{ago} (not live)",
  "ship.distance": "Distance",
  "ship.avgSpeed": "Avg speed",
  "ship.moving": "{value} kn (moving)",
  "ship.points": "Points",
  "ship.thinned": " (thinned)",
  "ship.longestGap": "Longest gap",
  "ship.none": "none",
  // time
  "time.agoS": "{s}s ago",
  "time.agoM": "{m}m {s}s ago",
  "time.agoH": "{h}h {m}m ago",
  // navigational status (ITU-R M.1371)
  "nav.0": "Under way (engine)",
  "nav.1": "At anchor",
  "nav.2": "Not under command",
  "nav.3": "Restricted manoeuvrability",
  "nav.4": "Constrained by draught",
  "nav.5": "Moored",
  "nav.6": "Aground",
  "nav.7": "Fishing",
  "nav.8": "Under way (sailing)",
  "nav.14": "AIS-SART",
  "nav.15": "Not defined",
  // ship type labels, keyed by the backend's English label (ship_types.py)
  "type.Fishing": "Fishing",
  "type.Towing": "Towing",
  "type.Dredger": "Dredger",
  "type.Diving": "Diving",
  "type.Military": "Military",
  "type.Sailing": "Sailing",
  "type.Pleasure craft": "Pleasure craft",
  "type.Pilot": "Pilot",
  "type.Search and rescue": "Search and rescue",
  "type.Tug": "Tug",
  "type.Port tender": "Port tender",
  "type.Anti-pollution": "Anti-pollution",
  "type.Law enforcement": "Law enforcement",
  "type.Medical transport": "Medical transport",
  "type.Wing in ground": "Wing in ground",
  "type.High-speed craft": "High-speed craft",
  "type.Passenger": "Passenger",
  "type.Cargo": "Cargo",
  "type.Tanker": "Tanker",
  "type.Other": "Other",
  "type.Unknown": "Unknown ({code})",
} as const;

export type Key = keyof typeof en;

const pt: Record<Key, string> = {
  "status.connecting": "A ligar…",
  "status.open": "Ao vivo",
  "status.closed": "Desligado",
  "status.ships": "{count} navios",
  "status.stale": " ({count} sem sinal)",
  "status.trawling": "{count} tipo arrasto",
  "status.trawlingHint": "Comportamento compatível com arrasto (anel laranja)",
  "status.simulated": "Sensor SIMULADO",
  "status.dark": "{count} sem AIS",
  "status.detections": "Deteções",
  "status.depth": "Profundidade",
  "status.depthHint": "Profundidade do mar, EMODnet (não usar para navegação)",
  "status.logout": "Terminar sessão",
  "status.newAlert": "{count} alerta novo",
  "status.newAlerts": "{count} alertas novos",
  "status.language": "Idioma",
  "alerts.title": "Alertas",
  "alerts.filter": "Filtrar alertas",
  "alerts.attention": "Atenção",
  "alerts.attentionHint": "Última hora, maior prioridade primeiro",
  "alerts.group.zones": "Áreas",
  "alerts.group.behaviour": "Comportamento",
  "alerts.group.system": "Sistema",
  "alerts.all": "Todos",
  "alerts.emptyAttention": "Nada na última hora",
  "alerts.emptyGroups": "Sem alertas nos grupos escolhidos",
  "login.password": "Palavra-passe",
  "login.submit": "Entrar",
  "home.whole": "⌂ Área inteira",
  "recent.title": "Navios recentes (24 h)",
  "recent.loading": "A carregar…",
  "recent.sort": "Ordenar navios",
  "recent.sort.recent": "Recentes",
  "recent.sort.live": "Ao vivo primeiro",
  "recent.sort.points": "Pontos",
  "recent.live": "ao vivo",
  "recent.points": "{count} pts",
  "draw.button": "✎ Desenhar área",
  "draw.hint":
    "Clique no mapa para adicionar pontos ({count} até agora). Duplo clique, ou clique no primeiro ponto, para fechar a área. Esc cancela.",
  "draw.name": "Nome",
  "draw.kind": "Tipo de área",
  "draw.kind.watch": "vigilância",
  "draw.kind.restricted": "restrita",
  "draw.alerts": "Alerta quando entra um navio ou um contacto sem AIS. Navios já lá dentro não geram alerta.",
  "draw.save": "Gravar",
  "draw.cancel": "Cancelar",
  "draw.created": '"{name}" criada. Navios já lá dentro não geram alerta.',
  "draw.createdNotSaved": '"{name}" criada, mas não gravada (sem base de dados): perde-se ao reiniciar.',
  "map.zoneInfo": "Área desenhada ({kind}): alerta quando entra um navio ou um contacto sem AIS.",
  "map.deleteArea": "Apagar área",
  "map.deleteFailed": "Não foi possível apagar: {error}",
  "map.showMmsi": "Mostrar MMSI {mmsi}",
  "map.noData": "Sem dados durante {duration}",
  "map.depthCredit": "Profundidade: {link} DTM 2024, UE, CC BY 4.0. Não usar para navegação.",
  "dark.moving": "~{sog} nós, rumo {cog}°",
  "dark.still": "velocidade ainda desconhecida",
  "dark.seen": "{count} deteções do sensor, {motion}",
  "dark.possibleTitle": "{id}: possivelmente um navio AIS",
  "dark.possibleLine": "{name} (MMSI {mmsi}), último AIS há {age} min, pode estar aqui.",
  "dark.unnamed": "sem nome",
  "dark.possibleNote": "Não é contacto sem AIS: sem alerta. Sensor SIMULADO.",
  "dark.title": "{id}: contacto sem AIS",
  "dark.noShip": "Nenhum navio AIS visto na última hora pode estar aqui.",
  "dark.note": "Sensor SIMULADO.",
  "ship.close": "Fechar",
  "ship.window": "Janela da rota",
  "ship.window.live": "Ao vivo",
  "ship.loadingRoute": "A carregar a rota…",
  "ship.unknown": "Desconhecido",
  "ship.mmsi": "MMSI",
  "ship.aisClass": "Classe AIS",
  "ship.classB": "B (embarcação pequena)",
  "ship.type": "Tipo",
  "ship.draught": "Calado",
  "ship.length": "Comprimento",
  "ship.declared": "{value} m (declarado)",
  "ship.notReported": "não indicado",
  "ship.depth": "Profundidade aqui",
  "ship.depthValue": "~{value} m (EMODnet)",
  "ship.na": "n/d",
  "ship.behaviour": "Comportamento",
  "ship.trawling": "compatível com arrasto",
  "ship.source": "Fonte",
  "ship.sourceFused": "AIS + sensor (SIMULADO)",
  "ship.position": "Posição",
  "ship.speed": "Velocidade",
  "ship.course": "Rumo",
  "ship.heading": "Proa",
  "ship.status": "Estado",
  "ship.statusCode": "Código {code}",
  "ship.lastSeen": "Última vez",
  "ship.staleSuffix": " (sem sinal)",
  "ship.notLive": "{ago} (fora do mapa ao vivo)",
  "ship.distance": "Distância",
  "ship.avgSpeed": "Velocidade média",
  "ship.moving": "{value} nós (em movimento)",
  "ship.points": "Pontos",
  "ship.thinned": " (reduzidos)",
  "ship.longestGap": "Maior falha",
  "ship.none": "nenhuma",
  "time.agoS": "há {s}s",
  "time.agoM": "há {m}m {s}s",
  "time.agoH": "há {h}h {m}m",
  "nav.0": "A navegar (motor)",
  "nav.1": "Fundeado",
  "nav.2": "Sem governo",
  "nav.3": "Manobrabilidade restrita",
  "nav.4": "Condicionado pelo calado",
  "nav.5": "Atracado",
  "nav.6": "Encalhado",
  "nav.7": "A pescar",
  "nav.8": "A navegar (vela)",
  "nav.14": "AIS-SART",
  "nav.15": "Não definido",
  "type.Fishing": "Pesca",
  "type.Towing": "Reboque",
  "type.Dredger": "Draga",
  "type.Diving": "Mergulho",
  "type.Military": "Militar",
  "type.Sailing": "Vela",
  "type.Pleasure craft": "Recreio",
  "type.Pilot": "Piloto",
  "type.Search and rescue": "Busca e salvamento",
  "type.Tug": "Rebocador",
  "type.Port tender": "Apoio portuário",
  "type.Anti-pollution": "Antipoluição",
  "type.Law enforcement": "Autoridade",
  "type.Medical transport": "Transporte médico",
  "type.Wing in ground": "Efeito solo (WIG)",
  "type.High-speed craft": "Alta velocidade",
  "type.Passenger": "Passageiros",
  "type.Cargo": "Carga",
  "type.Tanker": "Petroleiro",
  "type.Other": "Outro",
  "type.Unknown": "Desconhecido ({code})",
};

export const DICTS: Record<Lang, Record<Key, string>> = { en, pt };

export function translate(lang: Lang, key: Key, params: Record<string, string | number> = {}): string {
  return DICTS[lang][key].replace(/\{(\w+)\}/g, (m, name: string) =>
    name in params ? String(params[name]) : m,
  );
}

// Remembered per browser; storage may be unavailable (private mode).
const KEY = "minicop.lang";
export function initialLang(stored: string | null, browser: string | undefined): Lang {
  if (stored === "en" || stored === "pt") return stored;
  return (browser ?? "").toLowerCase().startsWith("pt") ? "pt" : "en";
}
function loadLang(): Lang {
  let stored: string | null = null;
  try {
    stored = localStorage.getItem(KEY);
  } catch {
    // ignore: fall back to the browser language
  }
  const lang = initialLang(stored, typeof navigator === "undefined" ? undefined : navigator.language);
  if (typeof document !== "undefined") document.documentElement.lang = lang;
  return lang;
}

interface LangStore {
  lang: Lang;
  setLang: (lang: Lang) => void;
}

export const useLang = create<LangStore>()((set) => ({
  lang: loadLang(),
  setLang: (lang) => {
    try {
      localStorage.setItem(KEY, lang);
    } catch {
      // ignore: the choice still works for this session
    }
    document.documentElement.lang = lang;
    set({ lang });
  },
}));

// Outside React (map popups, store): the current language at call time.
export function t(key: Key, params?: Record<string, string | number>): string {
  return translate(useLang.getState().lang, key, params);
}

// In components: re-renders when the language changes.
export function useT(): (key: Key, params?: Record<string, string | number>) => string {
  const lang = useLang((s) => s.lang);
  return (key, params) => translate(lang, key, params);
}

// Our ship type label (backend ship_types.py, English) in the current language.
// "Unknown (7)" keeps its code.
export function typeLabel(lang: Lang, label: string): string {
  const unknown = /^Unknown \((\d+)\)$/.exec(label);
  if (unknown) return translate(lang, "type.Unknown", { code: unknown[1] ?? "" });
  const key = `type.${label}`;
  return key in en ? translate(lang, key as Key) : label;
}

// Every request carries the language, so the backend answers in it (its own
// messages: alerts, errors). Use this instead of fetch for /api calls.
export function api(url: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("Accept-Language", useLang.getState().lang);
  return fetch(url, { ...init, headers });
}
