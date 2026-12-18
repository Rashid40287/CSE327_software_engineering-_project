import { useEffect, useState } from "react";
import { Check, ClipboardList, GitMerge, X } from "lucide-react";
import { api } from "../../api";
import { Avatar, Empty, Notice, PageHeader, Spinner, fmtDate, useDocumentTitle } from "../../components/ui";

const FILTERS = [["pending", "Waiting"], ["verified", "Confirmed"], ["rejected", "Rejected"], ["", "All"]];
const STATUS = { pending: ["Waiting", "bg-gold-100 text-gold-600"], verified: ["Confirmed", "bg-green-100 text-go"], rejected: ["Rejected", "bg-slate-100 text-slate-600"] };

/** UC-20 Verify and UC-21 Reject Obstacle Report */
export default function AdminReports() {
  useDocumentTitle("Reports");
  const [filter, setFilter] = useState("pending");
  const [items, setItems] = useState(null), [msg, setMsg] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(null);
  const load = (f = filter) => api.adminReports(f).then(setItems).catch((e) => setError(e.message));
  useEffect(() => { setItems(null); load(filter); }, [filter]); // eslint-disable-line react-hooks/exhaustive-deps

  const act = async (r, action, merge = true) => {
    setBusy(r.id); setError(""); setMsg("");
    try {
      await api.reviewReport(r.id, action, merge);
      setMsg(action === "reject" ? "Report rejected. Routes are unchanged." : merge && r.existing_closure ? "Report merged into the existing closure." : "Report confirmed. A closure was created and routes now avoid it.");
      await load();
    } catch (e) { setError(e.message); } finally { setBusy(null); }
  };

  return (
    <>
      <PageHeader title="Obstacle reports" sub="Confirm a report to close that path or lift for routing, or reject it. Every decision goes through the same rules as the API." />
      <div className="mb-5 flex flex-wrap gap-1.5" role="tablist" aria-label="Filter reports">
        {FILTERS.map(([k, t]) => <button key={k || "all"} role="tab" aria-selected={filter === k} onClick={() => setFilter(k)}
          className={`min-h-[40px] rounded-xl px-4 font-bold ${filter === k ? "bg-navy-700 text-white" : "bg-white ring-1 ring-slate-300 hover:bg-slate-50"}`}>{t}</button>)}
      </div>
      <div className="mb-4 space-y-2"><Notice kind="ok">{msg}</Notice><Notice>{error}</Notice></div>
      {!items ? <Spinner /> : items.length === 0 ? <div className="card p-6"><Empty icon={ClipboardList} title="No reports here">New reports from students appear in “Waiting”.</Empty></div> : (
        <ul className="grid gap-4 lg:grid-cols-2">
          {items.map((r) => (
            <li key={r.id} className="card flex flex-col p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3"><Avatar user={{ full_name: r.reporter.full_name }} size={40} />
                  <div className="leading-tight"><p className="font-bold">{r.reporter.full_name}</p><p className="text-sm text-slate-500">{r.reporter.email}</p></div></div>
                <span className={`chip ${STATUS[r.status][1]}`}>{STATUS[r.status][0]}</span>
              </div>
              <p className="mt-4 text-sm font-bold text-slate-500">{r.target_kind === "lift" ? "Lift" : "Path"}</p>
              <p className="font-bold">{r.target_label}</p>
              <p className="mt-1 text-slate-700">{r.description}</p>
              <p className="mt-2 text-sm text-slate-400">Reported {fmtDate(r.created_at)}{r.reviewed_by && ` · reviewed by ${r.reviewed_by.full_name}`}</p>
              {r.status === "pending" && (
                <>
                  {r.existing_closure && <p className="mt-3 rounded-xl bg-navy-50 p-3 text-sm text-navy-900">A closure is already in force here: <strong>{r.existing_closure.type_label}</strong>. Merging links this report to it.</p>}
                  <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-4">
                    {r.existing_closure
                      ? <button className="btn-primary btn-sm" disabled={busy === r.id} onClick={() => act(r, "verify", true)}><GitMerge size={16} />Confirm and merge</button>
                      : <button className="btn-primary btn-sm" disabled={busy === r.id} onClick={() => act(r, "verify", false)}><Check size={16} />Confirm and close</button>}
                    {r.existing_closure && <button className="btn-ghost btn-sm" disabled={busy === r.id} onClick={() => act(r, "verify", false)}>Confirm as new closure</button>}
                    <button className="btn-danger btn-sm" disabled={busy === r.id} onClick={() => act(r, "reject")}><X size={16} />Reject</button>
                  </div>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
