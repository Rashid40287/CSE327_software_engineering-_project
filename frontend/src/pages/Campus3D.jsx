import { Link } from "react-router-dom";
import { Navigation } from "lucide-react";
import { PageHeader, useDocumentTitle } from "../components/ui";

/** The 3D campus model (public/campus3d), shown inside the app. Self-contained SVG-based 3D view. */
export default function Campus3D() {
  useDocumentTitle("3D campus");
  return (
    <>
      <PageHeader title="3D campus" sub="Rotate the building, separate all floors, or inspect one level.">
        <Link to="/plan" className="btn-primary"><Navigation size={18} />Plan a route</Link>
      </PageHeader>
      <div className="card overflow-hidden">
        <iframe src="/campus3d/index.html" title="3D model of the North South University campus"
                className="block h-[min(78vh,860px)] min-h-[520px] w-full border-0" allow="fullscreen" />
      </div>
    </>
  );
}
