import { useEffect, useMemo, useRef, useState } from "react";
import { Minus, Plus, Maximize } from "lucide-react";

/**
 * Draws one map layer (campus overview or one floor).
 * - The layer's SVG floor plan is the background; node x/y use the same drawing grid.
 * - routeLines: one or more lists of points for the part(s) of the route on this layer.
 * - Places you can choose (rooms, entrances) are keyboard-focusable buttons.
 */
export default function MapViewer({ layer, routeLines = [], startId, endId, onPickNode, pickVerb }) {
  const [zoom, setZoom] = useState(1);
  const viewport = useRef(null);
  useEffect(() => { setZoom(1); if (viewport.current) viewport.current.scrollTo(0, 0); }, [layer?.id]);
  const viewBox = useMemo(() => {
    if (!layer) return "0 0 1000 600";
    if (layer.svg_url && layer.canvas) return `0 0 ${layer.canvas.width} ${layer.canvas.height}`;
    const pts = layer.nodes;
    if (!pts.length) return "0 0 1000 600";
    const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y), pad = 60;
    const minX = Math.min(...xs) - pad, minY = Math.min(...ys) - pad;
    return `${minX} ${minY} ${Math.max(...xs) - minX + pad} ${Math.max(...ys) - minY + pad}`;
  }, [layer]);

  const nodesById = useMemo(() => Object.fromEntries((layer?.nodes || []).map((n) => [n.id, n])), [layer]);

  if (!layer) return <div className="grid aspect-[5/3] place-items-center rounded-xl bg-slate-100 text-slate-500">Loading map…</div>;

  const [vx, vy, vw, vh] = viewBox.split(" ").map(Number);
  const closed = layer.paths.filter((p) => p.blocked && p.same_layer);
  // A closed lift or stair runs between floors: mark its stop on this floor instead.
  const closedStops = [...new Set(layer.paths.filter((p) => p.blocked && !p.same_layer)
    .map((p) => (nodesById[p.from_node_id] ? p.from_node_id : p.to_node_id)))].map((id) => nodesById[id]).filter(Boolean);
  const start = nodesById[startId], end = nodesById[endId];
  const onRoute = routeLines.length > 0;

  return (
    <div className="rounded-xl ring-1 ring-slate-200 bg-slate-100">
      <div className="flex flex-wrap items-center gap-2 p-2 bg-white rounded-t-xl border-b border-slate-200" aria-label="Map zoom controls">
        <button type="button" className="btn-ghost btn-sm" disabled={zoom <= 1} onClick={() => setZoom(z => Math.max(1, z - .5))} aria-label="Zoom out"><Minus size={16}/></button>
        <button type="button" className="btn-ghost btn-sm" disabled={zoom >= 4} onClick={() => setZoom(z => Math.min(4, z + .5))} aria-label="Zoom in"><Plus size={16}/></button>
        <button type="button" className="btn-ghost btn-sm" onClick={() => {setZoom(1); viewport.current?.scrollTo(0,0);}}><Maximize size={15}/> Fit</button>
        <span className="text-sm text-slate-600">{Math.round(zoom * 100)}% · Scroll to pan</span>
      </div>
      <div ref={viewport} className="overflow-auto max-h-[75vh] rounded-b-xl" tabIndex={0} aria-label="Scrollable floor plan">
        <div style={{width: `${zoom * 100}%`, minWidth: "100%"}}>

      <svg className="block w-full h-auto" viewBox={viewBox} role="group" aria-label={`Map of ${layer.name}`} preserveAspectRatio="xMidYMid meet">
        {layer.svg_url
          ? <image href={layer.svg_url} x={vx} y={vy} width={vw} height={vh} />
          : <rect x={vx} y={vy} width={vw} height={vh} fill="#EEF1F4" />}

        {closed.map((p) => {
          const a = nodesById[p.from_node_id], b = nodesById[p.to_node_id];
          return a && b && (
            <g key={p.id}>
              <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="var(--closed)" strokeWidth="7"
                    strokeDasharray="10 7" strokeLinecap="round" />
              <title>Closed</title>
            </g>
          );
        })}

        {closedStops.map((n) => (
          <g key={`x${n.id}`} role="img" aria-label={`${n.name} is closed`}>
            <circle cx={n.x} cy={n.y - 34} r="15" fill="var(--closed)" stroke="#fff" strokeWidth="3" />
            <path d={`M${n.x - 6} ${n.y - 40} l12 12 M${n.x + 6} ${n.y - 40} l-12 12`} stroke="#fff" strokeWidth="3.5" strokeLinecap="round" />
            <title>{`${n.name}: closed`}</title>
          </g>
        ))}

        {routeLines.map(({ points: pts, next }, i) => {
          const d = pts.map((p) => `${p.x},${p.y}`).join(" ");
          const last = pts[pts.length - 1];
          const tag = next && `Continue on ${next}`;
          const w = tag ? tag.length * 8.6 + 24 : 0;
          const tx = last ? Math.min(Math.max(last.x - w / 2, vx + 6), vx + vw - w - 6) : 0;
          return (
            <g key={i} className="route-line">
              <polyline points={d} fill="none" stroke="var(--ink)" strokeWidth="9" strokeLinecap="round" strokeLinejoin="round" />
              <polyline points={d} fill="none" stroke="var(--route)" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
              {tag && (
                <g className="exit-tag">
                  <rect x={tx} y={last.y + 16} width={w} height="30" rx="6" />
                  <text x={tx + w / 2} y={last.y + 37} textAnchor="middle">{tag}</text>
                </g>
              )}
            </g>
          );
        })}

        {layer.nodes.filter((n) => n.is_searchable && n.id !== startId && n.id !== endId).map((n) => {
          const interactive = Boolean(onPickNode);
          return (
            <g key={n.id} className={`place${interactive ? " interactive" : ""}${onRoute ? " dim" : ""}`}
               {...(interactive ? {
                 role: "button", tabIndex: 0, "aria-label": `${pickVerb ? pickVerb + ": " : ""}${n.name}`,
                 onClick: () => onPickNode(n),
                 onKeyDown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onPickNode(n); } },
               } : { "aria-hidden": "true" })}>
              <circle cx={n.x} cy={n.y} r="13" fill="transparent" />
              <circle className="place-dot" cx={n.x} cy={n.y} r="4.5" />
              <title>{n.name}</title>
            </g>
          );
        })}

        {[[start, "Start", "var(--go)"], [end, "Destination", "var(--closed)"]].map(([n, label, color]) => n && (
          <g key={label} className="pin" aria-label={`${label}: ${n.name}`} role="img">
            <path d={`M${n.x} ${n.y} l-13 -22 a15 15 0 1 1 26 0 z`} fill={color} stroke="#fff" strokeWidth="3" />
            <circle cx={n.x} cy={n.y - 30} r="6" fill="#fff" />
            <title>{`${label}: ${n.name}`}</title>
          </g>
        ))}
      </svg>
        </div>
      </div>
    </div>
  );
}
