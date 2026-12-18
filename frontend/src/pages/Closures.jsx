import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../AuthContext";
import { api } from "../api";
import ClosureList from "../components/ClosureList";
import { Notice, PageHeader, Spinner, useDocumentTitle } from "../components/ui";

/** UC-06 View Current Obstacles */
export default function Closures() {
  useDocumentTitle("Closures");
  const { user } = useAuth();
  const [closures, setClosures] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { api.obstacles().then(setClosures).catch((e) => setError(e.message)); }, []);
  return (
    <div className="max-w-3xl">
      <PageHeader title="Current closures" sub="Lifts, doors and paths that are closed now. Every route avoids them automatically." />
      <section className="card p-5">
        <Notice>{error}</Notice>
        {closures ? <ClosureList closures={closures} /> : !error && <Spinner />}
      </section>
      <p className="mt-4 text-slate-600">Only closures confirmed by campus facility staff are listed. Seen a problem?{" "}
        {user ? <Link to="/account?tab=reports" className="font-bold text-navy-600 hover:underline">Report it</Link>
              : <><Link to="/login" className="font-bold text-navy-600 hover:underline">Sign in</Link> to report it.</>}</p>
    </div>
  );
}
