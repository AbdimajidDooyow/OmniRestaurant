import {
  Component,
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  BrowserRouter,
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useIsFetching,
  useQuery,
} from "@tanstack/react-query";
import {
  Armchair,
  ArrowRight,
  BookOpen,
  ChartNoAxesCombined,
  ChefHat,
  ChevronRight,
  ClipboardList,
  LogOut,
  Menu,
  Receipt,
  Store,
  UtensilsCrossed,
  X,
} from "lucide-react";
import { api, auth, clear, save, type Me } from "./data";
import { Button, Notice } from "./shared";
import Host from "./Host";
import Service from "./Service";
import Kitchen from "./Kitchen";
import Cashier from "./Cashier";
import Catalog from "./Catalog";
import Reports from "./Reports";
const client = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 3000 } },
});
const modules = [
  { key: "host", label: "Host stand", icon: Armchair },
  { key: "waiter", label: "Table service", icon: ClipboardList },
  { key: "kitchen", label: "Kitchen display", icon: ChefHat },
  { key: "cashier", label: "Cashier", icon: Receipt },
  { key: "catalog", label: "Menu admin", icon: BookOpen },
  { key: "reports", label: "Reports", icon: ChartNoAxesCombined },
];
function Brand() {
  return (
    <div className="brand">
      <span>
        <UtensilsCrossed size={18} />
      </span>
      OmniRestaurant
    </div>
  );
}
function Login({ ready }: { ready: () => void }) {
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      save(
        await api(
          "auth/login/",
          Object.fromEntries(new FormData(e.currentTarget)),
        ),
      );
      ready();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login">
      <section className="welcome">
        <Brand />
        <div>
          <span className="eyebrow">STAFF ACCESS</span>
          <h1>Welcome back.</h1>
          <p>Sign in to your restaurant workspace.</p>
          <form onSubmit={submit}>
            <label>
              Username
              <input
                autoComplete="username"
                name="username"
                placeholder="Enter your staff username"
                required
                autoFocus
              />
            </label>
            <label>
              Password
              <input
                autoComplete="current-password"
                type="password"
                name="password"
                placeholder="Enter your password"
                required
              />
            </label>
            {error && <p role="alert">{error}</p>}
            <Button disabled={busy}>
              {busy ? "Signing in…" : "Sign in"}
              <ArrowRight size={16} />
            </Button>
          </form>
        </div>
      </section>
      <aside className="loginart" aria-hidden="true">
        <div className="artmark">
          <UtensilsCrossed size={58} strokeWidth={1} />
        </div>
        <div className="plate">
          <div />
          <i />
          <b />
        </div>
        <div className="arttitle">OmniRestaurant</div>
        <div className="artsub">DINING ROOM & KITCHEN</div>
      </aside>
    </main>
  );
}
class Boundary extends Component<{ children: ReactNode }, { error: string }> {
  state = { error: "" };
  static getDerivedStateFromError(e: Error) {
    return { error: e.message };
  }
  render() {
    return this.state.error ? (
      <div className="panel empty">
        <p role="alert">{this.state.error}</p>
        <Button
          onClick={() => {
            client.resetQueries();
            this.setState({ error: "" });
          }}
        >
          Retry
        </Button>
      </div>
    ) : (
      this.props.children
    );
  }
}
function Workspace({ me }: { me: Me }) {
  const links = modules.filter(
      (m) => me.role === "manager" || m.key === me.role,
    ),
    [open, setOpen] = useState(false),
    path = useLocation().pathname.slice(1);
  const [today] = useState(() =>
    new Date().toLocaleDateString(undefined, {
      weekday: "short",
      month: "short",
      day: "numeric",
    }),
  );
  const current = links.find((l) => l.key === path),
    loading = useIsFetching();
  async function logout() {
    try {
      await api("auth/logout/", { refresh: auth()?.refresh });
    } finally {
      clear();
    }
  }
  const views: Record<string, ReactNode> = {
    host: <Host />,
    waiter: <Service />,
    kitchen: <Kitchen />,
    cashier: <Cashier />,
    catalog: <Catalog me={me} />,
    reports: <Reports />,
  };
  return (
    <div className="shell">
      <aside className={"sidebar " + (open ? "shown" : "")}>
        <Brand />
        <button
          className="mobile close"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        >
          <X />
        </button>
        <div className="venue">
          <Store size={18} />
          <div>
            <b>{me.restaurant}</b>
            <small>Restaurant workspace</small>
          </div>
        </div>
        <small className="navtitle">WORKSPACE</small>
        <nav>
          {links.map(({ key, label, icon: Icon }) => (
            <NavLink key={key} to={"/" + key} onClick={() => setOpen(false)}>
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="profile">
          <span>{me.role.slice(0, 1).toUpperCase()}</span>
          <div>
            <b>{me.username}</b>
            <small>{me.role}</small>
          </div>
          <button title="Sign out" aria-label="Sign out" onClick={logout}>
            <LogOut size={17} />
          </button>
        </div>
      </aside>
      <main className="workspace">
        <div className="top">
          <button
            className="mobile"
            onClick={() => setOpen(true)}
            aria-label="Open navigation"
          >
            <Menu />
          </button>
          <span>Workspace</span>
          <ChevronRight size={14} />
          <strong>{current?.label}</strong>
          <time>{today}</time>
        </div>
        <div className="content">
          <Boundary key={path}>
            <Routes>
              {links.map((l) => (
                <Route key={l.key} path={"/" + l.key} element={views[l.key]} />
              ))}
              <Route
                path="*"
                element={<Navigate replace to={"/" + links[0].key} />}
              />
            </Routes>
          </Boundary>
        </div>
        {loading > 0 && (
          <div className="loading" role="status">
            Updating…
          </div>
        )}
      </main>
      <Notice />
    </div>
  );
}
function Session() {
  const [signed, set] = useState(!!auth()),
    me = useQuery({
      queryKey: ["me"],
      queryFn: () => api<Me>("auth/me/"),
      enabled: signed,
    });
  useEffect(() => {
    const out = () => {
      set(false);
      client.clear();
    };
    window.addEventListener("signed-out", out);
    return () => window.removeEventListener("signed-out", out);
  }, []);
  if (!signed) return <Login ready={() => set(true)} />;
  if (me.error)
    return (
      <div className="empty">
        <p>{me.error.message}</p>
        <Button onClick={clear}>Return to sign in</Button>
      </div>
    );
  return me.data ? (
    <Workspace me={me.data} />
  ) : (
    <p className="empty">Loading workspace…</p>
  );
}
export default function App() {
  return (
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <Session />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
