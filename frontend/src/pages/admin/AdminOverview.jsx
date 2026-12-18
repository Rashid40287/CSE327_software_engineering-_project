import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowRight, ClipboardList, MapPin, ShieldAlert, Users } from "lucide-react";
import { api } from "../../api";
import { Notice, PageHeader, Spinner, useDocumentTitle } from "../../components/ui";

function Stat({ icon: Icon, label, value, sub, to, tone = "navy" }) {
  const tones = { navy: "bg-navy-50 text-navy-700", gold: "bg-gold-50 text-gold-600", red: "bg-red-50 text-stop", green: "bg-green-50 text-go" };
  const body = (
    <div className="card flex h-full items-start gap-4 p-5 transition-shadow hover:shadow-lg">
      <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-2xl ${tones[tone]}`}><Icon /></span>
      <div><p className="text-sm font-bold text-slate-500">{label}</p><p className="text-3xl font-bold leading-tight">{value}</p>{sub && <p className="text-sm text-slate-500">{sub}</p>}</div>
    </div>
  );
  return to ? <Link to={to} className="block rounded-2xl">{body}</Link> : body;
}

export default function AdminOverview() {
  useDocumentTitle("Admin overview");
  const [s, setS] = useState(null), [pending, setPending] = useState([]), [error, setError] = useState("");
  useEffect(() => {
    api.adminStats().then(setS).catch((e) => setError(e.message));
    api.adminReports("pending").then((r) => setPending(r.slice(0, 4))).catch(() => {});
  }, []);
  if (error) return <Notice>{error}</Notice>;
  if (!s) return <Spinner />;
  const surveyed = s.paths ? Math.round((s.paths_surveyed / s.paths) * 100) : 0;
  const perDay = s.reports_per_day.map((d) => ({ ...d, day: new Date(d.date).toLocaleDateString([], { day: "numeric", month: "short" }) }));
  return (
    <>
      <PageHeader title="Admin overview" sub="Reports to review, closures in force and how much of the campus has been surveyed." />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat icon={ClipboardList} label="Reports waiting" value={s.reports.pending} sub={`${s.reports.verified} confirmed · ${s.reports.rejected} rejected`} to="/dashboard/reports" tone="gold" />
        <Stat icon={ShieldAlert} label="Closures in force" value={s.closures_active} sub="Avoided by every route" to="/dashboard/closures" tone="red" />
        <Stat icon={Users} label="Users" value={s.users} sub={`${s.admins} admin${s.admins === 1 ? "" : "s"}`} to="/dashboard/users" />
        <Stat icon={MapPin} label="Places on the map" value={s.places} sub={`${s.paths} paths`} tone="green" />
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <section className="card p-5" aria-labelledby="chart-h">
          <h2 id="chart-h" className="section-title">Reports in the last 14 days</h2>
          <p className="text-sm text-slate-500">{s.reports_per_day.reduce((a, d) => a + d.count, 0)} reports</p>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={perDay} margin={{ left: -20, right: 8 }}>
                <CartesianGrid vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="day" tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#64748b" }} interval={1} />
                <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#64748b" }} />
                <Tooltip cursor={{ fill: "#eef3fb" }} contentStyle={{ borderRadius: 12, border: "1px solid #e2e8f0" }} />
                <Bar dataKey="count" name="Reports" fill="#1d4687" radius={[6, 6, 0, 0]} maxBarSize={28} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="card p-5" aria-labelledby="survey-h">
          <h2 id="survey-h" className="section-title">Survey progress</h2>
          <p className="mt-1 text-slate-600">Paths checked on site and marked verified. Wheelchair routes use only these.</p>
          <p className="mt-4 text-4xl font-bold">{surveyed}%</p>
          <div className="mt-2 h-3 overflow-hidden rounded-full bg-slate-100" role="img" aria-label={`${surveyed}% of paths surveyed`}>
            <div className="h-full rounded-full bg-gold-400" style={{ width: `${Math.max(surveyed, 2)}%` }} />
          </div>
          <p className="mt-2 text-sm text-slate-500">{s.paths_surveyed} of {s.paths} paths</p>
          <h3 className="mb-2 mt-6 font-bold">Closures by type</h3>
          {s.closures_by_type.length ? (
            <ul className="space-y-2">{s.closures_by_type.map((c) => (
              <li key={c.type}><div className="flex justify-between text-sm"><span>{c.type}</span><strong>{c.count}</strong></div>
                <div className="mt-1 h-2 rounded-full bg-slate-100"><div className="h-full rounded-full bg-stop" style={{ width: `${(c.count / s.closures_active) * 100}%` }} /></div></li>))}</ul>
          ) : <p className="text-slate-500">No closures right now.</p>}
        </section>
      </div>
      <section className="card mt-6 p-5" aria-labelledby="pend-h">
        <div className="mb-2 flex items-center justify-between"><h2 id="pend-h" className="section-title">Latest reports waiting</h2><Link to="/dashboard/reports" className="inline-flex items-center gap-1 text-sm font-bold text-navy-600 hover:underline">Review all<ArrowRight size={16} /></Link></div>
        {pending.length ? <ul className="divide-y divide-slate-100">{pending.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-3"><div><p className="font-bold">{r.target_label}</p><p className="text-slate-600">{r.description}</p></div>
            <span className="text-sm text-slate-500">by {r.reporter.full_name}</span></li>))}</ul> : <p className="text-slate-500">Nothing waiting. Well done.</p>}
      </section>
    </>
  );
}
