import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Accessibility, AlertTriangle, ArrowRight, Bookmark, Box, ClipboardList, MapPin, Navigation, Route, Star } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import ClosureList from "../components/ClosureList";
import { Empty, useDocumentTitle } from "../components/ui";

const greeting = () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; };
const QUICK = [["Information desk", "F1-INFO-DESK"], ["Male lounge", "F1-MALE-LOUNGE"], ["Female lounge", "F1-FEMALE-LOUNGE"], ["Central Library", "F2-LIBRARY"]];

export default function Home() {
  useDocumentTitle("");
  const { user } = useAuth();
  const navigate = useNavigate();
  const [closures, setClosures] = useState(null);
  const [routes, setRoutes] = useState([]);
  const [favs, setFavs] = useState([]);
  const [reports, setReports] = useState([]);

  useEffect(() => { api.obstacles().then(setClosures).catch(() => setClosures([])); }, []);
  useEffect(() => {
    if (!user) return;
    api.savedRoutes().then(setRoutes).catch(() => {});
    api.favourites().then(setFavs).catch(() => {});
    api.reports().then(setReports).catch(() => {});
  }, [user]);

  const goTo = async (query) => {
    const [n] = await api.searchLocations(query).catch(() => []);
    navigate("/plan", { state: n ? { destination: { id: n.id, name: n.name, layer_name: n.layer_name, layer_id: n.layer_id } } : null });
  };
  const first = user?.full_name?.split(" ")[0];

  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-3xl bg-navy-900 text-white shadow-card">
        <img src="/brand/campus-day.jpg" alt="" className="absolute inset-0 h-full w-full object-cover object-[60%_50%] opacity-60" />
        <div className="absolute inset-0 bg-gradient-to-r from-navy-950 via-navy-950/75 to-navy-900/10" />
        <div className="relative max-w-2xl px-6 py-10 sm:px-10 sm:py-14">
          <p className="chip bg-gold-400 text-navy-950">North South University · Bashundhara</p>
          <h1 className="mt-4 text-3xl font-bold leading-tight sm:text-5xl">{user ? `${greeting()}, ${first || "there"}.` : "Find a step-free way around campus."}</h1>
          <p className="mt-4 max-w-xl text-lg text-navy-100">
            {user ? "Where are you heading today? Your saved needs are applied automatically." : "Routes between and inside SAC and NAC that avoid stairs, steep ramps and today's closures, with floor-by-floor directions."}
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Link to="/plan" className="btn-gold"><Navigation size={18} />Plan a route</Link>
            <Link to="/campus-3d" className="btn bg-white/10 text-white ring-1 ring-white/30 hover:bg-white/20"><Box size={18} />Explore the 3D campus</Link>
          </div>
          <div className="mt-8 flex flex-wrap gap-2">
            <span className="mr-1 self-center text-sm text-navy-200">Quick trips:</span>
            {QUICK.map(([label, q]) => (
              <button key={label} onClick={() => goTo(q)} className="chip min-h-[34px] bg-white/10 px-3 text-sm text-white ring-1 ring-white/25 hover:bg-white/20"><MapPin size={14} />{label}</button>
            ))}
          </div>
        </div>
      </section>

      {!user && (
        <section className="grid gap-4 md:grid-cols-3" aria-label="What AccessPath does">
          {[[Route, "Routes for your needs", "Step-free, avoid steep ramps, or verified wheelchair routes. Modeled paths are unverified until a campus survey."],
            [AlertTriangle, "Live closures", "Broken lifts and closed doors confirmed by facility staff are avoided automatically."],
            [Accessibility, "Your profile, remembered", "Save your needs, favourite places and routes. Report problems you find on campus."]].map(([Icon, t, d]) => (
            <div key={t} className="card p-5">
              <span className="grid h-11 w-11 place-items-center rounded-xl bg-navy-50 text-navy-700"><Icon /></span>
              <h2 className="mt-3 text-lg font-bold">{t}</h2><p className="mt-1 text-slate-600">{d}</p>
            </div>
          ))}
          <div className="card flex flex-wrap items-center justify-between gap-4 p-5 md:col-span-3">
            <p className="text-lg"><strong>Have an NSU email?</strong> Create a free account to save your needs and routes.</p>
            <div className="flex gap-3"><Link to="/register" className="btn-primary">Create account</Link><Link to="/login" className="btn-ghost">Sign in</Link></div>
          </div>
        </section>
      )}

      <div className={`grid gap-6 ${user ? "lg:grid-cols-3" : ""}`}>
        {user && (
          <>
            <section className="card p-5" aria-labelledby="h-routes">
              <div className="mb-3 flex items-center justify-between"><h2 id="h-routes" className="section-title flex items-center gap-2"><Bookmark size={18} />Saved routes</h2><Link to="/account?tab=places" className="text-sm font-bold text-navy-600 hover:underline">Manage</Link></div>
              {routes.length ? (
                <ul className="space-y-2">{routes.slice(0, 4).map((r) => (
                  <li key={r.id}><button onClick={() => navigate("/plan", { state: { savedRouteId: r.id } })} className="flex w-full items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-left ring-1 ring-slate-200 hover:bg-navy-50">
                    <span className="font-bold">{r.label || `${r.start_name} to ${r.end_name}`}</span><ArrowRight size={18} className="text-navy-600" /></button></li>))}</ul>
              ) : <Empty icon={Bookmark} title="No saved routes yet">Plan a route and choose Save.</Empty>}
            </section>
            <section className="card p-5" aria-labelledby="h-favs">
              <h2 id="h-favs" className="section-title mb-3 flex items-center gap-2"><Star size={18} />Favourite places</h2>
              {favs.length ? (
                <ul className="flex flex-wrap gap-2">{favs.map((f) => (
                  <li key={f.id}><button onClick={() => navigate("/plan", { state: { destination: f.node } })} className="chip min-h-[36px] bg-gold-50 px-3 text-sm text-navy-900 ring-1 ring-gold-200 hover:bg-gold-100">
                    <Star size={14} className="fill-gold-400 text-gold-500" />{f.label || f.node.name}</button></li>))}</ul>
              ) : <Empty icon={Star} title="No favourites yet">Save places from the route planner.</Empty>}
              <h2 className="section-title mb-2 mt-6 flex items-center gap-2"><ClipboardList size={18} />My reports</h2>
              <p className="text-slate-600">{reports.length ? `${reports.filter((r) => r.status === "pending").length} waiting for staff, ${reports.filter((r) => r.status === "verified").length} confirmed.` : "You haven't reported anything."}</p>
            </section>
          </>
        )}
        <section className="card p-5" aria-labelledby="h-closures">
          <div className="mb-1 flex items-center justify-between"><h2 id="h-closures" className="section-title flex items-center gap-2"><AlertTriangle size={18} />Closures now</h2><Link to="/closures" className="text-sm font-bold text-navy-600 hover:underline">All closures</Link></div>
          {closures ? <ClosureList closures={closures.slice(0, 3)} /> : <p className="text-slate-500">Loading…</p>}
        </section>
      </div>
    </div>
  );
}
