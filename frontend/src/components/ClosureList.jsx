import { CheckCircle2, Construction } from "lucide-react";
import { fmtDate } from "./ui";

export default function ClosureList({ closures, action }) {
  if (!closures?.length) return (
    <p className="flex items-center gap-2 rounded-xl bg-green-50 px-4 py-3 font-bold text-go"><CheckCircle2 size={18} />No closures right now. Every mapped path is open.</p>
  );
  return (
    <ul className="divide-y divide-slate-100">
      {closures.map((c) => (
        <li key={c.id} className="flex gap-3 py-3.5">
          <span className="mt-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-red-50 text-stop"><Construction size={18} /></span>
          <div className="min-w-0 flex-1">
            <p className="font-bold">{c.type_label} <span className="font-normal text-slate-600">· {c.target_label}</span></p>
            {c.description && <p className="text-slate-600">{c.description}</p>}
            <p className="mt-0.5 text-sm text-slate-500">Since {fmtDate(c.start_time)}
              {c.end_time && ` · ${c.end_time_kind === "confirmed" ? "Reopens" : "Expected to reopen"} ${fmtDate(c.end_time)}`}</p>
          </div>
          {action && <div className="shrink-0">{action(c)}</div>}
        </li>
      ))}
    </ul>
  );
}
