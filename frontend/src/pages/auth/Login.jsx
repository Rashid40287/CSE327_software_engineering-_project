import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { LogIn } from "lucide-react";
import { useAuth } from "../../AuthContext";
import { Field, Notice, PasswordInput, useDocumentTitle } from "../../components/ui";
import AuthLayout from "./AuthLayout";

/** UC-09 Log In */
export default function Login() {
  useDocumentTitle("Sign in");
  const { signIn } = useAuth();
  const navigate = useNavigate();
  const loc = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      const user = await signIn(email.trim(), password);
      navigate(loc.state?.from || (user.is_staff ? "/dashboard" : "/"), { replace: true });
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };

  return (
    <AuthLayout title="Sign in" sub="Use your NSU email address."
      footer={<>New to AccessPath? <Link to="/register" className="font-bold text-navy-600 hover:underline">Create an account</Link></>}>
      <form onSubmit={submit} className="space-y-5" noValidate>
        {loc.state?.signedOut && <Notice kind="ok">You have signed out.</Notice>}
        {loc.state?.passwordReset && <Notice kind="ok">Password changed. Sign in with your new password.</Notice>}
        <Notice>{error}</Notice>
        <Field label="NSU email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)}
               placeholder="name@northsouth.edu" required autoFocus />
        <div>
          <PasswordInput value={password} onChange={setPassword} />
          <div className="mt-2 text-right"><Link to="/forgot-password" className="text-sm font-bold text-navy-600 hover:underline">Forgot password?</Link></div>
        </div>
        <button className="btn-primary w-full" disabled={busy || !email || !password}><LogIn size={18} />{busy ? "Signing in…" : "Sign in"}</button>
      </form>
      <details className="mt-6 rounded-xl bg-slate-50 p-3 text-sm text-slate-600">
        <summary className="cursor-pointer font-bold text-slate-700">Demo accounts</summary>
        <p className="mt-2">Student: <code>student@northsouth.edu</code> / <code>student12345</code><br />Admin: <code>admin@northsouth.edu</code> / <code>admin12345</code></p>
      </details>
    </AuthLayout>
  );
}
