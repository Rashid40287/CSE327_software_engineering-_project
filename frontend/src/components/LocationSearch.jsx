import { useEffect, useId, useState } from "react";
import { MapPin, Search, Star, X } from "lucide-react";
import { api } from "../api";

/** UC-01 Search Location. Type, then Tab into the result buttons, or pick on the map. */
export default function LocationSearch({ label, value, onSelect, favourites = [], tone = "start" }) {
  const id = useId();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [error, setError] = useState("");
  const dot = tone === "start" ? "bg-go" : "bg-stop";

  useEffect(() => {
    if (query.trim().length < 2) { setResults([]); return; }
    let current = true;
    setError("");
    const t = setTimeout(() => { api.searchLocations(query).then((r) => { if (current) setResults(r); }).catch((e) => { if (current) setError(e.message); }); }, 200);
    return () => { current = false; clearTimeout(t); };
  }, [query]);

  const choose = (n) => { onSelect(n); setQuery(""); setResults([]); };

  return (
    <div>
      <label htmlFor={id} className="label flex items-center gap-2"><span className={`h-2.5 w-2.5 rounded-full ${dot}`} aria-hidden="true" />{label}</label>
      {value ? (
        <div className="flex min-h-[46px] items-center gap-3 rounded-xl bg-navy-50 px-3.5 py-2 ring-1 ring-navy-100">
          <MapPin size={18} className="shrink-0 text-navy-600" />
          <div className="min-w-0 flex-1 leading-tight"><p className="truncate font-bold">{value.name}</p><p className="truncate text-sm text-slate-500">{value.layer_name}</p></div>
          <button type="button" id={id} onClick={() => onSelect(null)} className="grid h-9 w-9 place-items-center rounded-lg text-slate-500 hover:bg-white hover:text-ink">
            <X size={18} /><span className="sr-only">Change {label.toLowerCase()}</span>
          </button>
        </div>
      ) : (
        <>
          <div className="relative">
            <Search size={18} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input id={id} type="search" value={query} autoComplete="off" onChange={(e) => setQuery(e.target.value)}
                   placeholder="Room or building, e.g. NAC 311" className="input pl-10" aria-describedby={`${id}-h`} />
          </div>
          <span id={`${id}-h`} className="sr-only">Type at least two characters, or select a place on the map.</span>
          <div aria-live="polite" className="sr-only">{query.trim().length >= 2 ? `${results.length} places found` : ""}</div>
          {error && <p className="field-error">{error}</p>}
          {results.length > 0 && (
            <ul className="mt-1.5 max-h-60 overflow-auto rounded-xl bg-white py-1 shadow-lg ring-1 ring-slate-200">
              {results.map((n) => (
                <li key={n.id}><button type="button" onClick={() => choose(n)} className="flex w-full items-center justify-between gap-3 px-3.5 py-2.5 text-left hover:bg-navy-50">
                  <span className="font-bold">{n.name}</span><span className="text-sm text-slate-500">{n.layer_name}</span></button></li>
              ))}
            </ul>
          )}
          {query.trim().length >= 2 && results.length === 0 && <p className="hint">No place matches “{query}”. Try a room number such as 311.</p>}
          {favourites.length > 0 && !query && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {favourites.map((f) => (
                <button type="button" key={f.id} onClick={() => choose(f.node)} className="chip min-h-[32px] bg-gold-50 px-3 text-sm text-navy-900 ring-1 ring-gold-200 hover:bg-gold-100">
                  <Star size={14} className="fill-gold-400 text-gold-500" />{f.label || f.node.name}</button>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
