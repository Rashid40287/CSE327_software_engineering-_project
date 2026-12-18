import { useEffect, useRef, useState } from "react";

/**
 * The planned route drawn in the 3D campus model (public/campus3d, opened with ?embed=1).
 * The page tells us when it is ready; we then send it the route and, when a part of the
 * journey is selected, which part to fly to. Both pages are on the same origin.
 */
export default function Route3D({ result, focus }) {
  const frame = useRef(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const onMessage = (e) => {
      if (e.origin === window.location.origin && e.data?.type === "accesspath:3d-ready" && e.source === frame.current?.contentWindow) setReady(true);
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, []);

  const post = (msg) => frame.current?.contentWindow?.postMessage(msg, window.location.origin);

  useEffect(() => {
    if (!ready) return;
    const route = result?.found ? { segments: result.segments.map((s) => ({ layer: s.layer, points: s.points })) } : null;
    post({ type: "accesspath:route", route });
  }, [ready, result]);

  useEffect(() => {
    if (ready && result?.found && focus) post({ type: "accesspath:focus", part: focus.part });
  }, [focus]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="relative overflow-hidden rounded-xl ring-1 ring-slate-200">
      {!ready && <div className="absolute inset-0 grid place-items-center bg-slate-100 text-slate-600">Loading the 3D campus…</div>}
      <iframe ref={frame} src="/campus3d/index.html?embed=1" title="3D view of your route through the NSU campus"
              className="block h-[440px] w-full border-0 sm:h-[560px]" allow="fullscreen" />
    </div>
  );
}
