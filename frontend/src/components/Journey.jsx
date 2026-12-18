import { useEffect, useRef } from "react";
import { AlertTriangle, Clock, Footprints, Layers, RefreshCw, XCircle } from "lucide-react";
import ClosureList from "./ClosureList";
import StepIcon from "./StepIcon";

const MODE = {
  shortest: { name: "Shortest route", note: "May include stairs." },
  step_free: { name: "Step-free route", note: "Avoids all modeled stairs and step barriers." },
  verified_wheelchair: { name: "Verified wheelchair route", note: "Only surveyed paths at least 900 mm wide." },
};
const minutes = (m) => Math.max(1, Math.round(m / 60)); // about 1 m/s

/** UC-05 View Route Floor by Floor and UC-07 No-route message. */
export default function Journey({ result, activePart, onSelectPart, onRecalculate, busy }) {
  const headingRef = useRef(null);
  useEffect(() => { headingRef.current?.focus(); }, [result]);

  if (!result.found) {
    return (
      <section className="card overflow-hidden" aria-labelledby="noroute-h">
        <div className="flex items-start gap-3 bg-red-50 p-5">
          <XCircle className="mt-0.5 shrink-0 text-stop" />
          <div>
            <h2 id="noroute-h" ref={headingRef} tabIndex={-1} className="text-xl font-bold text-ink">No route for these needs</h2>
            <p role="alert" className="mt-1 text-slate-700">{result.message}</p>
          </div>
        </div>
        <div className="p-5">
          <p className="text-slate-600">Untick one need or choose another destination. A verified wheelchair route needs paths surveyed on site, and parts of the campus aren't surveyed yet.</p>
          <h3 className="mb-1 mt-5 font-bold">Closures in force now</h3>
          <ClosureList closures={result.closures} />
          <button className="btn-ghost mt-4" onClick={onRecalculate} disabled={busy}><RefreshCw size={18} />Check again</button>
        </div>
      </section>
    );
  }

  const mode = MODE[result.mode] || { name: result.mode, note: "" };
  return (
    <section className="card p-5" aria-labelledby="journey-h">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="chip bg-navy-50 text-navy-700">{mode.name}</p>
          <h2 id="journey-h" ref={headingRef} tabIndex={-1} className="mt-2 text-2xl font-bold">{result.total_distance_m == null ? "Route found" : `${Math.round(result.total_distance_m)} m`}</h2>
        </div>
        <button className="btn-ghost btn-sm" onClick={onRecalculate} disabled={busy}><RefreshCw size={16} />Recalculate</button>
      </div>
      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-slate-600">
        {result.total_distance_m != null ? <span className="inline-flex items-center gap-1.5"><Clock size={16} />about {minutes(result.total_distance_m)} min</span> : <span>Distance/time not yet surveyed</span>}
        <span className="inline-flex items-center gap-1.5"><Layers size={16} />{result.segments.length} {result.segments.length === 1 ? "map" : "maps"}</span>
        <span className="inline-flex items-center gap-1.5"><Footprints size={16} />{mode.note}</span>
      </div>
      {result.unverified_paths > 0 && (
        <p className="mt-4 flex gap-2.5 rounded-xl bg-gold-50 p-3 text-sm text-slate-800 ring-1 ring-gold-200" role="note">
          <AlertTriangle size={18} className="mt-0.5 shrink-0 text-gold-600" />
          <span><strong>Not fully surveyed.</strong> {result.unverified_paths} part{result.unverified_paths === 1 ? "" : "s"} of this route {result.unverified_paths === 1 ? "hasn't" : "haven't"} been checked on site yet. Allow extra time.</span>
        </p>
      )}

      <ol className="relative mt-5 space-y-4 before:absolute before:bottom-6 before:left-[15px] before:top-5 before:w-2 before:rounded-full before:bg-gold-400 before:ring-2 before:ring-ink" aria-label="Directions, map by map">
        {result.segments.map((seg, i) => {
          const active = i === activePart;
          return (
            <li key={i} className="relative pl-12">
              <span className={`absolute left-[7px] top-3 h-6 w-6 rounded-full border-4 border-ink ${active ? "bg-gold-400" : "bg-white"}`} aria-hidden="true" />
              <button onClick={() => onSelectPart(i)} aria-pressed={active}
                      className={`flex w-full items-center justify-between gap-3 rounded-xl border-2 border-ink px-3.5 py-2.5 text-left font-bold ${active ? "bg-ink text-white" : "bg-white hover:bg-slate-50"}`}>
                <span>{seg.layer.name}</span><span className="text-sm font-normal opacity-80">Map {i + 1} of {result.segments.length}</span>
              </button>
              <ol className="mt-2 space-y-1.5">
                {seg.steps.map((s, j) => (
                  <li key={j} className={`flex gap-2.5 ${s.path_type === "arrive" ? "font-bold text-go" : "text-slate-700"}`}>
                    <span className={s.path_type === "lift" || s.path_type === "ramp" ? "text-navy-600" : s.path_type === "stairs" ? "text-stop" : s.path_type === "arrive" ? "text-go" : "text-slate-400"}><StepIcon type={s.path_type} /></span>
                    <span>{s.instruction}</span>
                  </li>
                ))}
              </ol>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
