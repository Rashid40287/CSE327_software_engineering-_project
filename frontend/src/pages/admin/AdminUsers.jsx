import { useEffect, useMemo, useState } from "react";
import { Search } from "lucide-react";
import { api } from "../../api";
import { Avatar, Notice, PageHeader, Spinner, useDocumentTitle } from "../../components/ui";

export default function AdminUsers() {
  useDocumentTitle("Users");
  const [users, setUsers] = useState(null), [q, setQ] = useState(""), [msg, setMsg] = useState(""), [error, setError] = useState("");
  const load = () => api.adminUsers().then(setUsers).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);
  const update = async (u, body, text) => {
    setError(""); setMsg("");
    try { await api.updateUser(u.id, body); setMsg(text); await load(); } catch (e) { setError(e.message); }
  };
  const shown = useMemo(() => (users || []).filter((u) => `${u.full_name} ${u.email} ${u.student_id}`.toLowerCase().includes(q.toLowerCase())), [users, q]);
  return (
    <>
      <PageHeader title="Users" sub="Everyone with an AccessPath account. Make someone an administrator, or suspend access.">
        <div className="relative w-full sm:w-72"><Search size={18} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
          <input type="search" className="input pl-10" placeholder="Search name, email or ID" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search users" /></div>
      </PageHeader>
      <div className="mb-4 space-y-2"><Notice kind="ok">{msg}</Notice><Notice>{error}</Notice></div>
      {!users ? <Spinner /> : (
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[720px] text-left">
            <thead className="border-b border-slate-200 text-sm text-slate-500"><tr>
              <th className="px-5 py-3 font-bold">Person</th><th className="px-3 py-3 font-bold">Student ID</th><th className="px-3 py-3 font-bold">Role</th>
              <th className="px-3 py-3 text-right font-bold">Reports</th><th className="px-3 py-3 font-bold">Joined</th><th className="px-5 py-3 font-bold">Access</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {shown.map((u) => (
                <tr key={u.id} className={u.active ? "" : "bg-slate-50 text-slate-500"}>
                  <td className="px-5 py-3"><div className="flex items-center gap-3"><Avatar user={u} size={38} />
                    <div className="leading-tight"><p className="font-bold">{u.full_name}{u.is_you && <span className="chip ml-2 bg-navy-50 text-navy-700">You</span>}</p><p className="text-sm text-slate-500">{u.email}</p></div></div></td>
                  <td className="px-3 py-3 tabular-nums">{u.student_id || "—"}</td>
                  <td className="px-3 py-3">
                    <select aria-label={`Role of ${u.full_name}`} className="input min-h-[38px] w-auto py-1" value={u.role} disabled={u.is_you}
                            onChange={(e) => update(u, { role: e.target.value }, `${u.full_name} is now ${e.target.value === "admin" ? "an administrator" : "a student"}.`)}>
                      <option value="student">Student</option><option value="admin">Administrator</option></select></td>
                  <td className="px-3 py-3 text-right tabular-nums">{u.reports}</td>
                  <td className="whitespace-nowrap px-3 py-3 text-sm">{new Date(u.date_joined).toLocaleDateString([], { dateStyle: "medium" })}</td>
                  <td className="px-5 py-3">{u.is_you ? <span className="text-sm text-slate-400">—</span> : (
                    <button className={u.active ? "btn-danger btn-sm" : "btn-ghost btn-sm"} onClick={() => update(u, { active: !u.active }, u.active ? `${u.full_name} can no longer sign in.` : `${u.full_name} can sign in again.`)}>
                      {u.active ? "Suspend" : "Restore"}</button>)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!shown.length && <p className="p-6 text-center text-slate-500">No one matches “{q}”.</p>}
        </div>
      )}
    </>
  );
}
