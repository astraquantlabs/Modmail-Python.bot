import { useState, type ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import { Activity, KeyRound, Menu, Server, Shield, Users, X } from "lucide-react";

export type DashboardSection = "overview" | "servers" | "installations";

type DashboardFrameProps = {
  activeSection: DashboardSection;
  title: string;
  children: ReactNode;
  profile?: ReactNode;
  headerAside?: ReactNode;
  footerControls?: ReactNode;
  theme?: "dark" | "light";
};

const navigation = [
  { id: "overview" as const, label: "Overview", to: "/dashboard", icon: Activity, end: true },
  { id: "servers" as const, label: "Servers", to: "/dashboard/servers", icon: Server, end: false },
  { id: "installations" as const, label: "Installations", to: "/dashboard/installations", icon: KeyRound, end: true }
];

export default function DashboardFrame({
  activeSection,
  title,
  children,
  profile,
  headerAside,
  footerControls,
  theme = "dark"
}: DashboardFrameProps) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className={theme === "light" ? "dashboard-shell light" : "dashboard-shell"}>
      <aside id="dashboard-navigation" className={menuOpen ? "sidebar open" : "sidebar"}>
        <Link to="/dashboard" className="side-brand">
          <span className="brand-mark">P</span>
          <span>Programming Bot<small>OPERATIONS CENTER</small></span>
        </Link>
        <div className="side-label">CONTROL ROOM</div>
        <nav aria-label="Dashboard navigation">
          {navigation.map(item => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.id}
                to={item.to}
                end={item.end}
                onClick={() => setMenuOpen(false)}
                className={activeSection === item.id ? "side-link active" : "side-link"}
                aria-current={activeSection === item.id ? "page" : undefined}
              >
                <Icon size={17}/>{item.label}
              </NavLink>
            );
          })}
        </nav>
        <div className="side-label side-modules-label">MODULES</div>
        <div className="side-link side-disabled" aria-disabled="true"><Shield size={17}/> Trust & safety <small>PLANNED</small></div>
        <div className="side-link side-disabled" aria-disabled="true"><Users size={17}/> Access control <small>PLANNED</small></div>
        <div className="side-bottom">{footerControls}</div>
      </aside>
      {menuOpen && <button className="mobile-scrim" aria-label="Dismiss navigation backdrop" onClick={() => setMenuOpen(false)}/>}
      <main className="dashboard-main">
        <header className="dash-top">
          <button
            className="icon-button mobile-menu"
            onClick={() => setMenuOpen(open => !open)}
            aria-label={menuOpen ? "Close dashboard navigation" : "Open dashboard navigation"}
            aria-expanded={menuOpen}
            aria-controls="dashboard-navigation"
          >
            {menuOpen ? <X size={18}/> : <Menu size={18}/>}
          </button>
          <div><span className="breadcrumb">Control room</span><span className="crumb-divider">/</span><strong>{title}</strong></div>
          <div className="profile">{headerAside}{profile}</div>
        </header>
        {children}
      </main>
    </div>
  );
}
