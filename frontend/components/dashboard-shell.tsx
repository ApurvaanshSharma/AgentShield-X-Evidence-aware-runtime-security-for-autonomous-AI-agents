"use client";
import {
  Activity,
  ArrowUpRight,
  Bot,
  ChartNoAxesCombined,
  CheckCheck,
  ChevronRight,
  FlaskConical,
  KeyRound,
  Layers3,
  LayoutDashboard,
  Menu,
  Search,
  Server,
  Settings,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Waypoints,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useOperator } from "@/components/operator-context";
import { navigation } from "@/lib/dashboard";
import { fetchHealth, getApiOrigin } from "@/lib/health";
import { normalizeAccessKey, type Principal, responseRequest } from "@/lib/response";

const icons = {
  overview: LayoutDashboard,
  agents: Bot,
  sessions: Layers3,
  events: Activity,
  decisions: ShieldCheck,
  approvals: CheckCheck,
  incidents: ShieldAlert,
  evidence: Waypoints,
  simulator: FlaskConical,
  policies: Shield,
  analytics: ChartNoAxesCombined,
  experiments: FlaskConical,
  pipelines: Layers3,
  health: Server,
  settings: Settings,
};
export function DashboardShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname(),
    router = useRouter(),
    access = useOperator();
  const [menu, setMenu] = useState(false),
    [search, setSearch] = useState(""),
    [connected, setConnected] = useState<boolean | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const [draft, setDraft] = useState(""),
    [working, setWorking] = useState(false),
    [error, setError] = useState<string | null>(null);
  const current =
    navigation.find(
      (n) => n.path === pathname || (n.path !== "/" && pathname.startsWith(`${n.path}/`)),
    ) ?? navigation[0];
  useEffect(() => {
    if (!menu) return;
    const close = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenu(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [menu]);
  useEffect(() => {
    const controller = new AbortController();
    const check = () => {
      void fetchHealth(getApiOrigin(), { signal: controller.signal })
        .then(() => setConnected(true))
        .catch(() => {
          if (!controller.signal.aborted) setConnected(false);
        });
    };
    check();
    const timer = setInterval(check, 30000);
    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, []);
  return (
    <div className="soc-shell">
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      {menu && (
        <button
          type="button"
          className="soc-scrim"
          aria-label="Close navigation"
          onClick={() => setMenu(false)}
        />
      )}
      <aside className={`soc-sidebar ${menu ? "is-open" : ""}`} aria-label="Primary navigation">
        <Link href="/" className="soc-brand">
          <span className="brand-mark">
            <ShieldCheck size={22} />
          </span>
          <span>
            AgentShield<span className="brand-x">X</span>
            <small>RUNTIME SECURITY</small>
          </span>
        </Link>
        <div className="soc-environment">
          <span className="status-dot" /> Local workspace <span className="mono">DEV</span>
        </div>
        <nav>
          {["Monitor", "Investigate", "Validate", "Workspace"].map((group) => (
            <div className="nav-group" key={group}>
              <p>{group}</p>
              {navigation
                .filter((n) => n.group === group)
                .map((n) => {
                  const Icon = icons[n.icon];
                  const active = n.id === current.id;
                  return (
                    <Link
                      key={n.id}
                      href={n.path}
                      className={`nav-item ${active ? "active" : ""}`}
                      aria-current={active ? "page" : undefined}
                      onClick={() => setMenu(false)}
                    >
                      <Icon size={17} />
                      <span>{n.name}</span>
                      {active && <span className="nav-active-dot" />}
                    </Link>
                  );
                })}
            </div>
          ))}
        </nav>
        <div className="soc-sidebar-footer">
          <Shield size={16} />
          <div>
            Evidence before claims<small>Controlled local environment</small>
          </div>
        </div>
      </aside>
      <div className="soc-workspace">
        <header className="soc-topbar">
          <button
            type="button"
            className="icon-button mobile-menu"
            aria-label="Open navigation"
            aria-expanded={menu}
            onClick={() => setMenu(!menu)}
          >
            <Menu size={20} />
          </button>
          <div className="soc-breadcrumb">
            Workspace <ChevronRight size={13} />
            <span>{current.name}</span>
          </div>
          <form
            className="global-search"
            onSubmit={(e) => {
              e.preventDefault();
              if (!/[0-9a-f]{64}/i.test(search)) {
                router.push(`/sessions?q=${encodeURIComponent(search)}`);
                setSearch("");
              }
            }}
          >
            <Search size={15} />
            <input
              aria-label="Search sessions"
              placeholder="Search sessions or IDs…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              maxLength={100}
            />
            <kbd>↵</kbd>
          </form>
          <span className={`api-connection ${connected === true ? "connected" : ""}`}>
            <span className="status-dot" />
            {connected === null ? "Connecting" : connected ? "API connected" : "API unavailable"}
          </span>
          <button
            type="button"
            className="account-button"
            onClick={() => {
              setError(null);
              dialog.current?.showModal();
            }}
          >
            <span className="avatar">
              {access.principal?.username.slice(0, 1).toUpperCase() ?? <KeyRound size={15} />}
            </span>
            <span>
              {access.principal?.username ?? "Sign in"}
              <small>{access.principal?.role ?? "Operator access"}</small>
            </span>
          </button>
        </header>
        <main id="main-content" className="soc-main">
          {children}
        </main>
        <footer className="soc-footer">
          <span>
            AgentShield-X <span className="subtle">/ Evidence-aware runtime security</span>
          </span>
          <span>
            Local development <span className="separator">·</span> Phase 19
          </span>
        </footer>
      </div>
      <dialog
        ref={dialog}
        className="access-dialog"
        onClose={() => {
          setDraft("");
          setError(null);
        }}
      >
        <div className="dialog-heading">
          <span className="brand-mark">
            <KeyRound size={20} />
          </span>
          <button
            type="button"
            className="icon-button"
            aria-label="Close sign-in"
            onClick={() => dialog.current?.close()}
          >
            <X size={18} />
          </button>
        </div>
        <p className="eyebrow">WORKSPACE ACCESS</p>
        <h2>{access.principal ? "Your operator account" : "Sign in to investigate"}</h2>
        <p className="subtle">
          Use an existing private local access key. Access stays in memory and is cleared when you
          reload or sign out.
        </p>
        {access.principal ? (
          <div className="access-identity">
            <strong>{access.principal.username}</strong>
            <span className="badge">{access.principal.role}</span>
            <button
              type="button"
              className="action secondary"
              onClick={() => {
                access.identity("", null);
                dialog.current?.close();
              }}
            >
              Sign out
            </button>
          </div>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (working) return;
              let key: string;
              try {
                key = normalizeAccessKey(draft);
              } catch (failure) {
                setError(
                  failure instanceof Error ? failure.message : "Enter your local access key.",
                );
                return;
              }
              setWorking(true);
              setError(null);
              void responseRequest<Principal>(getApiOrigin(), "/api/auth/me", key)
                .then((user) => {
                  access.identity(key, user);
                  dialog.current?.close();
                })
                .catch(() =>
                  setError(
                    "Sign-in could not be confirmed. Check your local key and API availability.",
                  ),
                )
                .finally(() => {
                  setDraft("");
                  setWorking(false);
                });
            }}
          >
            <label htmlFor="workspace-key">Local access key</label>
            <input
              id="workspace-key"
              type="password"
              autoComplete="off"
              spellCheck={false}
              value={draft}
              onChange={(e) => {
                setDraft(e.target.value);
                setError(null);
              }}
              aria-describedby="workspace-key-help"
              className="field"
            />
            <p id="workspace-key-help" className="subtle">
              Paste the key copied by the local key command. Surrounding spaces are ignored.
            </p>
            <button type="submit" className="action" disabled={working}>
              {working ? "Signing in…" : "Sign in"}
              <ArrowUpRight size={15} />
            </button>
          </form>
        )}
        {error && (
          <p role="alert" className="error-notice">
            {error}
          </p>
        )}
      </dialog>
    </div>
  );
}
