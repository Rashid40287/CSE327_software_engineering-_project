// Small pictograms for each kind of step, drawn to match the map's line weight.
const P = { fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" };

const ICONS = {
  outdoor: <><circle cx="12" cy="4.5" r="2" {...P} /><path d="M12 7v6l-3 7M12 13l3 7M8 11l4-3 4 3" {...P} /></>,
  corridor: <path d="M4 12h14M13 7l5 5-5 5" {...P} />,
  door: <><path d="M6 21V4h10v17M4 21h16" {...P} /><circle cx="13" cy="12.5" r="1" fill="currentColor" /></>,
  ramp: <path d="M3 19h18L21 8z M3 19l18-11" {...P} />,
  lift: <><rect x="5" y="3" width="14" height="18" rx="2" {...P} /><path d="M9.5 9.5 12 7l2.5 2.5M9.5 14.5 12 17l2.5-2.5" {...P} /></>,
  stairs: <path d="M3 20h5v-5h5v-5h5V5h3" {...P} />,
  arrive: <path d="M6 21V4M6 4h11l-2.5 4L17 12H6" {...P} />,
};

export default function StepIcon({ type }) {
  return (
    <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" className="step-icon">
      {ICONS[type] || ICONS.corridor}
    </svg>
  );
}
