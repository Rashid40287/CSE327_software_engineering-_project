import { useEffect, useId, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { AlertCircle, CheckCircle2, Eye, EyeOff, Loader2 } from "lucide-react";
import { useAuth } from "../AuthContext";

/** University logo if public/brand/nsu-logo.png exists, otherwise the AccessPath mark. */
export function Brand({ dark = false, compact = false }) {
  const [hasLogo, setHasLogo] = useState(true);
  return (
    <div className="flex items-center gap-3">
      {hasLogo ? (
        <img src="/brand/nsu-logo.png" alt="" className="h-10 w-auto max-w-[56px] object-contain" onError={() => setHasLogo(false)} />
      ) : (
        <AccessMark />
      )}
      {!compact && (
        <div className="leading-tight">
          <div className={`text-lg font-bold ${dark ? "text-white" : "text-ink"}`}>AccessPath</div>
          <div className={`text-xs ${dark ? "text-navy-200" : "text-slate-500"}`}>North South University</div>
        </div>
      )}
    </div>
  );
}

export function AccessMark({ size = 40 }) {
  return (
    <svg viewBox="0 0 40 40" width={size} height={size} aria-hidden="true">
      <rect width="40" height="40" rx="10" fill="#f2b705" />
      <circle cx="19" cy="9" r="3.2" fill="#0b1f40" />
      <path d="M17.5 13.5v8.5h8l3.5 7" stroke="#0b1f40" strokeWidth="3.2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M14.5 18.5a8 8 0 1 0 11 9.5" stroke="#0b1f40" strokeWidth="3" fill="none" strokeLinecap="round" />
    </svg>
  );
}

export function Avatar({ user, size = 40 }) {
  const name = user?.full_name || user?.email || "?";
  const initials = name.split(/[\s@.]+/).filter(Boolean).slice(0, 2).map((s) => s[0].toUpperCase()).join("");
  return user?.avatar_url ? (
    <img src={user.avatar_url} alt="" className="shrink-0 rounded-full object-cover ring-2 ring-white" style={{ width: size, height: size }} />
  ) : (
    <span className="grid shrink-0 place-items-center rounded-full bg-gold-400 font-bold text-navy-950 ring-2 ring-white"
          style={{ width: size, height: size, fontSize: size * 0.38 }} aria-hidden="true">{initials}</span>
  );
}

/** Password strength: length, mix of character kinds, not only digits. */
export function passwordScore(pw) {
  if (!pw) return 0;
  let s = 0;
  if (pw.length >= 8) s++;
  if (pw.length >= 12) s++;
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) s++;
  if (/\d/.test(pw) && /[^A-Za-z0-9]/.test(pw)) s++;
  if (/^\d+$/.test(pw) || pw.length < 8) s = Math.min(s, 1);
  return s;
}
const STRENGTH = [["Too short", "bg-red-500"], ["Weak", "bg-red-500"], ["Fair", "bg-amber-500"], ["Good", "bg-lime-600"], ["Strong", "bg-go"]];

export function PasswordInput({ label = "Password", value, onChange, error, autoComplete = "current-password", showStrength = false, id: given }) {
  const auto = useId(), id = given || auto;
  const [show, setShow] = useState(false);
  const score = passwordScore(value);
  return (
    <div>
      <label htmlFor={id} className="label">{label}</label>
      <div className="relative">
        <input id={id} type={show ? "text" : "password"} value={value} onChange={(e) => onChange(e.target.value)} required
               autoComplete={autoComplete} className={`input pr-12 ${error ? "input-error" : ""}`}
               aria-invalid={Boolean(error)} aria-describedby={`${id}-help`} />
        <button type="button" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"} aria-pressed={show}
                className="absolute inset-y-0 right-0 grid w-12 place-items-center rounded-r-xl text-slate-500 hover:text-ink">
          {show ? <EyeOff size={20} /> : <Eye size={20} />}
        </button>
      </div>
      <div id={`${id}-help`}>
        {showStrength && value && (
          <div className="mt-2" aria-live="polite">
            <div className="flex gap-1" aria-hidden="true">
              {[1, 2, 3, 4].map((i) => <span key={i} className={`h-1.5 flex-1 rounded-full ${i <= score ? STRENGTH[score][1] : "bg-slate-200"}`} />)}
            </div>
            <p className="mt-1 text-sm text-slate-600">Strength: <strong>{STRENGTH[score][0]}</strong>
              {score < 3 && " · use 12+ characters with upper and lower case, a number and a symbol"}</p>
          </div>
        )}
        {error && <p className="field-error">{error}</p>}
      </div>
    </div>
  );
}

export function Field({ label, error, hint, id: given, ...props }) {
  const auto = useId(), id = given || auto;
  return (
    <div>
      <label htmlFor={id} className="label">{label}</label>
      <input id={id} className={`input ${error ? "input-error" : ""}`} aria-invalid={Boolean(error)}
             aria-describedby={hint || error ? `${id}-d` : undefined} {...props} />
      <div id={`${id}-d`}>{error ? <p className="field-error">{error}</p> : hint && <p className="hint">{hint}</p>}</div>
    </div>
  );
}

export function Notice({ kind = "error", children }) {
  if (!children) return null;
  const ok = kind === "ok";
  return (
    <div role={ok ? "status" : "alert"} className={`flex items-start gap-2.5 rounded-xl px-3.5 py-3 text-sm font-bold ${ok ? "bg-green-50 text-go ring-1 ring-green-200" : "bg-red-50 text-stop ring-1 ring-red-200"}`}>
      {ok ? <CheckCircle2 size={18} className="mt-0.5 shrink-0" /> : <AlertCircle size={18} className="mt-0.5 shrink-0" />}
      <div>{children}</div>
    </div>
  );
}

export function Spinner({ label = "Loading" }) {
  return <span className="inline-flex items-center gap-2 text-slate-500"><Loader2 className="animate-spin" size={18} />{label}</span>;
}

export function PageHeader({ title, children, sub }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold text-ink sm:text-3xl">{title}</h1>
        {sub && <p className="mt-1 max-w-2xl text-slate-600">{sub}</p>}
      </div>
      {children}
    </div>
  );
}

export function Empty({ icon: Icon, title, children }) {
  return (
    <div className="grid place-items-center gap-2 rounded-xl border border-dashed border-slate-300 px-4 py-8 text-center">
      {Icon && <Icon className="text-slate-400" size={28} />}
      <p className="font-bold text-ink">{title}</p>
      {children && <div className="max-w-sm text-sm text-slate-600">{children}</div>}
    </div>
  );
}

export function RequireAuth({ children, admin = false }) {
  const { user, ready } = useAuth();
  const loc = useLocation();
  if (!ready) return <div className="p-8"><Spinner /></div>;
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  if (admin && !user.is_staff) return <Navigate to="/" replace />;
  return children;
}

export function useDocumentTitle(title) {
  useEffect(() => { document.title = title ? `${title} · AccessPath` : "AccessPath"; }, [title]);
}

export const fmtDate = (iso) => new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
