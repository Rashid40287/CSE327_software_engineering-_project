import { useEffect, useState } from "react";
import { CheckCircle2, Plus } from "lucide-react";
import { api } from "../../api";
import ClosureList from "../../components/ClosureList";
import { Notice, PageHeader, Spinner, fmtDate, useDocumentTitle } from "../../components/ui";

/** UC-19 Create Obstacle or Closure, UC-22 Resolve Obstacle */
export default function AdminClosures() {
  useDocumentTitle("Manage closures");
  const [data, setData] = useState(null), [targets, setTargets] = useState({ lifts: [], paths: [] });
  const [f, setF] = useState({ kind: "lift", id: "", obstacle_type: "lift_out_of_order", description: "", end_time: "", end_time_kind: "estimated" });
  const [msg, setMsg] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const load = () => api.adminObstacles().then(setData).catch((e) => setError(e.message));
  useEffect(() => { load(); api.reportTargets().then(setTargets); }, []);

  const create = async (e) => {
    e.preventDefault(); setError(""); setMsg(""); setBusy(true);
    try {
      await api.createObstacle({ [f.kind === "lift" ? "lift_id" : "path_id"]: Number(f.id), obstacle_type: f.obstacle_type,
        description: f.description, end_time: f.end_time || null, end_time_kind: f.end_time_kind });
      setMsg("Closure created. Routes avoid it from now on."); setF({ ...f, id: "", description: "", end_time: "" }); await load();
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  const resolve = async (c) => {
    setError(""); setMsg("");
    try { await api.resolveObstacle(c.id); setMsg(`Resolved: ${c.target_label}. It reopens unless another closure still applies.`); await load(); }
    catch (err) { setError(err.message); }
  };
  const options = f.kind === "lift" ? targets.lifts : targets.paths;
  const groups = options.reduce((g, o) => ((g[o.layer_name] = g[o.layer_name] || []).push(o), g), {});

  return (
    <>
      <PageHeader title="Manage closures" sub="Close a lift or path for routing, and reopen it when it's fixed." />
      <div className="mb-4 space-y-2"><Notice kind="ok">{msg}</Notice><Notice>{error}</Notice></div>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_420px]">
        <div className="space-y-6">
          <section className="card p-5"><h2 className="section-title mb-1">In force now</h2>
            {data ? <ClosureList closures={data.active} action={(c) => <button className="btn-ghost btn-sm" onClick={() => resolve(c)}><CheckCircle2 size={16} />Resolve</button>} /> : <Spinner />}
          </section>
          <section className="card p-5"><h2 className="section-title mb-2">Recently resolved</h2>
            {data?.resolved.length ? <ul className="divide-y divide-slate-100">{data.resolved.map((c) => (
              <li key={c.id} className="py-3"><p className="font-bold">{c.type_label} <span className="font-normal text-slate-600">· {c.target_label}</span></p>
                <p className="text-sm text-slate-500">Resolved {c.resolved_at ? fmtDate(c.resolved_at) : ""}{c.resolved_by && ` by ${c.resolved_by.full_name}`}</p></li>))}</ul>
              : <p className="text-slate-500">Nothing resolved yet.</p>}
          </section>
        </div>
        <form className="card h-fit space-y-4 p-5" onSubmit={create}>
          <h2 className="section-title">New closure</h2>
          <fieldset><legend className="label">What is closed?</legend>
            <div className="flex flex-wrap gap-2">{[["lift", "A lift"], ["path", "A door, ramp or path"]].map(([k, t]) => (
              <label key={k} className={`flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2 ring-1 ${f.kind === k ? "bg-navy-50 ring-navy-300" : "ring-slate-200"}`}>
                <input type="radio" name="ck" className="accent-navy-700" checked={f.kind === k} onChange={() => setF({ ...f, kind: k, id: "", obstacle_type: k === "lift" ? "lift_out_of_order" : "corridor_closed" })} />{t}</label>))}</div></fieldset>
          <div><label htmlFor="ct" className="label">{f.kind === "lift" ? "Lift" : "Door, ramp or path"}</label>
            <select id="ct" required className="input" value={f.id} onChange={(e) => setF({ ...f, id: e.target.value })}>
              <option value="">Choose…</option>
              {Object.entries(groups).map(([g, items]) => <optgroup key={g} label={g}>{items.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}</optgroup>)}
            </select></div>
          <div><label htmlFor="cty" className="label">Reason</label>
            <select id="cty" className="input" value={f.obstacle_type} onChange={(e) => setF({ ...f, obstacle_type: e.target.value })}>
              {(data?.types || []).map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}</select></div>
          <div><label htmlFor="cd" className="label">Note for students (optional)</label>
            <textarea id="cd" rows={3} className="input py-2.5" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} placeholder="e.g. Engineer booked for Thursday." /></div>
          <div><label htmlFor="ce" className="label">Expected to reopen (optional)</label>
            <input id="ce" type="datetime-local" className="input" value={f.end_time} onChange={(e) => setF({ ...f, end_time: e.target.value })} />
            <label className="mt-2 flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-navy-700" checked={f.end_time_kind === "confirmed"}
              onChange={(e) => setF({ ...f, end_time_kind: e.target.checked ? "confirmed" : "estimated" })} />This time is confirmed (reopen automatically)</label>
            <p className="hint">An estimated time never reopens the path by itself.</p></div>
          <button className="btn-primary w-full" disabled={busy || !f.id}><Plus size={18} />Create closure</button>
        </form>
      </div>
    </>
  );
}
