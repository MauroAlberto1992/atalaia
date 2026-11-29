import type { ExpressionSpecification } from "@maplibre/maplibre-gl-style-spec";
import type { FeatureCollection } from "geojson";
import {
  AttributionControl,
  MapLibreMap,
  Popup,
  setWorkerUrl,
  type GeoJSONSource,
  type MapLayerMouseEvent,
} from "maplibre-gl";
// MapLibre 6 loads its web worker from a file next to its own module. The dev
// server serves it from node_modules, but `vite build` does not copy it, so in
// production the request fell through to index.html and no map was drawn.
// Importing it with ?url makes Vite emit the file and gives us its final URL.
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef } from "react";
import { routeBounds, routeToGeo } from "./routeGeo";
import { chevronIcon, darkIcon, droneIcon, ICON_PIXEL_RATIO, movingIcon, stoppedIcon } from "./shipIcons";
import { api, t, useLang } from "./i18n";
import { darkInfo, type DarkInfo, sensorToGeo } from "./sensorGeo";
import { zoneLabelPoints } from "./zoneLabels";
import { useTrackStore } from "./store";
import type { Corner, DarkTrack, LngLat, Track, Zone } from "./types";

setWorkerUrl(workerUrl);

// The area being drawn: its points, and a line through them (closed once done).
function draftGeoJSON(points: Corner[], closed: boolean): FeatureCollection {
  const coords: [number, number][] = points.map(([lat, lon]) => [lon, lat]);
  const first = coords[0];
  const ring = closed && first && coords.length >= 3 ? [...coords, first] : coords;
  return {
    type: "FeatureCollection",
    features: [
      ...(ring.length >= 2 ? [{ type: "Feature" as const, properties: {}, geometry: { type: "LineString" as const, coordinates: ring } }] : []),
      ...coords.map((c) => ({ type: "Feature" as const, properties: {}, geometry: { type: "Point" as const, coordinates: c } })),
    ],
  };
}

// Popup for a drawn area: its name, kind and a Delete button.
function zonePopupContent(name: string, kind: string, popup: Popup): HTMLElement {
  const box = document.createElement("div");
  const title = document.createElement("div");
  title.className = "contact-title possible";
  title.textContent = name;
  const info = document.createElement("div");
  const kindLabel = kind === "watch" || kind === "restricted" ? t(`draw.kind.${kind}`) : kind;
  info.textContent = t("map.zoneInfo", { kind: kindLabel });
  const btn = document.createElement("button");
  btn.textContent = t("map.deleteArea");
  btn.onclick = () => {
    btn.disabled = true;
    api(`/api/zones/${encodeURIComponent(name)}`, { method: "DELETE" })
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        popup.remove(); // the map redraws when /live says the areas changed
      })
      .catch((e: unknown) => {
        info.textContent = t("map.deleteFailed", { error: String(e) });
        btn.disabled = false;
      });
  };
  box.append(title, info, btn);
  return box;
}

// Popup for a sensor contact, built with textContent (no HTML from data).
function contactPopup(info: DarkInfo, popup: Popup): HTMLElement {
  const box = document.createElement("div");
  const title = document.createElement("div");
  title.className = info.mmsi === null ? "contact-title dark" : "contact-title possible";
  title.textContent = info.title;
  box.append(title);
  for (const line of info.lines) {
    const row = document.createElement("div");
    row.textContent = line;
    box.append(row);
  }
  if (info.mmsi !== null) {
    const mmsi = info.mmsi;
    const btn = document.createElement("button");
    btn.textContent = t("map.showMmsi", { mmsi });
    btn.onclick = () => {
      useTrackStore.getState().select(mmsi);
      popup.remove();
    };
    box.append(btn);
  }
  return box;
}

// Short credit for the map; the full EMODnet acknowledgement is in the README.
// HTML (MapLibre attributions are HTML): only our own dictionary text goes in.
const depthCredit = () =>
  t("map.depthCredit", {
    link: '<a href="https://emodnet.ec.europa.eu/en/" target="_blank" rel="noreferrer">EMODnet</a>',
  });
const STYLE_URL = "https://tiles.openfreemap.org/styles/dark"; // free, no API key
const STOPPED_KNOTS = 0.5; // below this, show a circle instead of an arrow

// Area boxes from GET /area, in aisstream order: [[lat, lon], [lat, lon]].
type Box = [[number, number], [number, number]];

function isMoving(t: Track): boolean {
  // AIS uses COG 360 for "not available": no direction to show.
  return t.sog >= STOPPED_KNOTS && t.cog < 360;
}

// All ships go into one GeoJSON source. Updating one source per change is far
// cheaper than one DOM marker per ship once there are hundreds of ships.
function toGeoJSON(tracks: Record<number, Track>): FeatureCollection {
  return {
    type: "FeatureCollection",
    features: Object.values(tracks).map((t) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: [t.longitude, t.latitude] }, // GeoJSON: lon first!
      properties: {
        mmsi: t.mmsi,
        icon:
          (isMoving(t) ? "ship-moving" : "ship-stopped") +
          (t.ais_class === "B" ? "-b" : "") +
          (t.stale ? "-stale" : ""),
        cog: t.cog,
        stale: t.stale,
        aisClass: t.ais_class,
        // Confirmed by the (simulated) sensor in the last 2 minutes.
        sensorFresh: t.sensor_seen != null && Date.now() - Date.parse(t.sensor_seen) < 120_000,
        trawling: t.trawling === true,
      },
    })),
  };
}

// Zone colours by kind; unknown kinds fall back to grey.
const ZONE_COLOR: ExpressionSpecification = ["match", ["get", "kind"], "restricted", "#ef4444", "watch", "#a78bfa", "protected", "#22c55e", "speed", "#f59e0b", "port", "#64748b", "#94a3b8"];
// Ports are context (where stopping is normal), not alert areas: draw them faintly.
const IS_PORT: ExpressionSpecification = ["==", ["get", "kind"], "port"];

function zonesGeoJSON(zones: Zone[]): FeatureCollection {
  return {
    type: "FeatureCollection",
    features: zones.map((z) => ({
      type: "Feature",
      geometry: {
        type: "Polygon",
        // Config is [lat, lon]; GeoJSON is [lon, lat] and wants the ring
        // closed (first vertex repeated at the end). The backend guarantees
        // at least 3 vertices.
        coordinates: [[...z.polygon, ...z.polygon.slice(0, 1)].map(([lat, lon]) => [lon, lat])],
      },
      properties: { name: z.name, kind: z.kind, source: z.source },
    })),
  };
}

function routeGeoJSON(route: LngLat[]): FeatureCollection {
  // A line needs at least two points; an empty collection draws nothing.
  if (route.length < 2) return { type: "FeatureCollection", features: [] };
  return {
    type: "FeatureCollection",
    features: [{ type: "Feature", geometry: { type: "LineString", coordinates: route }, properties: {} }],
  };
}

export function MapView() {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);

  // Create the map once.
  useEffect(() => {
    // The div is rendered before effects run, so this only fails on a bug.
    if (!container.current) throw new Error("map container not mounted");
    const map = new MapLibreMap({
      container: container.current,
      style: STYLE_URL,
      center: [-8.0, 38.5], // replaced by the configured area below
      zoom: 6,
      // One compact attribution control, added once we know whether the
      // bathymetry (and its credit) is loaded: two controls stacked into a
      // wide banner that covered the alerts panel (seen in the browser test).
      attributionControl: false,
    });
    mapRef.current = map;

    const depthLayers: string[] = [];
    // Framed by the "whole area" button (store.goHome) and at start.
    let home: [[number, number], [number, number]] | null = null;

    api("/api/area")
      .then((r) => r.json())
      .then((area: { boxes: Box[] }) => {
        // Frame the union of all boxes (e.g. mainland + Madeira + Azores).
        const lats = area.boxes.flatMap(([[a], [b]]) => [a, b]);
        const lons = area.boxes.flatMap(([[, a], [, b]]) => [a, b]);
        home = [[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]];
        map.fitBounds(home, { padding: 20, animate: false });
      })
      .catch(() => {}); // keep the default view if the backend is down

    map.on("load", () => {
      // One image per combination: moving/stopped x Class A/B x live/stale.
      for (const classB of [false, true]) {
        for (const stale of [false, true]) {
          const suffix = (classB ? "-b" : "") + (stale ? "-stale" : "");
          const opts = { pixelRatio: ICON_PIXEL_RATIO };
          map.addImage(`ship-moving${suffix}`, movingIcon(stale, classB), opts);
          map.addImage(`ship-stopped${suffix}`, stoppedIcon(stale, classB), opts);
        }
      }
      map.addSource("ships", { type: "geojson", data: toGeoJSON(useTrackStore.getState().tracks) });
      // Zones, drawn first so they sit under routes and ships.
      map.addSource("zones", { type: "geojson", data: zonesGeoJSON([]) });
      map.addSource("zone-labels", { type: "geojson", data: zoneLabelPoints([]) });
      map.addLayer({ id: "zones-fill", type: "fill", source: "zones", paint: { "fill-color": ZONE_COLOR, "fill-opacity": ["case", IS_PORT, 0.05, 0.12] } });
      map.addLayer({ id: "zones-line", type: "line", source: "zones", paint: { "line-color": ZONE_COLOR, "line-width": 1.5, "line-dasharray": [3, 2], "line-opacity": ["case", IS_PORT, 0.4, 1] } });
      map.addLayer({
        id: "zones-label", type: "symbol", source: "zone-labels", // one point per zone
        filter: ["!", IS_PORT],
        layout: { "text-field": ["get", "name"], "text-size": 11 },
        paint: { "text-color": ZONE_COLOR, "text-halo-color": "#0c1220", "text-halo-width": 1.5 },
      });
      // Port names (hundreds, from OpenStreetMap) only when zoomed in.
      map.addLayer({
        id: "ports-label", type: "symbol", source: "zone-labels", minzoom: 12,
        filter: IS_PORT,
        layout: { "text-field": ["get", "name"], "text-size": 10 },
        paint: { "text-color": ZONE_COLOR, "text-halo-color": "#0c1220", "text-halo-width": 1.5 },
      });
      // Requests can overlap (a "zones" message right after a snapshot): only
      // the latest one's answer is drawn, or a slow old answer could bring back
      // a deleted area (review).
      let zonesRequest = 0;
      const loadZones = () => {
        const mine = ++zonesRequest;
        return api("/api/zones")
          .then((r) => {
            if (!r.ok) throw new Error(`HTTP ${r.status}`);
            return r.json() as Promise<Zone[]>;
          })
          .then((zones) => {
            if (mine !== zonesRequest) return;
            void (map.getSource("zones") as GeoJSONSource).setData(zonesGeoJSON(zones));
            void (map.getSource("zone-labels") as GeoJSONSource).setData(zoneLabelPoints(zones));
          })
          .catch(() => {});
      };
      void loadZones();

      // Depth shading (phase 17a): one image per bathymetry grid, hidden until toggled.
      // Inserted below the zones so areas and ships stay on top.
      api("/api/bathymetry")
        .then((r) => r.json())
        .then((info: { available: boolean; attribution?: string; grids?: { south: number; west: number; north: number; east: number }[] }) => {
          // Rebuilt on a language change: the credit is our text (phase 18).
          let credit: AttributionControl | null = null;
          const addCredit = () => {
            if (credit) map.removeControl(credit);
            credit = new AttributionControl({ compact: true, customAttribution: info.available ? depthCredit() : undefined });
            map.addControl(credit);
          };
          addCredit();
          map.once("remove", useLang.subscribe(addCredit));
          if (!info.available || !info.grids) return;
          info.grids.forEach((g, i) => {
            map.addSource(`depth-${i}`, {
              type: "image",
              url: `/api/bathymetry/${i}.png`,
              coordinates: [[g.west, g.north], [g.east, g.north], [g.east, g.south], [g.west, g.south]],
            });
            map.addLayer(
              { id: `depth-${i}`, type: "raster", source: `depth-${i}`, layout: { visibility: useTrackStore.getState().showDepth ? "visible" : "none" }, paint: { "raster-opacity": 0.8 } },
              "zones-fill",
            );
            depthLayers.push(`depth-${i}`);
          });
        })
        .catch(() => map.addControl(new AttributionControl({ compact: true })));

      // Area being drawn (phase 16): its outline and points.
      map.addSource("draft", { type: "geojson", data: draftGeoJSON([], false) });
      map.addLayer({ id: "draft-line", type: "line", source: "draft", paint: { "line-color": "#fbbf24", "line-width": 2, "line-dasharray": [2, 1] } });
      map.addLayer({ id: "draft-points", type: "circle", source: "draft", filter: ["==", ["geometry-type"], "Point"], paint: { "circle-radius": 4, "circle-color": "#fbbf24", "circle-stroke-color": "#0c1220", "circle-stroke-width": 1.5 } });

      // While drawing, a click adds a point instead of selecting things;
      // a double click (or a click on the first point) closes the area.
      map.on("click", (e) => {
        const st = useTrackStore.getState();
        if (!st.drawing || st.draftClosed) return;
        const first = st.draft[0];
        if (first && st.draft.length >= 3) {
          const p = map.project([first[1], first[0]]);
          if (Math.hypot(p.x - e.point.x, p.y - e.point.y) < 10) {
            st.closeDraft();
            return;
          }
        }
        st.addDraftPoint([e.lngLat.lat, e.lngLat.lng]);
      });
      map.on("dblclick", (e) => {
        const st = useTrackStore.getState();
        if (!st.drawing) return;
        e.preventDefault(); // no zoom
        st.closeDraft();
      });

      // Drawn areas: click for a popup with "Delete".
      const zonePopup = new Popup({ closeButton: true, className: "contact-popup" });
      map.on("click", "zones-fill", (e: MapLayerMouseEvent) => {
        if (useTrackStore.getState().drawing) return;
        // A ship or contact on top gets the click: the area's Delete popup
        // used to open as well, right next to the contact's details (review).
        if (map.queryRenderedFeatures(e.point, { layers: ["ships", "dark-tracks"] }).length) return;
        const p = e.features?.[0]?.properties as { name: string; kind: string; source: string } | undefined;
        if (!p || p.source !== "user") return;
        zonePopup.setLngLat(e.lngLat).setDOMContent(zonePopupContent(p.name, p.kind, zonePopup)).addTo(map);
      });

      // Route of the selected ship, drawn under the ship icons.
      map.addSource("route", { type: "geojson", data: routeGeoJSON([]) });
      map.addLayer({
        id: "route",
        type: "line",
        source: "route",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: { "line-color": "#facc15", "line-width": 2, "line-opacity": 0.8 },
      });
      // Recorded route from the database (phase 14): segments, gaps, points.
      const emptyGeo = routeToGeo(null);
      map.addSource("db-segments", { type: "geojson", data: emptyGeo.segments });
      map.addSource("db-gaps", { type: "geojson", data: emptyGeo.gaps });
      map.addSource("db-points", { type: "geojson", data: emptyGeo.points });
      map.addLayer({
        id: "db-gaps", type: "line", source: "db-gaps",
        // A gap is not a track: faint and dashed, never a confident line.
        paint: { "line-color": "#facc15", "line-width": 1.5, "line-opacity": 0.4, "line-dasharray": [2, 3] },
      });
      map.addLayer({
        id: "db-segments", type: "line", source: "db-segments",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: { "line-color": "#facc15", "line-width": 2, "line-opacity": 0.85 },
      });
      // Each received report: a chevron pointing the way the ship went next;
      // a lone report (no neighbour, no direction) stays a dot.
      map.addImage("route-chevron", chevronIcon(), { pixelRatio: ICON_PIXEL_RATIO });
      map.addLayer({
        id: "db-points", type: "symbol", source: "db-points",
        filter: ["!", ["get", "single"]],
        layout: {
          "icon-image": "route-chevron",
          "icon-rotate": ["get", "bearing"],
          "icon-rotation-alignment": "map", // relative to north, like ship arrows
          "icon-allow-overlap": true,
          "icon-size": 0.8,
        },
      });
      map.addLayer({
        id: "db-points-single", type: "circle", source: "db-points",
        filter: ["get", "single"],
        paint: { "circle-radius": 2.5, "circle-color": "#facc15", "circle-stroke-color": "#0c1220", "circle-stroke-width": 1 },
      });
      // Hovering a gap says how long there was no data.
      const gapPopup = new Popup({ closeButton: false, closeOnClick: false });
      map.on("mousemove", "db-gaps", (e: MapLayerMouseEvent) => {
        const minutes = e.features?.[0]?.properties.minutes as number | undefined;
        if (minutes === undefined) return;
        const text = minutes >= 60 ? `${Math.floor(minutes / 60)} h ${minutes % 60} min` : `${minutes} min`;
        gapPopup.setLngLat(e.lngLat).setText(t("map.noData", { duration: text })).addTo(map);
      });
      map.on("mouseleave", "db-gaps", () => gapPopup.remove());

      // SIMULATED sensor (phase 15): footprint, drone, raw detections, dark tracks.
      const emptySensor = sensorToGeo(null, []);
      map.addSource("sensor-footprint", { type: "geojson", data: emptySensor.footprint });
      map.addSource("sensor-drone", { type: "geojson", data: emptySensor.drone });
      map.addSource("sensor-detections", { type: "geojson", data: emptySensor.detections });
      map.addSource("dark-tracks", { type: "geojson", data: emptySensor.dark });
      map.addImage("drone", droneIcon(), { pixelRatio: ICON_PIXEL_RATIO });
      map.addImage("dark", darkIcon(), { pixelRatio: ICON_PIXEL_RATIO });
      map.addImage("possible-ais", darkIcon("#94a3b8", "#e2e8f0"), { pixelRatio: ICON_PIXEL_RATIO });
      map.addLayer({ id: "sensor-footprint-fill", type: "fill", source: "sensor-footprint", paint: { "fill-color": "#f8fafc", "fill-opacity": 0.04 } });
      map.addLayer({ id: "sensor-footprint-line", type: "line", source: "sensor-footprint", paint: { "line-color": "#f8fafc", "line-opacity": 0.35, "line-width": 1, "line-dasharray": [4, 3] } });
      map.addLayer({ id: "sensor-detections", type: "circle", source: "sensor-detections", layout: { visibility: "none" }, paint: { "circle-radius": 3, "circle-color": "#f8fafc", "circle-opacity": 0.5 } });
      map.addLayer({ id: "sensor-drone", type: "symbol", source: "sensor-drone", layout: { "icon-image": "drone", "icon-allow-overlap": true } });
      map.addLayer({
        id: "dark-tracks", type: "symbol", source: "dark-tracks",
        layout: { "icon-image": ["case", ["get", "possible"], "possible-ais", "dark"], "icon-allow-overlap": true, "text-field": ["get", "id"], "text-offset": [0, 1.3], "text-size": 11, "text-allow-overlap": true },
        paint: { "text-color": ["case", ["get", "possible"], "#cbd5e1", "#fca5a5"], "text-halo-color": "#0c1220", "text-halo-width": 1.5 },
      });
      const darkPopup = new Popup({ closeButton: true, className: "contact-popup" });
      map.on("click", "dark-tracks", (e: MapLayerMouseEvent) => {
        if (useTrackStore.getState().drawing) return;
        const p = e.features?.[0]?.properties as { track: string } | undefined;
        if (!p) return;
        // GeoJSON properties are flattened to strings, hence JSON. The text is
        // built now, in the current language, not when the data arrived.
        const info = darkInfo(JSON.parse(p.track) as DarkTrack);
        darkPopup.setLngLat(e.lngLat).setDOMContent(contactPopup(info, darkPopup)).addTo(map);
      });
      // AIS ships also confirmed by the sensor: a thin cyan ring.
      map.addLayer({
        id: "fused-ring", type: "circle", source: "ships",
        filter: ["==", ["get", "sensorFresh"], true],
        paint: { "circle-radius": 11, "circle-color": "transparent", "circle-stroke-color": "#22d3ee", "circle-stroke-width": 1.5, "circle-stroke-opacity": 0.8 },
      });

      // Behaviour compatible with trawling (phase 17b): an orange ring, so
      // the operator can find those ships without opening every panel.
      map.addLayer({
        id: "trawling-ring", type: "circle", source: "ships",
        filter: ["==", ["get", "trawling"], true],
        paint: { "circle-radius": 14, "circle-color": "transparent", "circle-stroke-color": "#fb923c", "circle-stroke-width": 2, "circle-stroke-opacity": 0.9 },
      });

      map.addLayer({
        id: "selected-ring",
        type: "circle",
        source: "ships",
        filter: ["==", ["get", "mmsi"], -1],
        paint: { "circle-radius": 14, "circle-color": "transparent", "circle-stroke-color": "#facc15", "circle-stroke-width": 2 },
      });
      map.addLayer({
        id: "ships",
        type: "symbol",
        source: "ships",
        layout: {
          "icon-image": ["get", "icon"],
          "icon-rotate": ["get", "cog"],
          "icon-rotation-alignment": "map", // rotate relative to north, not the screen
          "icon-allow-overlap": true, // never hide ships, even when crowded in port
          // Class B (small craft) drawn smaller, so they read differently at a glance.
          "icon-size": ["case", ["==", ["get", "aisClass"], "B"], 0.7, 1],
          // Draw live ships on top of stale ones.
          "symbol-sort-key": ["case", ["get", "stale"], 0, 1],
        },
        paint: { "icon-opacity": ["case", ["get", "stale"], 0.6, 1] },
      });
      map.on("click", "ships", (e: MapLayerMouseEvent) => {
        if (useTrackStore.getState().drawing) return; // clicks add points while drawing
        const mmsi = e.features?.[0]?.properties.mmsi as number | undefined;
        if (mmsi !== undefined) useTrackStore.getState().select(mmsi);
      });
      // While drawing, the crosshair stays: hovering a ship used to replace it (review).
      const drawingCursor = () => {
        const st = useTrackStore.getState();
        return st.drawing && !st.draftClosed ? "crosshair" : null;
      };
      map.on("mouseenter", "ships", () => (map.getCanvas().style.cursor = drawingCursor() ?? "pointer"));
      map.on("mouseleave", "ships", () => (map.getCanvas().style.cursor = drawingCursor() ?? ""));

      // Push store changes into the map. subscribe() runs outside React's
      // render cycle: the map is updated directly, nothing re-renders.
      let lastFocus: LngLat | null = null;
      let lastHome = useTrackStore.getState().homeRequests;
      let lastShowDepth = useTrackStore.getState().showDepth;
      let lastZonesVersion = useTrackStore.getState().zonesVersion;
      let lastDraft: unknown = null;
      let lastDraftClosed = false;
      let lastDrawingNow = false;
      let lastDbRoute: unknown = null;
      let lastSensor: unknown = null;
      let lastDark: unknown = null;
      const sync = () => {
        const { tracks, selected, route, focus, window, dbRoute, sensor, dark, showDetections, homeRequests } =
          useTrackStore.getState();
        const st = useTrackStore.getState();
        if (st.showDepth !== lastShowDepth) {
          lastShowDepth = st.showDepth;
          for (const id of depthLayers) map.setLayoutProperty(id, "visibility", st.showDepth ? "visible" : "none");
        }
        if (st.zonesVersion !== lastZonesVersion) {
          lastZonesVersion = st.zonesVersion;
          void loadZones();
        }
        if (st.draft !== lastDraft || st.draftClosed !== lastDraftClosed) {
          lastDraft = st.draft;
          lastDraftClosed = st.draftClosed;
          void (map.getSource("draft") as GeoJSONSource).setData(draftGeoJSON(st.draft, st.draftClosed));
        }
        const drawingNow = st.drawing && !st.draftClosed;
        if (drawingNow !== lastDrawingNow) {
          lastDrawingNow = drawingNow;
          map.getCanvas().style.cursor = drawingNow ? "crosshair" : "";
        }
        if (homeRequests !== lastHome) {
          lastHome = homeRequests;
          if (home) map.fitBounds(home, { padding: 20 });
        }
        if (sensor !== lastSensor || dark !== lastDark) {
          lastSensor = sensor;
          lastDark = dark;
          const geo = sensorToGeo(sensor, dark);
          void (map.getSource("sensor-footprint") as GeoJSONSource).setData(geo.footprint);
          void (map.getSource("sensor-drone") as GeoJSONSource).setData(geo.drone);
          void (map.getSource("sensor-detections") as GeoJSONSource).setData(geo.detections);
          void (map.getSource("dark-tracks") as GeoJSONSource).setData(geo.dark);
        }
        map.setLayoutProperty("sensor-detections", "visibility", showDetections ? "visible" : "none");
        if (focus && focus !== lastFocus) {
          // Same reference = same request; a click on an alert creates a new array.
          lastFocus = focus;
          map.flyTo({ center: focus, zoom: Math.max(map.getZoom(), 11) });
        }
        // setData returns a promise in MapLibre 6; we don't need to wait for it.
        void (map.getSource("ships") as GeoJSONSource).setData(toGeoJSON(tracks));
        // Live route only in "live" mode; a recorded window replaces it.
        void (map.getSource("route") as GeoJSONSource).setData(
          routeGeoJSON(window === "live" ? route : []),
        );
        if (dbRoute !== lastDbRoute) {
          lastDbRoute = dbRoute;
          const geo = routeToGeo(dbRoute);
          void (map.getSource("db-segments") as GeoJSONSource).setData(geo.segments);
          void (map.getSource("db-gaps") as GeoJSONSource).setData(geo.gaps);
          void (map.getSource("db-points") as GeoJSONSource).setData(geo.points);
          const bounds = dbRoute ? routeBounds(dbRoute) : null;
          if (bounds) map.fitBounds(bounds, { padding: 80, maxZoom: 13 });
        }
        map.setFilter("selected-ring", ["==", ["get", "mmsi"], selected ?? -1]);
      };
      sync();
      const unsubscribe = useTrackStore.subscribe(sync);
      map.once("remove", unsubscribe);
    });

    // The "sensor-confirmed" ring depends on the clock (2 min), not only on
    // store changes: redraw the ships every 10 s so it goes away on a quiet feed.
    const ringTimer = window.setInterval(() => {
      const src = map.getSource<GeoJSONSource>("ships");
      if (src) void src.setData(toGeoJSON(useTrackStore.getState().tracks));
    }, 10_000);
    return () => {
      window.clearInterval(ringTimer);
      map.remove();
    };
  }, []);

  return <div ref={container} className="map" />;
}
