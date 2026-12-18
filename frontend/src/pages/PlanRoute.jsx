import { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowUpDown, Bookmark, Box, Navigation, Star } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import Journey from "../components/Journey";
import LocationSearch from "../components/LocationSearch";
import MapViewer from "../components/MapViewer";
import { Notice, PageHeader, useDocumentTitle } from "../components/ui";

const NO_NEEDS = { avoid_stairs: false, avoid_steep_ramps: false, requires_wheelchair_access: false };
const NEEDS = [
  ["avoid_stairs", "Step-free", "Avoids modeled stairs and step barriers. Survey pending."],
  ["avoid_steep_ramps", "Avoid steep ramps", "Leaves out ramps steeper than 8.33% (1:12)."],
  ["requires_wheelchair_access", "Verified wheelchair route", "Only surveyed paths at least 900 mm wide."],
];
const groupOf = (l) => (["nsu-v7", "nsu-v7-r9", "nsu-v7-r9-aligned"].includes(l.map_version) || l.layer_type === "campus" ? "Campus" : l.building_code);

function endpointFromResult(result, which) {
  if (result[which]) return result[which];
  const segs = result.segments || [];
  const seg = which === "start" ? segs[0] : segs[segs.length - 1];
  const p = which === "start" ? seg?.points[0] : seg?.points.slice(-1)[0];
  return p ? { id: p.node_id, name: p.name, layer_name: seg.layer.name } : null;
}

export default function PlanRoute() {
  useDocumentTitle("Plan a route");
  const { user } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [start, setStart] = useState(null);
  const [end, setEnd] = useState(null);
  const [needs, setNeeds] = useState(NO_NEEDS);
  const [fromProfile, setFromProfile] = useState(false);
  const [favourites, setFavourites] = useState([]);
  const [result, setResult] = useState(null);
  const [activePart, setActivePart] = useState(0);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [layers, setLayers] = useState([]);
  const [layerId, setLayerId] = useState(null);
  const [layer, setLayer] = useState(null);
  const [pickTarget, setPickTarget] = useState("start");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    if (!user) { setNeeds(NO_NEEDS); setFavourites([]); setFromProfile(false); return; }
    api.profile().then((p) => { setNeeds(p); setFromProfile(Object.values(p).some(Boolean)); }).catch(() => {});
    api.favourites().then(setFavourites).catch(() => {});
  }, [user]);
  useEffect(() => { api.layers().then((ls) => { setLayers(ls); if (ls.length) setLayerId((c) => c ?? ls[0].id); }).catch((e) => setError(e.message)); }, []);
  useEffect(() => {
    if (!layerId) return;
    let cancelled = false;
    setLayer((prev) => prev?.id === layerId ? prev : null);
    api.layer(layerId).then((l) => { if (!cancelled) setLayer(l); }).catch((e) => { if (!cancelled) setError(e.message); });
    return () => { cancelled = true; };
  }, [layerId, refresh]);

  const showResult = (r) => { setResult(r); setActivePart(0); setRefresh((n) => n + 1); if (r.found && r.segments.length) setLayerId(r.segments[0].layer.id); };

  // Opening a saved route recalculates it now (UC-13 includes UC-04); places can also arrive from Home.
  useEffect(() => {
    const st = location.state; if (!st) return;
    if (st.savedRouteId) {
      setBusy(true);
      api.openSavedRoute(st.savedRouteId)
        .then((r) => { showResult(r); setNeeds(r.needs); setStart(endpointFromResult(r, "start")); setEnd(endpointFromResult(r, "end")); })
        .catch((e) => setError(e.message)).finally(() => setBusy(false));
    }
    if (st.destination) { setEnd(st.destination); if (st.destination.layer_id) setLayerId(st.destination.layer_id); }
    navigate(".", { replace: true, state: null });
  }, [location.state, navigate]); // eslint-disable-line react-hooks/exhaustive-deps

  const selectPart = (i) => { setActivePart(i); setLayerId(result.segments[i].layer.id); };
  const selectLayer = (id) => {
    setLayerId(id);
    if (result?.found) { const i = result.segments.findIndex((s) => s.layer.id === id); if (i >= 0) setActivePart(i); }
  };
  const setNeed = (key) => (e) => {
    const next = { ...needs, [key]: e.target.checked };
    if (key === "requires_wheelchair_access" && e.target.checked) next.avoid_stairs = true;
    setNeeds(next); setResult(null);
  };
  const calculate = async (e) => {
    e?.preventDefault(); setError(""); setNotice("");
    if (!start || !end) { setError("Choose a start and a destination first."); return; }
    if (start.id === end.id) { setError("Start and destination are the same place."); return; }
    setBusy(true);
    try { showResult(await api.route({ start_node_id: start.id, end_node_id: end.id, ...needs })); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  const pickFromMap = (node) => {
    const chosen = { id: node.id, name: node.name, layer_name: node.layer_name };
    if (pickTarget === "start") { setStart(chosen); setPickTarget("end"); setNotice(`Start set to ${node.name}.`); }
    else { setEnd(chosen); setNotice(`Destination set to ${node.name}.`); }
    setResult(null);
  };
  const swap = () => { setStart(end); setEnd(start); setResult(null); };
  const saveRoute = async () => {
    try { await api.saveRoute({ start_node_id: start.id, end_node_id: end.id, label: `${start.name} to ${end.name}` }); setNotice("Route saved to My account. It's recalculated each time you open it."); }
    catch (err) { setError(err.message); }
  };
  const addFavourite = async (node) => {
    try { await api.addFavourite(node.id, node.name); setFavourites(await api.favourites()); setNotice(`${node.name} added to favourites.`); }
    catch (err) { setError(err.message); }
  };
  const isFav = (n) => favourites.some((f) => f.node.id === n?.id);

  const groups = useMemo(() => {
    const out = [];
    for (const l of layers) { const name = groupOf(l); let g = out.find((x) => x.name === name); if (!g) out.push((g = { name, layers: [] })); g.layers.push(l); }
    out.forEach((g) => g.layers.sort((a, b) => (a.level_number ?? 0) - (b.level_number ?? 0)));
    return out;
  }, [layers]);
  const currentGroup = layer ? groups.find((g) => g.name === groupOf(layer)) : null;
  const unified = layers.some((l) => ["nsu-v7", "nsu-v7-r9", "nsu-v7-r9-aligned"].includes(l.map_version));
  const routeLayerIds = useMemo(() => new Set(result?.found ? result.segments.map((s) => s.layer.id) : []), [result]);
  const routeLines = result?.found
    ? result.segments.map((s, i) => ({ layerId: s.layer.id, points: s.points, next: result.segments[i + 1]?.layer.name }))
        .filter((s) => s.layerId === layerId && s.points.length > 1) : [];
  const tab = (on) => `relative min-h-[40px] rounded-lg px-3 text-sm font-bold ${on ? "bg-ink text-white" : "bg-white text-ink ring-1 ring-slate-300 hover:bg-slate-50"}`;

  return (
    <>
      <PageHeader title="Plan an accessible route" sub="Choose where you are and where you're going. Search, or select a place on the map.">
        <Link to="/campus-3d" className="btn-ghost"><Box size={18} />Open 3D campus</Link>
      </PageHeader>
      <div className="grid gap-6 xl:grid-cols-[minmax(340px,440px)_minmax(0,1fr)] xl:items-start">
          <form onSubmit={calculate} className="card space-y-5 p-5 xl:col-start-1 xl:row-start-1" noValidate>
            <div className="relative space-y-4 pr-12">
              <LocationSearch label="Start" value={start} onSelect={(n) => { setStart(n); if (n?.layer_id) setLayerId(n.layer_id); setResult(null); }} favourites={favourites} tone="start" />
              <LocationSearch label="Destination" value={end} onSelect={(n) => { setEnd(n); if (n?.layer_id) setLayerId(n.layer_id); setResult(null); }} favourites={favourites} tone="end" />
              <button type="button" onClick={swap} disabled={!start && !end} aria-label="Swap start and destination"
                      className="absolute right-0 top-1/2 grid h-10 w-10 -translate-y-1/2 place-items-center rounded-full bg-white ring-1 ring-slate-300 hover:bg-slate-50 disabled:opacity-40"><ArrowUpDown size={18} /></button>
            </div>
            {user && (start || end) && (
              <div className="-mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
                {[start, end].filter((n) => n && !isFav(n)).map((n) => (
                  <button key={n.id} type="button" onClick={() => addFavourite(n)} className="inline-flex items-center gap-1 font-bold text-navy-600 hover:underline"><Star size={14} />Save {n.name}</button>
                ))}
              </div>
            )}
            <fieldset>
              <legend className="label">My needs</legend>
              {fromProfile && <p className="mb-2 text-sm text-slate-500">Ticked from your profile. Changes here apply to this search only.</p>}
              <div className="space-y-2">
                {NEEDS.map(([key, title, hint]) => (
                  <label key={key} className={`flex cursor-pointer items-start gap-3 rounded-xl p-3 ring-1 transition-colors ${needs[key] ? "bg-navy-50 ring-navy-300" : "ring-slate-200 hover:bg-slate-50"}`}>
                    <input type="checkbox" checked={needs[key]} onChange={setNeed(key)} disabled={key === "avoid_stairs" && needs.requires_wheelchair_access}
                           className="mt-0.5 h-5 w-5 shrink-0 accent-navy-700" />
                    <span className="leading-snug"><span className="block font-bold">{title}</span><span className="text-sm text-slate-600">{hint}</span></span>
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="flex flex-wrap gap-3">
              <button type="submit" className="btn-primary flex-1" disabled={busy}><Navigation size={18} />{busy ? "Finding route…" : "Find route"}</button>
              {user && start && end && <button type="button" className="btn-ghost" onClick={saveRoute}><Bookmark size={18} />Save</button>}
            </div>
            <Notice>{error}</Notice>
            <p aria-live="polite" className="text-sm font-bold text-go empty:hidden">{notice}</p>
          </form>

        <section className="card h-fit p-4 xl:sticky xl:top-24 xl:col-start-2 xl:row-span-2 xl:row-start-1" aria-labelledby="map-h">
          <h2 id="map-h" className="sr-only">Map</h2>
          <h3 className="section-title mb-2">Campus floor plans</h3>
          <p className="mb-3 text-sm text-slate-600">Open 3D campus to explore the building. Directions appear on the floor plans below.</p>
          <div className="flex flex-wrap items-center gap-2">
            {!unified && <div className="flex flex-wrap gap-1.5" role="group" aria-label="Choose a building">
              {groups.map((g) => {
                const on = layer && groupOf(layer) === g.name;
                return (
                  <button key={g.name} className={tab(on)} aria-pressed={Boolean(on)} onClick={() => selectLayer((g.layers.find((l) => l.id === layerId) || g.layers[0]).id)}>
                    {g.name}{g.layers.some((l) => routeLayerIds.has(l.id)) && <span className="ml-1.5 inline-block h-2.5 w-2.5 rounded-full bg-gold-400 ring-2 ring-ink" aria-label="(on your route)" />}
                  </button>
                );
              })}
            </div>}
            {unified && <div className="flex flex-wrap gap-2" role="group" aria-label="Choose floor">
              {layers.map((l) => <button key={l.id} type="button" className={tab(l.id === layerId)} aria-pressed={l.id === layerId} onClick={() => selectLayer(l.id)}>{l.name}{routeLayerIds.has(l.id) && <span className="ml-1.5 inline-block h-2.5 w-2.5 rounded-full bg-gold-400 ring-2 ring-ink" aria-label="on your route" />}</button>)}
            </div>}
            {!unified && currentGroup && currentGroup.name !== "Campus" && (
              <div className="flex flex-wrap items-center gap-1.5 border-l border-slate-200 pl-2" role="group" aria-label={`${currentGroup.name} level`}>
                <span className="text-sm text-slate-500">Level</span>
                {currentGroup.layers.map((l) => (
                  <button key={l.id} className={`${tab(l.id === layerId)} min-w-[40px] px-2`} aria-pressed={l.id === layerId} onClick={() => selectLayer(l.id)}
                          aria-label={`Level ${l.level_number}${routeLayerIds.has(l.id) ? ", on your route" : ""}`}>
                    {l.level_number}{routeLayerIds.has(l.id) && <span className="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full bg-gold-400 ring-2 ring-ink" aria-hidden="true" />}
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className="my-3 flex flex-wrap items-center justify-between gap-2">
            <p className="font-bold">{layer?.name}{layer?.level_number === 2 && layer?.map_version === "nsu-v7-r9-aligned" && <span className="ml-2 text-xs font-semibold text-slate-600">Aligned map</span>}</p>
            <div className="flex items-center gap-1.5" role="group" aria-label="Selecting a place on the map sets the">
              <span className="text-sm text-slate-500">Map sets</span>
              {[["start", "Start", "bg-go"], ["end", "Destination", "bg-stop"]].map(([k, t, c]) => (
                <button key={k} onClick={() => setPickTarget(k)} aria-pressed={pickTarget === k}
                        className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-full px-3 text-sm font-bold ${pickTarget === k ? "bg-white ring-2 ring-ink" : "ring-1 ring-slate-300"}`}>
                  <span className={`h-2.5 w-2.5 rounded-full ${c}`} />{t}</button>
              ))}
            </div>
          </div>
          <MapViewer layer={layer} routeLines={routeLines} startId={start?.id} endId={end?.id} onPickNode={pickFromMap}
                     pickVerb={pickTarget === "start" ? "Set start" : "Set destination"} />
          <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-600" aria-label="Map key">
            <li className="flex items-center gap-2"><span className="h-3 w-3 rounded-full bg-go" />Start</li>
            <li className="flex items-center gap-2"><span className="h-3 w-3 rounded-full bg-stop" />Destination</li>
            <li className="flex items-center gap-2"><span className="h-2 w-6 rounded-full bg-gold-400 ring-2 ring-ink" />Your route</li>
            <li className="flex items-center gap-2"><span className="h-3.5 w-3.5 rounded-full border-[3px] border-navy-600 bg-white" />Place you can select</li>
            <li className="flex items-center gap-2"><span className="h-1.5 w-6 bg-[repeating-linear-gradient(90deg,#c8102e_0_6px,transparent_6px_10px)]" />Closed</li>
          </ul>
        </section>
          {result && <div className="xl:col-start-1 xl:row-start-2"><Journey result={result} activePart={activePart} onSelectPart={selectPart} onRecalculate={calculate} busy={busy} /></div>}
      </div>
    </>
  );
}
