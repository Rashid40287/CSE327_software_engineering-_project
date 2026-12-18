import { Link } from "react-router-dom";
import { Accessibility, AlertTriangle, Route } from "lucide-react";
import { Brand } from "../../components/ui";

/** Split screen: campus picture on the left, the form on the right (stacked on phones). */
export default function AuthLayout({ title, sub, children, footer }) {
  return (
    <div className="grid min-h-screen bg-white lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
      <section className="relative hidden overflow-hidden bg-navy-950 lg:block" aria-hidden="true">
        <img src="/brand/campus-evening.jpg" alt="" className="absolute inset-0 h-full w-full object-cover opacity-70" />
        <div className="absolute inset-0 bg-gradient-to-t from-navy-950 via-navy-950/40 to-navy-950/70" />
        <div className="relative flex h-full flex-col justify-between p-10 text-white">
          <Brand dark />
          <div>
            <h2 className="max-w-md text-4xl font-bold leading-tight">Find a step-free way around campus.</h2>
            <ul className="mt-6 space-y-3 text-navy-100">
              <li className="flex items-center gap-3"><Route className="text-gold-400" />Routes that avoid stairs, steep ramps and closures</li>
              <li className="flex items-center gap-3"><Accessibility className="text-gold-400" />Your needs saved once, used on every search</li>
              <li className="flex items-center gap-3"><AlertTriangle className="text-gold-400" />Report problems; staff confirm and fix them</li>
            </ul>
          </div>
          <p className="text-sm text-navy-200">CSE327 student project, Group 08. Not an official NSU service.</p>
        </div>
      </section>
      <section className="flex flex-col px-5 py-8 sm:px-10">
        <div className="flex items-center justify-between">
          <Link to="/" className="lg:invisible"><Brand /></Link>
          <Link to="/" className="text-sm font-bold text-navy-600 hover:underline">Back to AccessPath</Link>
        </div>
        <div className="mx-auto my-auto w-full max-w-md py-10">
          <h1 className="text-3xl font-bold text-ink">{title}</h1>
          {sub && <p className="mt-2 text-slate-600">{sub}</p>}
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-8 text-center text-slate-600">{footer}</div>}
        </div>
      </section>
    </div>
  );
}
