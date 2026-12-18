import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { KeyRound, Mail } from "lucide-react";
import { api } from "../../api";
import { Field, Notice, PasswordInput, passwordScore, useDocumentTitle } from "../../components/ui";
import AuthLayout from "./AuthLayout";

export function ForgotPassword() {
  useDocumentTitle("Forgot password");
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault(); setError(""); setBusy(true);
    try { setSent(await api.requestReset(email.trim())); } catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  return (
    <AuthLayout title="Forgot your password?" sub="Enter your NSU email and we'll send you a link to choose a new one."
      footer={<Link to="/login" className="font-bold text-navy-600 hover:underline">Back to sign in</Link>}>
      {sent ? (
        <div className="space-y-4">
          <Notice kind="ok">{sent.detail}</Notice>
          <p className="text-slate-600">The link works for one hour. Check your inbox, including the spam folder.</p>
          {sent.dev_reset_link && (
            <div className="rounded-xl bg-gold-50 p-4 text-sm ring-1 ring-gold-200">
              <p className="font-bold text-navy-900">Demo mode</p>
              <p className="mt-1 text-slate-700">No mail server is set up, so the email was printed in the server terminal. For the demo you can also open the link here:</p>
              <Link to={new URL(sent.dev_reset_link).pathname} className="btn-gold btn-sm mt-3">Open reset link</Link>
            </div>
          )}
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-5" noValidate>
          <Notice>{error}</Notice>
          <Field label="NSU email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@northsouth.edu" required autoFocus />
          <button className="btn-primary w-full" disabled={busy || !email}><Mail size={18} />{busy ? "Sending…" : "Send reset link"}</button>
        </form>
      )}
    </AuthLayout>
  );
}

export function ResetPassword() {
  useDocumentTitle("Choose a new password");
  const { uid, token } = useParams();
  const navigate = useNavigate();
  const [pw, setPw] = useState(""), [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState({}), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (passwordScore(pw) < 2) errs.pw = "Choose a stronger password: at least 8 characters, not only numbers.";
    if (confirm !== pw) errs.confirm = "Passwords do not match.";
    setErrors(errs); setError("");
    if (Object.keys(errs).length) return;
    setBusy(true);
    try { await api.confirmReset({ uid, token, new_password: pw }); navigate("/login", { state: { passwordReset: true } }); }
    catch (err) { setErrors({ pw: err.field("new_password") }); setError(err.message); }
    finally { setBusy(false); }
  };
  return (
    <AuthLayout title="Choose a new password" footer={<Link to="/forgot-password" className="font-bold text-navy-600 hover:underline">Ask for a new link</Link>}>
      <form onSubmit={submit} className="space-y-5" noValidate>
        <Notice>{error}</Notice>
        <PasswordInput label="New password" value={pw} onChange={setPw} error={errors.pw} autoComplete="new-password" showStrength />
        <PasswordInput label="Confirm new password" value={confirm} onChange={setConfirm} error={errors.confirm} autoComplete="new-password" />
        <button className="btn-primary w-full" disabled={busy}><KeyRound size={18} />{busy ? "Saving…" : "Save new password"}</button>
      </form>
    </AuthLayout>
  );
}
