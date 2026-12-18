import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { UserPlus } from "lucide-react";
import { useAuth } from "../../AuthContext";
import { Field, Notice, PasswordInput, passwordScore, useDocumentTitle } from "../../components/ui";
import AuthLayout from "./AuthLayout";

const NSU = /@northsouth\.edu$/i;

/** UC-08 Register (NSU email only) */
export default function Register() {
  useDocumentTitle("Create account");
  const { signUp } = useAuth();
  const navigate = useNavigate();
  const [f, setF] = useState({ full_name: "", email: "", student_id: "", password: "", confirm: "" });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: typeof e === "string" ? e : e.target.value });

  const check = () => {
    const e = {};
    if (!f.full_name.trim()) e.full_name = "Enter your full name.";
    if (!NSU.test(f.email.trim())) e.email = "Use your NSU email address (ending in @northsouth.edu).";
    if (f.student_id && !/^\d{7,12}$/.test(f.student_id.trim())) e.student_id = "Student ID should be 7 to 12 digits.";
    if (passwordScore(f.password) < 2) e.password = "Choose a stronger password: at least 8 characters, not only numbers.";
    if (f.confirm !== f.password) e.confirm = "Passwords do not match.";
    return e;
  };

  const submit = async (ev) => {
    ev.preventDefault();
    const e = check(); setErrors(e); setError("");
    if (Object.keys(e).length) return;
    setBusy(true);
    try {
      await signUp({ full_name: f.full_name.trim(), email: f.email.trim(), student_id: f.student_id.trim(), password: f.password });
      navigate("/account", { state: { welcome: true } });
    } catch (err) {
      setErrors({ full_name: err.field("full_name"), email: err.field("email"), student_id: err.field("student_id"), password: err.field("password") });
      setError(err.message);
    } finally { setBusy(false); }
  };

  return (
    <AuthLayout title="Create your account" sub="For NSU students and staff. Save your needs, favourite places and routes, and report problems."
      footer={<>Already registered? <Link to="/login" className="font-bold text-navy-600 hover:underline">Sign in</Link></>}>
      <form onSubmit={submit} className="space-y-5" noValidate>
        <Notice>{error}</Notice>
        <Field label="Full name" autoComplete="name" value={f.full_name} onChange={set("full_name")} error={errors.full_name} required />
        <Field label="NSU email" type="email" autoComplete="email" value={f.email} onChange={set("email")} error={errors.email}
               placeholder="name@northsouth.edu" hint="Only @northsouth.edu addresses can register." required />
        <Field label="Student ID (optional)" inputMode="numeric" value={f.student_id} onChange={set("student_id")} error={errors.student_id} placeholder="e.g. 2112345642" />
        <PasswordInput label="Password" value={f.password} onChange={set("password")} error={errors.password} autoComplete="new-password" showStrength />
        <PasswordInput label="Confirm password" value={f.confirm} onChange={set("confirm")} error={errors.confirm} autoComplete="new-password" />
        <button className="btn-primary w-full" disabled={busy}><UserPlus size={18} />{busy ? "Creating account…" : "Create account"}</button>
        <p className="text-center text-sm text-slate-500">AccessPath stores routing preferences only, never medical details. You can delete your account at any time.</p>
      </form>
    </AuthLayout>
  );
}
