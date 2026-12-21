import {useSerial} from "@/components/controls/useSerial";
import { Menu, Sparkles } from "lucide-react";
import { Insights } from "@/pages/ActivityCharts";
import { Assistant } from "@/pages/OverviewPage";
import {
  Activity,
  Bot,
  Compass,
  Database,
  Eye,
  Film,
  Footprints,
  Gauge,
  LayoutDashboard,
  Settings,
  BookOpen,
  Terminal,
} from "lucide-react";
import {
  useSearchParams,
  NavLink,
  Outlet,
  useLocation,
} from "react-router-dom";
import { useStudioStore } from "@/stores/studioStore";
import { BottomDock } from "@/components/controls/BottomDock";
import { Search, X, Cable, CircleUserRound } from "lucide-react";
import { useState, useEffect } from "react";
import { TopBar } from "@/components/safety/TopBar";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/guide", label: "Guide", icon: BookOpen },
  { to: "/motion", label: "Motion Studio", icon: Film },
  { to: "/locomotion", label: "Locomotion", icon: Footprints },
  { to: "/calibration", label: "Calibration", icon: Compass },
  { to: "/sensors", label: "Sensors", icon: Gauge },
  { to: "/simulation", label: "Simulation", icon: Bot },
  { to: "/cognition/vision-database", label: "ODIN Database", icon: Database },
  { to: "/cognition", label: "Cognitive systems", icon: Eye },
  { to:"/intelligence",label:"AI & Vision",icon:Eye },
  { to: "/diagnostics", label: "Diagnostics", icon: Activity },
  { to: "/terminal", label: "Terminal", icon: Terminal },
  { to: "/connection", label:"Connection", icon:Cable },
  { to: "/settings", label: "Settings", icon: Settings },
];

const hints: Record<string, string> = {
  "/": "Robot at a glance",
  "/cognition/vision-database":"Members, photos and embeddings",
  "/cognition":"ODIN, ECHO, VESPER, KRATOS and EBLIS",
  "/intelligence": "Camera and scene learning",
  "/motion": "Edit poses and keyframes",
  "/calibration": "Map and test servos",
  "/sensors": "Track orientation",
  "/diagnostics": "Logs and events",
  "/settings": "Appearance preferences",
  "/connection":"Connect your LSC-24CH",
  "/guide": "Learn the controls",
};
function SectionTabs({ path }: { path: string }) {
  const [active, select] = useState(0);
  const title = path==="/cognition/vision-database"?"ODIN Database":path.startsWith("/cognition")?"Cognitive systems":NAV_ITEMS.find((n) => n.to === path)?.label ?? "Studio";
  const tabs =
    path === "/motion"
      ? ["Motion Studio", "Timeline", "Joint properties"]
      : path === "/calibration"
        ? ["Calibration", "Actuators", "Runtime"]
        : path === "/diagnostics"
          ? ["Events", "Runtime"]
          : path === "/settings"
            ? ["Settings", "Runtime"]
            : path === "/sensors"
              ? ["Sensors", "Orientation", "Runtime"]
              : [title, "Runtime"];
  return (
    <div className="folders">
      {tabs.map((label, i) => (
        <button
          key={label}
          aria-pressed={i === active}
          onClick={() => {
            select(i);
            const main = document.querySelector("main");
            if (!i) main?.querySelector(".sheet")?.scrollTo({ top: 0 });
            else
              main
                ?.querySelector(
                  label === "Connection"
                    ? ".workbench"
                    : label === "Orientation"
                      ? ".workbench > .panel"
                      : label === "Runtime"
                        ? ".h-52"
                        : label === "Timeline"
                          ? ".timeline"
                          : label === "Actuators"
                            ? ".actuators"
                            : ".properties",
                )
                ?.scrollIntoView({ block: "start" });
          }}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
export function StudioLayout() {
  const serial=useSerial(true);
  const { pathname } = useLocation();
  const theme = useStudioStore((s) => s.theme);
  const toggleTheme = useStudioStore((s) => s.toggleTheme);
  const [profile, show] = useState(false);
  const backend = useStudioStore((s) => s.backend);
  const state = useStudioStore((s) => s.robotState);
  const [drawer, menu] = useState(false);
  const [chat, talk] = useState(false);
  const [params, setParams] = useSearchParams();
  function assistant() {
    close();
    if (pathname === "/") {
      const next = new URLSearchParams(params);
      next.set("panel", "Chat");
      next.delete("layout");
      setParams(next);
    } else talk(true);
  }
  const [open, setOpen] = useState(false);
  const [term, setTerm] = useState("");
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        menu(false);
        talk(false);
        setOpen(true);
      }
      if (e.key === "Escape") {
        close();
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  function close() {
    menu(false);
    talk(false);
    show(false);
    setTerm("");
    setOpen(false);
  }
  return (
    <div className={"fleet" + (drawer ? " drawer-open" : "")}>
      {drawer && (
        <button className="veil" aria-label="Close sections" onClick={close} />
      )}
      <div
        className="rail"
        onClick={(e) => {
          if ((e.target as Element).closest("button")) menu(false);
        }}
      >
        <div>
          <NavLink onClick={close} aria-label="Xerxes home" to="/">
            <Bot />
          </NavLink>
          <button
            title="Search sections (Ctrl K)"
            aria-label="Search sections"
            onClick={() => {
              show(false);
              setOpen(!open);
            }}
          >
            {open ? <X /> : <Search />}
          </button>
        </div>
        <nav aria-label="Primary sections">
          {NAV_ITEMS.filter((n) =>
            [
              "/",
              "/motion",
              "/cognition",
              "/cognition/vision-database",
              "/calibration",
              "/sensors",
              "/diagnostics",
              "/settings",
              "/guide",
            ].includes(n.to),
          ).map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end

              aria-label={label}
              onClick={close}
            >
              <Icon />
              <span className="preview" aria-hidden="true">
                <span>
                  {to === "/" ? (
                    <>
                      <i />
                      <i />
                      <i />
                      <i />
                      <i />
                      <em />
                    </>
                  ) : (
                    <Icon />
                  )}
                </span>
                <strong>{label}</strong>
                {hints[to]}
              </span>
            </NavLink>
          ))}
        </nav>
        <div>
          <NavLink
            onClick={close}
            aria-label="Connection"
            title={"Connection · "+serial.label}
            className="serial-shortcut"
            data-open={serial.open}
            to="/connection"
          >
            <Cable />
          </NavLink>
          <button
            aria-label="Operator profile"
            className="avatar"
            aria-expanded={profile}
            onClick={() => {
              setOpen(false);
              show(!profile);
            }}
          >
            <CircleUserRound />
          </button>
        </div>
      </div>
      {profile && (
        <div className="finder operator">
          <strong>Local operator</strong>
          <p>
            {backend} · {state}
          </p>
          <button onClick={assistant}>Xerxes assistant</button>
          <NavLink to="/guide" onClick={close}>
            Open guide
          </NavLink>
        </div>
      )}
      {open && (
        <div className="finder">
          <input
            autoFocus
            aria-label="Search sections"
            placeholder="Search sections"
            onKeyDown={(e) => {
              if (e.key === "Enter")
                e.currentTarget.parentElement?.querySelector("a")?.click();
            }}
            value={term}
            onChange={(e) => setTerm(e.target.value)}
          />
          {!NAV_ITEMS.some((n) =>
            n.label.toLowerCase().includes(term.toLowerCase()),
          ) && <p className="p-3">No matching sections</p>}
          {NAV_ITEMS.filter((n) =>
            n.label.toLowerCase().includes(term.toLowerCase()),
          ).map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} onClick={close}>
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </div>
      )}
      <div
        className="console"
        onKeyDown={(e) => {
          if (
            !(e.target instanceof HTMLButtonElement) ||
            !e.target.closest(".folders") ||
            !["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)
          )
            return;
          const buttons = Array.from(
            e.target.closest(".folders")!.querySelectorAll("button"),
          );
          const i = buttons.indexOf(e.target);
          const next =
            buttons[
              e.key === "Home"
                ? 0
                : e.key === "End"
                  ? buttons.length - 1
                  : (i + (e.key === "ArrowLeft" ? -1 : 1) + buttons.length) %
                    buttons.length
            ];
          e.preventDefault();
          next?.focus();
          next?.click();
        }}
      >
        <a href="/dashboard" style={{display:"inline-flex",alignSelf:"flex-start",fontWeight:600,padding:"4px 10px"}}>← Xerxes dashboard</a>
        <div className="mobile-bar">
          <NavLink aria-label="Dashboard" to="/" onClick={close}>
            <Bot />
          </NavLink>
          <button aria-label="Open assistant" onClick={assistant}>
            <Sparkles />
          </button>
          <button
            aria-label="Open sections"
            aria-expanded={drawer}
            onClick={() => {
              close();
              menu(true);
            }}
          >
            <Menu />
          </button>
        </div>
        <TopBar />
        {chat && (
          <section className="floating-chat box">
            <div className="strip">
              <h2>Xerxes</h2>
              <button aria-label="Close assistant" onClick={close}>
                <X size={16} />
              </button>
            </div>
            <Assistant />
          </section>
        )}
        <main key={pathname} onClick={close}>
          {pathname !== "/" && <SectionTabs path={pathname} />}
          <div className={pathname === "/" ? "home" : "sheet"}>
            {pathname === "/diagnostics" && <Insights />}
            {pathname === "/settings" && (
              <div className="box appearance">
                <div className="strip">
                  <h2>Appearance</h2>
                  {["light", "dark"].map((t) => (
                    <button
                      key={t}
                      aria-pressed={theme === t}
                      onClick={() => {
                        if (theme !== t) toggleTheme();
                      }}
                    >
                      {t}
                    </button>
                  ))}
                </div>
              </div>
            )}
            <Outlet />
            {pathname !== "/" && pathname !== "/diagnostics" && <BottomDock />}
          </div>
        </main>
      </div>
    </div>
  );
}
