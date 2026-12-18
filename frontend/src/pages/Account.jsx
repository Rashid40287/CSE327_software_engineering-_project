import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { Accessibility, Bookmark, Camera, ClipboardList, KeyRound, Lock, Navigation, Save, Send, Star, Trash2, User } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import { Avatar, Empty, Field, Notice, PageHeader, PasswordInput, passwordScore, fmtDate, useDocumentTitle } from "../components/ui";

const TABS = [["profile", "Profile", User], ["needs", "Mobility needs", Accessibility], ["places", "Saved places", Bookmark],
  ["reports", "Reports", ClipboardList], ["security", "Security", Lock]];
const STATUS = { pending: ["Waiting for staff", "bg-gold-100 text-gold-600"], verified: ["Confirmed by staff", "bg-green-100 text-go"], rejected: ["Not confirmed", "bg-slate-100 text-slate-600"] };

function ProfileTab({ flash }) {
  const { user, setUser } = useAuth();
  const [f, setF] = useState({ full_name: user.full_name || "", student_id: user.student_id || "" });
  const [errors, setErrors] = useState({}); const [busy, setBusy] = useState(false);
  const file = useRef(null);
  const save = async (fields, msg) => {
    setBusy(true); setErrors({});
    try { setUser(await api.updateMe(fields)); flash(msg); }
    catch (e) { setErrors({ full_name: e.field("full_name"), student_id: e.field("student_id"), avatar: e.field("avatar") || e.message }); }
    finally { setBusy(false); }
  };
  const pick = (e) => {
    const img = e.target.files?.[0]; e.target.value = "";
    if (!img) return;
    if (img.size > 2 * 1024 * 1024) { setErrors({ avatar: "Photo must be 2 MB or smaller." }); return; }
    save({ avatar: img }, "Profile photo updated.");
  };
  return (
    <div className="grid gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
      <div className="card flex flex-col items-center p-6 text-center">
        <Avatar user={user} size={112} />
        <p className="mt-3 text-lg font-bold">{user.full_name || user.email}</p>
        <p className="chip mt-1 bg-navy-50 text-navy-700">{user.is_staff ? "Administrator" : "Student"}</p>
        <input ref={file} type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" onChange={pick} id="avatar-input" />
        <div className="mt-4 flex flex-wrap justify-center gap-2">
          <button type="button" className="btn-ghost btn-sm" onClick={() => file.current.click()} disabled={busy}><Camera size={16} />{user.avatar_url ? "Change photo" : "Add photo"}</button>
          {user.avatar_url && <button type="button" className="btn-danger btn-sm" onClick={() => save({ avatar: "" }, "Photo removed.")} disabled={busy}>Remove</button>}
        </div>
        <p className="hint">PNG or JPG, up to 2 MB.</p>
        {errors.avatar && <p className="field-error">{errors.avatar}</p>}
      </div>
      <form className="card space-y-5 p-6" onSubmit={(e) => { e.preventDefault(); save(f, "Profile saved."); }}>
        <h2 className="section-title">Personal details</h2>
        <Field label="Full name" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} error={errors.full_name} autoComplete="name" />
        <Field label="Student ID" value={f.student_id} onChange={(e) => setF({ ...f, student_id: e.target.value })} error={errors.student_id} inputMode="numeric" />
        <Field label="NSU email" value={user.email} readOnly disabled hint="Your sign-in address. It can't be changed." />
        <p className="text-sm text-slate-500">Member since {new Date(user.date_joined).toLocaleDateString([], { dateStyle: "long" })}</p>
        <button className="btn-primary" disabled={busy}><Save size={18} />Save details</button>
      </form>
    </div>
  );
}

function NeedsTab({ flash }) {
  const [p, setP] = useState(null);
  useEffect(() => { api.profile().then(setP); }, []);
  if (!p) return null;
  const rows = [["avoid_stairs", "Step-free", "No stairs or steps."], ["avoid_steep_ramps", "Avoid steep ramps", "Leave out ramps steeper than 8.33%."],
    ["requires_wheelchair_access", "Verified wheelchair route", "Only surveyed paths at least 900 mm wide."]];
  return (
    <form className="card max-w-2xl space-y-4 p-6" onSubmit={async (e) => { e.preventDefault(); setP(await api.saveProfile(p)); flash("Mobility needs saved."); }}>
      <div><h2 className="section-title">Mobility needs</h2><p className="text-slate-600">Ticked for you on every search. AccessPath stores routing preferences only, never medical details.</p></div>
      {rows.map(([k, t, h]) => (
        <label key={k} className={`flex cursor-pointer items-start gap-3 rounded-xl p-3 ring-1 ${p[k] ? "bg-navy-50 ring-navy-300" : "ring-slate-200"}`}>
          <input type="checkbox" className="mt-0.5 h-5 w-5 accent-navy-700" checked={p[k]}
                 onChange={(e) => setP({ ...p, [k]: e.target.checked, ...(k === "requires_wheelchair_access" && e.target.checked ? { avoid_stairs: true } : {}) })} />
          <span><span className="block font-bold">{t}</span><span className="text-sm text-slate-600">{h}</span></span>
        </label>
      ))}
      <button className="btn-primary"><Save size={18} />Save needs</button>
    </form>
  );
}

function PlacesTab({ flash }) {
  const navigate = useNavigate();
  const [routes, setRoutes] = useState([]), [favs, setFavs] = useState([]);
  useEffect(() => { api.savedRoutes().then(setRoutes); api.favourites().then(setFavs); }, []);
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="card p-6"><h2 className="section-title mb-3">Saved routes</h2>
        {routes.length ? <ul className="divide-y divide-slate-100">{routes.map((r) => (
          <li key={r.id} className="flex items-center justify-between gap-3 py-3"><span className="font-bold">{r.label || `${r.start_name} to ${r.end_name}`}</span>
            <span className="flex gap-2"><button className="btn-ghost btn-sm" onClick={() => navigate("/plan", { state: { savedRouteId: r.id } })}><Navigation size={16} />Open</button>
              <button className="btn-danger btn-sm" aria-label={`Remove ${r.label}`} onClick={async () => { await api.removeSavedRoute(r.id); setRoutes(await api.savedRoutes()); flash("Route removed."); }}><Trash2 size={16} /></button></span></li>))}</ul>
          : <Empty icon={Bookmark} title="No saved routes yet">Plan a route, then choose Save. Saved routes are recalculated each time you open them.</Empty>}
      </section>
      <section className="card p-6"><h2 className="section-title mb-3">Favourite places</h2>
        {favs.length ? <ul className="divide-y divide-slate-100">{favs.map((f) => (
          <li key={f.id} className="flex items-center justify-between gap-3 py-3"><span><Star size={16} className="mr-1.5 inline fill-gold-400 text-gold-500" /><strong>{f.label || f.node.name}</strong> <span className="text-sm text-slate-500">{f.node.layer_name}</span></span>
            <button className="btn-danger btn-sm" aria-label={`Remove ${f.label || f.node.name}`} onClick={async () => { await api.removeFavourite(f.id); setFavs(await api.favourites()); flash("Favourite removed."); }}><Trash2 size={16} /></button></li>))}</ul>
          : <Empty icon={Star} title="No favourites yet">Use “Save” next to a place in the route planner.</Empty>}
      </section>
    </div>
  );
}

function ReportsTab({ flash }) {
  const [reports, setReports] = useState([]), [targets, setTargets] = useState({ lifts: [], paths: [] });
  const [r, setR] = useState({ kind: "lift", id: "", description: "" }), [error, setError] = useState("");
  useEffect(() => { api.reports().then(setReports); api.reportTargets().then(setTargets); }, []);
  const options = r.kind === "lift" ? targets.lifts : targets.paths;
  const groups = options.reduce((g, o) => ((g[o.layer_name] = g[o.layer_name] || []).push(o), g), {});
  const submit = async (e) => {
    e.preventDefault(); setError("");
    try { await api.submitReport({ description: r.description, [r.kind === "lift" ? "lift_id" : "path_id"]: Number(r.id) });
      setReports(await api.reports()); setR({ ...r, id: "", description: "" }); flash("Report sent. Routes change only after staff confirm it."); }
    catch (err) { setError(err.message); }
  };
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <form className="card space-y-4 p-6" onSubmit={submit}>
        <div><h2 className="section-title">Report an obstacle</h2><p className="text-slate-600">Staff check every report before routes change.</p></div>
        <Notice>{error}</Notice>
        <fieldset><legend className="label">What is affected?</legend>
          <div className="flex flex-wrap gap-2">{[["lift", "A lift"], ["path", "A door, ramp or path"]].map(([k, t]) => (
            <label key={k} className={`flex cursor-pointer items-center gap-2 rounded-xl px-3 py-2 ring-1 ${r.kind === k ? "bg-navy-50 ring-navy-300" : "ring-slate-200"}`}>
              <input type="radio" name="kind" className="accent-navy-700" checked={r.kind === k} onChange={() => setR({ ...r, kind: k, id: "" })} />{t}</label>))}</div></fieldset>
        <div><label htmlFor="rt" className="label">{r.kind === "lift" ? "Which lift" : "Which door, ramp or path"}</label>
          <select id="rt" required className="input" value={r.id} onChange={(e) => setR({ ...r, id: e.target.value })}>
            <option value="">Choose…</option>
            {Object.entries(groups).map(([g, items]) => <optgroup key={g} label={g}>{items.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}</optgroup>)}
          </select></div>
        <div><label htmlFor="rd" className="label">What is wrong?</label>
          <textarea id="rd" required rows={4} className="input py-2.5" placeholder="For example: the lift doors do not open on level 2." value={r.description} onChange={(e) => setR({ ...r, description: e.target.value })} /></div>
        <button className="btn-primary"><Send size={18} />Send report</button>
      </form>
      <section className="card p-6"><h2 className="section-title mb-3">My reports</h2>
        {reports.length ? <ul className="divide-y divide-slate-100">{reports.map((x) => (
          <li key={x.id} className="flex items-start justify-between gap-3 py-3"><div><p className="font-bold">{x.target_label}</p><p className="text-slate-600">{x.description}</p><p className="text-sm text-slate-400">{fmtDate(x.created_at)}</p></div>
            <span className={`chip shrink-0 ${STATUS[x.status][1]}`}>{STATUS[x.status][0]}</span></li>))}</ul>
          : <Empty icon={ClipboardList} title="Nothing reported yet">Seen a broken lift or a locked door? Tell staff here.</Empty>}
      </section>
    </div>
  );
}

function SecurityTab({ flash }) {
  const { replaceToken, forget, user } = useAuth();
  const navigate = useNavigate();
  const [cur, setCur] = useState(""), [pw, setPw] = useState(""), [errors, setErrors] = useState({}), [confirmDelete, setConfirmDelete] = useState(false);
  const change = async (e) => {
    e.preventDefault(); setErrors({});
    if (passwordScore(pw) < 2) { setErrors({ pw: "Choose a stronger password: at least 8 characters, not only numbers." }); return; }
    try { const r = await api.changePassword({ current_password: cur, new_password: pw }); replaceToken(r.token); setCur(""); setPw(""); flash("Password changed. Other devices were signed out."); }
    catch (err) { setErrors({ cur: err.field("current_password"), pw: err.field("new_password") || (!err.field("current_password") && err.message) }); }
  };
  const del = async () => { try { await api.deleteAccount(); forget(); navigate("/"); } catch (err) { setErrors({ del: err.message }); } };
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <form className="card space-y-4 p-6" onSubmit={change}>
        <h2 className="section-title">Change password</h2>
        <PasswordInput label="Current password" value={cur} onChange={setCur} error={errors.cur} />
        <PasswordInput label="New password" value={pw} onChange={setPw} error={errors.pw} autoComplete="new-password" showStrength />
        <button className="btn-primary" disabled={!cur || !pw}><KeyRound size={18} />Change password</button>
      </form>
      <section className="card space-y-3 p-6">
        <h2 className="section-title">Delete account</h2>
        <p className="text-slate-600">Removes your profile, photo, needs, favourites, saved routes and reports. This can't be undone.</p>
        {errors.del && <Notice>{errors.del}</Notice>}
        {confirmDelete ? (
          <div className="rounded-xl bg-red-50 p-4 ring-1 ring-red-200">
            <p className="font-bold text-stop">Delete {user.email} for good?</p>
            <div className="mt-3 flex gap-2"><button className="btn bg-stop text-white hover:bg-red-800" onClick={del}><Trash2 size={18} />Yes, delete</button>
              <button className="btn-ghost" onClick={() => setConfirmDelete(false)}>Keep my account</button></div>
          </div>
        ) : <button className="btn-danger" onClick={() => setConfirmDelete(true)}><Trash2 size={18} />Delete my account</button>}
      </section>
    </div>
  );
}

export default function Account() {
  useDocumentTitle("My account");
  const { user } = useAuth();
  const loc = useLocation();
  const [params, setParams] = useSearchParams();
  const tab = TABS.some(([k]) => k === params.get("tab")) ? params.get("tab") : "profile";
  const [msg, setMsg] = useState(loc.state?.welcome ? `Welcome to AccessPath, ${user.full_name?.split(" ")[0] || ""}! Add a photo and set your mobility needs.` : "");
  const flash = (m) => { setMsg(m); setTimeout(() => setMsg(""), 5000); };
  const Tab = { profile: ProfileTab, needs: NeedsTab, places: PlacesTab, reports: ReportsTab, security: SecurityTab }[tab];
  return (
    <>
      <PageHeader title="My account" sub={user.email} />
      <div className="mb-6 flex gap-1 overflow-x-auto rounded-2xl bg-white p-1.5 shadow-card ring-1 ring-slate-200" role="tablist" aria-label="Account sections">
        {TABS.map(([k, t, Icon]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setParams({ tab: k })}
                  className={`flex min-h-[44px] shrink-0 items-center gap-2 rounded-xl px-4 font-bold ${tab === k ? "bg-navy-700 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
            <Icon size={18} />{t}</button>
        ))}
      </div>
      {msg && <div className="mb-5"><Notice kind="ok">{msg}</Notice></div>}
      <div role="tabpanel"><Tab flash={flash} /></div>
    </>
  );
}
