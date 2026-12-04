/**
 * Nearby-station markers on the live map (v3 Phase 12 F), plain DOM on MapLibre markers.
 *
 * - zoomed out: nothing;
 * - zoom ≥ NEARBY_DOTS_ZOOM with a station selected: its neighbours as dots (positions from the
 *   built-in registry copy, no data call);
 * - zoom ≥ NEARBY_VALUES_ZOOM: every neighbour inside the view with its value, loaded for the
 *   visible box only (/api/premium/map/nearby?bbox=…), refreshed every 60 s while visible;
 * - zoom ≥ NEARBY_IDS_ZOOM: the station id next to the value.
 *
 * The markers are a visual layer only (aria-hidden): the same values are in the station list,
 * where the selected station's neighbours are listed under it.
 */
import type { Map as MlMap, Marker } from "maplibre-gl";

import nearbyMeta from "@/generated/nearby.json";
import { NEARBY_IDS_ZOOM, nearbyMode, type NearbyMode } from "@/lib/map/config";
import { changeBinFor, fmtChange } from "@/lib/map/scale";
import type { MapNearbyResponse, MapNearbyStation } from "@/lib/premium/types";

type Ml = typeof import("maplibre-gl");
type Meta = { id: string; name: string; km: number; compass: string; lat: number; lon: number; settlement: boolean }; // prettier-ignore
const META = nearbyMeta.stations as Record<string, Meta[]>;

const REFRESH_MS = 60_000;
const NEUTRAL = "#56625F";

export class NearbyLayer {
  private markers = new Map<string, Marker>();
  private data = new Map<string, MapNearbyStation>();
  private enabled = true;
  private selected: string | null = null;
  private change = false;
  private mode: NearbyMode = "off";
  private forbidden = false;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private debounce: ReturnType<typeof setTimeout> | null = null;
  private ctrl: AbortController | null = null;
  private readonly onMove = () => this.update();

  constructor(
    private map: MlMap,
    private ml: Ml,
  ) {
    map.on("moveend", this.onMove);
  }

  set(opts: { enabled?: boolean; selected?: string | null; change?: boolean }) {
    if (opts.enabled !== undefined) this.enabled = opts.enabled;
    if (opts.selected !== undefined) this.selected = opts.selected;
    if (opts.change !== undefined) this.change = opts.change;
    this.update();
  }

  /** The current mode, for tests and the legend. */
  get current(): NearbyMode {
    return this.mode;
  }

  update() {
    const mode = nearbyMode(this.map.getZoom(), this.enabled, this.selected);
    this.mode = mode;
    this.map.getContainer().dataset.nearby = mode;
    if (mode !== "values") this.stopFetching();
    if (mode === "off") return this.draw([]);
    if (mode === "dots") {
      const rows = (META[this.selected ?? ""] ?? []).filter((r) => !r.settlement);
      return this.draw(rows.map((r) => ({ id: r.id, lat: r.lat, lon: r.lon, title: `${r.id} ${r.name}, ${r.km} km ${r.compass}`, value: null }))); // prettier-ignore
    }
    this.drawValues();
    if (this.debounce) clearTimeout(this.debounce);
    this.debounce = setTimeout(() => void this.load(), 250);
  }

  private drawValues() {
    const b = this.map.getBounds();
    const rows = [...this.data.values()].filter((s) => b.contains([s.lon, s.lat]));
    this.draw(
      rows.map((s) => {
        let value: { text: string; color: string };
        if (this.change) {
          const c = s.change_30;
          value = c
            ? { text: fmtChange(c.f_rounded), color: changeBinFor(c.f_rounded).color }
            : { text: "—", color: NEUTRAL };
        } else {
          value = s.latest
            ? { text: `${s.latest.temp.f_rounded}°`, color: "#0A6E69" }
            : { text: "—", color: NEUTRAL };
        }
        const what = this.change ? "30-min change" : "latest";
        const title = `${s.station_id} ${s.name}: ${what} ${value.text}${s.no_recent_reading ? " (no recent reading)" : ""}`; // prettier-ignore
        return { id: s.station_id, lat: s.lat, lon: s.lon, title, value };
      }),
    );
  }

  private draw(rows: { id: string; lat: number; lon: number; title: string; value: { text: string; color: string } | null }[]) {
    const keep = new Set(rows.map((r) => r.id));
    for (const [id, m] of this.markers) {
      if (!keep.has(id)) {
        m.remove();
        this.markers.delete(id);
      }
    }
    const ids = this.map.getZoom() >= NEARBY_IDS_ZOOM;
    for (const r of rows) {
      let m = this.markers.get(r.id);
      if (!m) {
        const el = document.createElement("div");
        el.setAttribute("aria-hidden", "true");
        el.dataset.testid = `nearby-marker-${r.id}`;
        m = new this.ml.Marker({ element: el, anchor: "center" }).setLngLat([r.lon, r.lat]).addTo(this.map);
        this.markers.set(r.id, m);
      }
      const el = m.getElement();
      el.title = r.title;
      el.style.zIndex = "1";
      el.style.pointerEvents = "auto";
      if (!r.value) {
        el.dataset.kind = "dot";
        el.textContent = "";
        // individual properties: MapLibre keeps the marker's position in el.style.transform
        Object.assign(el.style, { width: "10px", height: "10px", borderRadius: "50%", background: NEUTRAL, color: "", border: "2px solid #fff", boxShadow: "0 1px 3px rgba(16,26,28,.35)", padding: "0", font: "" }); // prettier-ignore
        continue;
      }
      el.dataset.kind = "value";
      el.textContent = ids ? `${r.id} ${r.value.text}` : r.value.text;
      Object.assign(el.style, { width: "auto", height: "auto", borderRadius: "9px", background: "#fff", color: r.value.color, border: `1.5px solid ${r.value.color}`, padding: "1px 5px", font: "600 11px/1.3 var(--font-mono, monospace)", whiteSpace: "nowrap", boxShadow: "0 1px 3px rgba(16,26,28,.25)" }); // prettier-ignore
    }
  } // prettier-ignore

  private async load() {
    if (this.forbidden || this.mode !== "values") return;
    if (typeof document !== "undefined" && document.visibilityState !== "visible") return this.schedule(); // prettier-ignore
    const b = this.map.getBounds();
    const [w, s, e, n] = [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()];
    if ((e - w) * (n - s) > 100) return; // the route refuses big boxes; never asked when zoomed in
    this.ctrl?.abort();
    const ctrl = new AbortController();
    this.ctrl = ctrl;
    try {
      const bbox = [w, s, e, n].map((x) => x.toFixed(3)).join(",");
      const res = await fetch(`/api/premium/map/nearby?bbox=${bbox}`, {
        cache: "no-store",
        credentials: "same-origin",
        signal: ctrl.signal,
      });
      if (res.status === 403) {
        this.forbidden = true;
        return;
      }
      if (!res.ok) throw new Error(String(res.status));
      const body = (await res.json()) as MapNearbyResponse;
      for (const st of body.stations) this.data.set(st.station_id, st);
      if (this.mode === "values") this.drawValues();
    } catch {
      // keep the last values; the next refresh tries again
    } finally {
      if (this.ctrl === ctrl) this.ctrl = null;
      this.schedule();
    }
  }

  private schedule() {
    if (this.timer) clearTimeout(this.timer);
    this.timer = this.mode === "values" ? setTimeout(() => void this.load(), REFRESH_MS) : null;
  }

  private stopFetching() {
    this.ctrl?.abort();
    this.ctrl = null;
    if (this.timer) clearTimeout(this.timer);
    if (this.debounce) clearTimeout(this.debounce);
    this.timer = null;
    this.debounce = null;
  }

  destroy() {
    this.stopFetching();
    this.map.off("moveend", this.onMove);
    this.markers.forEach((m) => m.remove());
    this.markers.clear();
  }
}
