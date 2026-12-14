import {
  Activity,
  Bot,
  Compass,
  Cpu,
  Eye,
  Film,
  Footprints,
  Gauge,
  LayoutDashboard,
  Settings,
  Sliders,
  Terminal,
} from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { BottomDock } from "@/components/controls/BottomDock";
import { JointInspector } from "@/components/robot/JointInspector";
import { TopBar } from "@/components/safety/TopBar";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/joints", label: "Joint Control", icon: Sliders },
  { to: "/motion", label: "Motion Studio", icon: Film },
  { to: "/locomotion", label: "Locomotion", icon: Footprints },
  { to: "/calibration", label: "Calibration", icon: Compass },
  { to: "/sensors", label: "Sensors", icon: Gauge },
  { to: "/simulation", label: "Simulation", icon: Bot },
  { to: "/perception", label: "Perception", icon: Eye },
  { to: "/intelligence", label: "Intelligence", icon: Cpu },
  { to: "/diagnostics", label: "Diagnostics", icon: Activity },
  { to: "/terminal", label: "Terminal", icon: Terminal },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function StudioLayout() {
  return (
    <div className="h-screen w-screen flex flex-col overflow-hidden bg-canvas text-textPrimary">
      <TopBar />

      <div className="flex-1 flex min-h-0">
        <nav
          aria-label="Primary sections"
          className="w-14 lg:w-56 bg-surface border-r border-borderSubtle p-2 flex flex-col gap-1 shrink-0 overflow-y-auto"
        >
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-2.5 py-2 rounded text-xs font-medium transition-colors ${
                  isActive
                    ? "bg-elevated text-accent border border-borderSubtle"
                    : "text-textSecondary hover:text-textPrimary hover:bg-elevated/60 border border-transparent"
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="hidden lg:inline truncate">{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="flex-1 flex flex-col min-w-0 min-h-0">
          <div className="flex-1 flex min-h-0">
            <main className="flex-1 overflow-y-auto p-4 min-w-0">
              <Outlet />
            </main>
            <JointInspector />
          </div>
          <BottomDock />
        </div>
      </div>
    </div>
  );
}
