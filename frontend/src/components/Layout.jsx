import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { AlertTriangle, Box, ChevronDown, ClipboardList, Home, LayoutDashboard, LogIn, LogOut, Map, Menu,
  ShieldCheck, User, Users, X } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import { Avatar, Brand } from "./ui";

function NavItem({ to, icon: Icon, children, badge, end }) {
  return (
    <NavLink to={to} end={end}
      className={({ isActive }) => `group flex min-h-[44px] items-center gap-3 rounded-xl px-3 font-bold transition-colors ${
        isActive ? "bg-white/10 text-white shadow-[inset_3px_0_0_#f2b705]" : "text-navy-100 hover:bg-white/5 hover:text-white"}`}>
      <Icon size={20} className="shrink-0" />
      <span className="flex-1">{children}</span>
      {badge > 0 && <span className="chip bg-gold-400 text-navy-950">{badge}</span>}
    </NavLink>
  );
}

function Sidebar({ onNavigate }) {
  const { user, isAdmin } = useAuth();
  const [pending, setPending] = useState(0);
  useEffect(() => { if (isAdmin) api.adminStats().then((s) => setPending(s.reports.pending)).catch(() => {}); }, [isAdmin]);
  return (
    <div className="flex h-full flex-col bg-navy-900 px-4 py-5" onClick={(e) => e.target.closest("a") && onNavigate?.()}>
      <Link to="/" className="mb-8 px-2"><Brand dark /></Link>
      <nav aria-label="Main" className="flex flex-col gap-1">
        <NavItem to="/" icon={Home} end>Home</NavItem>
        <NavItem to="/plan" icon={Map}>Plan a route</NavItem>
        <NavItem to="/campus-3d" icon={Box}>3D campus</NavItem>
        <NavItem to="/closures" icon={AlertTriangle}>Closures</NavItem>
        {user && <NavItem to="/account" icon={User}>My account</NavItem>}
      </nav>
      {isAdmin && (
        <nav aria-label="Administration" className="mt-8 flex flex-col gap-1">
          <p className="mb-1 px-3 text-xs font-bold text-gold-300">Administration</p>
          <NavItem to="/dashboard" icon={LayoutDashboard} end>Overview</NavItem>
          <NavItem to="/dashboard/reports" icon={ClipboardList} badge={pending}>Reports</NavItem>
          <NavItem to="/dashboard/closures" icon={ShieldCheck}>Manage closures</NavItem>
          <NavItem to="/dashboard/users" icon={Users}>Users</NavItem>
        </nav>
      )}
      <p className="mt-auto px-2 pt-8 text-xs leading-relaxed text-navy-200">
        CSE327 student project, Group 08. Not an official NSU service.
      </p>
    </div>
  );
}

function UserMenu() {
  const { user, signOut } = useAuth();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    const close = (e) => { if (!ref.current?.contains(e.target)) setOpen(false); };
    const esc = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", close); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", close); document.removeEventListener("keydown", esc); };
  }, []);
  return (
    <div className="relative" ref={ref}>
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} aria-haspopup="menu"
              className="flex min-h-[44px] items-center gap-2.5 rounded-full py-1 pl-1 pr-3 hover:bg-slate-100">
        <Avatar user={user} size={36} />
        <span className="hidden text-left leading-tight sm:block">
          <span className="block max-w-[180px] truncate text-sm font-bold">{user.full_name || user.email}</span>
          <span className="block text-xs text-slate-500">{user.is_staff ? "Administrator" : "Student"}</span>
        </span>
        <ChevronDown size={16} className="text-slate-500" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-30 mt-2 w-60 overflow-hidden rounded-2xl bg-white py-2 shadow-xl ring-1 ring-slate-200">
          <div className="border-b border-slate-100 px-4 pb-2 text-sm"><div className="font-bold">{user.full_name}</div><div className="truncate text-slate-500">{user.email}</div></div>
          <Link role="menuitem" to="/account" onClick={() => setOpen(false)} className="flex items-center gap-2 px-4 py-2.5 hover:bg-slate-50"><User size={18} />My account</Link>
          {user.is_staff && <Link role="menuitem" to="/dashboard" onClick={() => setOpen(false)} className="flex items-center gap-2 px-4 py-2.5 hover:bg-slate-50"><LayoutDashboard size={18} />Admin dashboard</Link>}
          <button role="menuitem" type="button" onClick={async () => { setOpen(false); await signOut(); nav("/login", { state: { signedOut: true } }); }}
                  className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-stop hover:bg-red-50"><LogOut size={18} />Sign out</button>
        </div>
      )}
    </div>
  );
}

export default function Layout() {
  const { user } = useAuth();
  const loc = useLocation();
  const [drawer, setDrawer] = useState(false);
  const mainRef = useRef(null);
  useEffect(() => {
    setDrawer(false);
    const h1 = mainRef.current?.querySelector("h1");
    if (h1) { h1.setAttribute("tabindex", "-1"); h1.focus({ preventScroll: true }); }
    window.scrollTo(0, 0);
  }, [loc.pathname]);

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[264px_minmax(0,1fr)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2">Skip to main content</a>
      <div className="hidden bg-navy-900 lg:block"><aside className="sticky top-0 h-screen"><Sidebar /></aside></div>
      {drawer && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-navy-950/60" onClick={() => setDrawer(false)} />
          <div className="absolute inset-y-0 left-0 w-72 max-w-[85vw]"><Sidebar onNavigate={() => setDrawer(false)} />
            <button type="button" onClick={() => setDrawer(false)} aria-label="Close menu" className="absolute right-3 top-4 grid h-11 w-11 place-items-center rounded-xl text-white hover:bg-white/10"><X /></button>
          </div>
        </div>
      )}
      <div className="flex min-w-0 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
          <button type="button" onClick={() => setDrawer(true)} aria-label="Open menu" className="grid h-11 w-11 place-items-center rounded-xl hover:bg-slate-100 lg:hidden"><Menu /></button>
          <Link to="/" className="lg:hidden"><Brand compact /></Link>
          <div className="ml-auto flex items-center gap-2">
            {user ? <UserMenu /> : (
              <>
                <Link to="/login" className="btn-ghost btn-sm"><LogIn size={18} />Sign in</Link>
                <Link to="/register" className="btn-primary btn-sm hidden sm:inline-flex">Create account</Link>
              </>
            )}
          </div>
        </header>
        <main id="main" ref={mainRef} className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
