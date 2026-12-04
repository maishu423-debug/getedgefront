// Copy the station registry (ids + display names) from data/stations.yaml into
// src/generated/stations.json at build/dev time, so the web build never depends on the API
// being up (owner Phase 5 A4). Run automatically by the predev/prebuild/pretypecheck scripts.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const src = resolve(here, "../../../data/stations.yaml");
const out = resolve(here, "../src/generated/stations.json");

const yaml = readFileSync(src, "utf8");
const stations = [];
for (const block of yaml.split(/^(?=- id: )/m)) {
  const id = /^- id: (K[A-Z0-9]{3})\s*$/m.exec(block)?.[1];
  if (!id) continue;
  const name = /^ {2}name: "(.*)"\s*$/m.exec(block)?.[1]?.replace(/\\"/g, '"');
  // In the 5-minute feed unless the registry says `five_minute_feed: false` (v2 Phase 10 fixes).
  const fiveMinute = !/^ {2}five_minute_feed: false\s*$/m.test(block);
  stations.push({ id, name: name ?? id, fiveMinute });
}
if (stations.length === 0) throw new Error(`no stations found in ${src}`);
mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify({ source: "data/stations.yaml", stations }, null, 2) + "\n");
console.log(`gen-stations: ${stations.length} stations → src/generated/stations.json`);

// v3 Phase 12: neighbour metadata (names, distances, bearings; never readings) for the station
// page's Nearby section, so free visitors see the list without any data call. data/nearby.yaml is
// machine-written (tools/build_nearby.py → owner review) in one fixed shape, parsed here strictly:
// anything unexpected stops the build instead of being guessed.
const nearbySrc = resolve(here, "../../../data/nearby.yaml");
const nearbyOut = resolve(here, "../src/generated/nearby.json");
const COMPASS = [
  "N",
  "NNE",
  "NE",
  "ENE",
  "E",
  "ESE",
  "SE",
  "SSE",
  "S",
  "SSW",
  "SW",
  "WSW",
  "W",
  "WNW",
  "NW",
  "NNW",
];
const unq = (v) => {
  const t = v.trim();
  if (t.startsWith("'") && t.endsWith("'")) return t.slice(1, -1).replace(/''/g, "'");
  if (t.startsWith('"') && t.endsWith('"')) return JSON.parse(t);
  return t;
};
const settleIds = new Set(stations.map((s) => s.id));
const nearby = { approved: false, stations: {} };
let inStations = false;
let cur = null;
let item = null;
for (const line of readFileSync(nearbySrc, "utf8").split(/\r?\n/)) {
  if (!line.trim() || line.startsWith("#")) continue;
  let m;
  if ((m = /^approved: (true|false)$/.exec(line))) nearby.approved = m[1] === "true";
  else if (/^stations:\s*$/.test(line)) inStations = true;
  else if (/^\S/.test(line)) inStations = false;
  else if (inStations && (m = /^ {2}(K[A-Z0-9]{3}):\s*(\[\])?$/.exec(line))) {
    cur = m[1];
    nearby.stations[cur] = [];
  } else if (inStations && cur && (m = /^ {2}- id: (\S+)$/.exec(line))) {
    item = { id: unq(m[1]) };
    nearby.stations[cur].push(item);
  } else if (inStations && item && (m = /^ {4}(\w+): (.*)$/.exec(line))) {
    item[m[1]] = unq(m[2]);
  } else if (inStations)
    throw new Error(`gen-stations: unexpected line in data/nearby.yaml: ${line}`);
}
for (const [sid, rows] of Object.entries(nearby.stations)) {
  if (!settleIds.has(sid))
    throw new Error(`gen-stations: ${sid} in nearby.yaml is not a settlement station`);
  nearby.stations[sid] = rows.map((r) => {
    const km = Number(r.distance_km);
    const brg = Number(r.bearing_deg) % 360;
    const lat = Number(r.lat);
    const lon = Number(r.lon);
    if (!r.id || !r.name || ![km, brg, lat, lon].every(Number.isFinite)) {
      throw new Error(`gen-stations: incomplete neighbour ${JSON.stringify(r)} for ${sid}`);
    }
    return {
      id: r.id,
      name: r.name,
      km,
      bearing: brg,
      lat,
      lon,
      compass: COMPASS[Math.floor((brg + 11.25) / 22.5) % 16],
      settlement: settleIds.has(r.id),
      fiveMinute: r.five_minute === "true",
    };
  });
}
writeFileSync(nearbyOut, JSON.stringify({ source: "data/nearby.yaml", ...nearby }, null, 2) + "\n");
const nCount = Object.values(nearby.stations).reduce((a, r) => a + r.length, 0);
console.log(
  `gen-stations: ${nCount} neighbours (${nearby.approved ? "approved" : "not approved yet"}) → src/generated/nearby.json`,
);

// v3 Phase 12 D: the venue mapping (written by tools/write_venues.py) for the station venue view.
const venuesOut = resolve(here, "../src/generated/venues.json");
const venues = JSON.parse(readFileSync(resolve(here, "../../../data/venues.json"), "utf8"));
writeFileSync(venuesOut, JSON.stringify({ source: "data/venues.json", ...venues }, null, 2) + "\n");
console.log(`gen-stations: ${venues.cities.length} cities' venues → src/generated/venues.json`);
