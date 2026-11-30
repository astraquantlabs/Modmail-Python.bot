import { useEffect, useState } from "react";
import { Link, Route, Routes, useLocation, useParams } from "react-router-dom";
import { Activity, ArrowRight, Bot, ChevronDown, Command, LayoutDashboard, Menu, Moon, Server, Shield, SlidersHorizontal, Sparkles, Sun, Users, X } from "lucide-react";
import { SiteFooter } from "./components/SiteFooter";
import Installations from "./pages/Installations";

type User = { id: string; username: string | null; avatar: string | null; csrf_token: string };
type Guild = { id: string; name: string; icon: string | null; owner: boolean };
type ServerSettings = { staff_role?: number | null; automod?: Record<string, boolean>; security?: Record<string, unknown> };
type Overview = { api: { status: string; uptime_seconds: number }; bot: { status: string; metrics_available: boolean; guild_count?: number | null; active_shards?: number | null; shard_count?: number | null; latency_ms?: number | null; uptime_seconds?: number | null; storage_backend?: string | null; connected_installations?: number; installation_count?: number } };

function useCloudflareHosting() {
  return import.meta.env.VITE_CLOUDFLARE_HOSTED === "true";
}

function PublicLayout({ children }: { children: React.ReactNode }) {
  return <><header className="public-header"><Link to="/" className="wordmark"><span className="brand-mark">P</span> Programming Bot</Link><nav><a href="https://github.com/astraquantlabs/Modmail-Python.bot">GitHub</a><Link to="/rules">Rules</Link><Link to="/terms">Terms</Link><Link to="/legal/privacy">Privacy</Link><a href="https://discord.gg/P8jVhGmsnb" className="button button-quiet">Support</a><Link to="/login" className="button button-primary">Open dashboard <ArrowRight size={15}/></Link></nav></header>{children}<SiteFooter cloudflareHosted={useCloudflareHosting()} /></>;
}

function Landing() {
  return <PublicLayout><main className="hero-wrap"><div className="hero-glow"/><div className="eyebrow"><span className="pulse-dot"/> OPEN SOURCE · SELF-HOSTED · DISCORD</div><h1>Run your community.<br/><span>Build something bigger.</span></h1><p className="hero-copy">A powerful Discord bot and control center for programming communities. Moderation, security, modmail and developer tools—together in one place.</p><div className="hero-actions"><Link to="/login" className="button button-primary button-large">Continue with Discord <ArrowRight size={17}/></Link><a href="https://github.com/astraquantlabs/Modmail-Python.bot" className="button button-outline button-large">Explore the source <Command size={16}/></a></div><div className="feature-grid"><Feature icon={<Shield/>} title="Security first" text="Layered moderation, audit trails and safer server controls."/><Feature icon={<Activity/>} title="Live operations" text="Understand your bot's health and activity at a glance."/><Feature icon={<Sparkles/>} title="Built for developers" text="Programming utilities and community workflows in one toolkit."/></div><div className="preview"><div className="preview-top"><span/><span/><span/><small>PROGRAMMING BOT / OVERVIEW</small></div><div className="preview-body"><aside><b>PB</b><i/><i/><i/><i/></aside><section><div className="preview-title">Your community, in control.</div><div className="metric-row"><div><small>BOT STATUS</small><strong><em/> Online</strong></div><div><small>MODULES</small><strong>Modular</strong></div><div><small>DEPLOYMENT</small><strong>Self-hosted</strong></div></div><div className="preview-chart"><span/><span/><span/><span/><span/><span/><span/><span/><span/><span/><span/><span/><span/><span/><span/></div></section></div></div></main></PublicLayout>;
}

function Feature({ icon, title, text }: { icon: React.ReactNode; title: string; text: string }) {
  return <article className="feature-card"><div className="feature-icon">{icon}</div><h3>{title}</h3><p>{text}</p></article>;
}

function DashboardFooter() {
  return <footer className="dashboard-footer"><span>AI helpers: ChatGPT (OpenAI) · Claude (Anthropic)</span>{useCloudflareHosting() && <span className="hosting-credit" data-footer-credit="cloudflare">Powered by Cloudflare</span>}</footer>;
}


function Login() {
  return <PublicLayout><main className="center-page"><div className="login-card"><div className="login-icon"><Bot size={28}/></div><div className="eyebrow">SECURE AUTHENTICATION</div><h1>Welcome back.</h1><p>Sign in with Discord to view the servers you own or manage. Your bot token is never used for dashboard login.</p><a href="/auth/discord" className="button button-primary button-large full-width">Continue with Discord <ArrowRight size={17}/></a><small>Each self-hosted installation uses its own Discord application credentials.</small></div></main></PublicLayout>;
}

const LEGAL_SECTIONS: Record<string, Array<{ heading: string; text: string; items?: string[] }>> = {
  "Legal notice": [
    { heading: "Third-party AI names and trademarks", text: "ChatGPT is a product name associated with OpenAI, and Claude is a product name associated with Anthropic. These names and related trademarks belong to their respective owners. Programming Bot is an independent, community-developed project. It is not owned, operated, sponsored, endorsed, certified or officially affiliated with OpenAI or Anthropic. Mentioning these products identifies optional AI helper tools or integrations only; it does not imply that either company has reviewed, approved or supports this project." },
    { heading: "No guarantee against legal claims or platform action", text: "This notice is intended to avoid confusion about affiliation and trademark ownership. It does not grant permission to use third-party marks, override another party's rights or terms, or guarantee that a rights holder will never raise a concern, send a notice, request a change or take legal action. The project maintainer will review credible rights-holder concerns and make appropriate corrections where warranted." }
  ],
  "Community rules": [
    { heading: "Treat people respectfully", text: "Be constructive and civil. Harassment, hate speech, threats, targeted abuse and discrimination are not allowed." },
    { heading: "Keep the community useful", text: "Use the appropriate channels, stay reasonably on topic, and avoid spam, unsolicited advertising, repeated pings and disruptive self-promotion." },
    { heading: "Share safe and lawful material", text: "Do not post malware, credential theft, malicious links, doxxing, private information or content that violates another person's rights." },
    { heading: "Respect staff and moderation", text: "Follow moderator instructions, do not evade restrictions, and use the support or appeal process if you disagree with an action." },
    { heading: "Protect your account", text: "Never share bot tokens, OAuth secrets, passwords, recovery codes or private server data in public channels." }
  ],
  "Terms of use": [
    { heading: "Software license", text: "Programming Bot is open-source software distributed under the MIT License included in the repository. These website terms do not replace, narrow or override the MIT License for the software." },
    { heading: "Authorized use", text: "You must have permission to connect a Discord account, manage a server, install the bot or configure a dashboard instance. You are responsible for complying with Discord's terms and applicable law." },
    { heading: "Self-hosted operation", text: "Each operator controls their own bot process, dashboard API, hosting provider, database, backups, access policies and retention settings. The project maintainers do not operate a central dashboard service for independently hosted installations." },
    { heading: "Availability and warranty", text: "The software and project website are provided on an as-is and as-available basis, without warranties to the extent permitted by law. Operators must test changes and maintain backups before using them on important communities." },
    { heading: "Acceptable use", text: "Do not use the software to harass people, compromise accounts, evade platform safeguards, distribute malware or access servers and data without authorization." }
  ],
  "Privacy notice": [
    { heading: "Who operates this instance", text: "A self-hosted Programming Bot dashboard is operated by the person or organization that deploys it. That operator controls the API host, database, bot configuration and operational logs. Contact that operator for questions about a particular installation." },
    { heading: "Discord sign-in", text: "The dashboard requests Discord OAuth2 identify and guilds access. The backend receives your Discord user identifier, username and avatar information, and an OAuth access token used server-side to retrieve the servers you can manage. The access token is not sent to the browser." },
    { heading: "Sessions and security", text: "The dashboard uses an HttpOnly session cookie and a server-side session record. The current session store is in process memory, so restarting the API signs users out. Production deployments should use HTTPS and protect the backend environment secrets." },
    { heading: "Configuration history", text: "When an authorized user changes supported dashboard settings, the bot storage records the server identifier, actor's Discord user identifier, changed setting names and timestamp. It does not record OAuth tokens or secret values in this history." },
    { heading: "Bot data and hosting logs", text: "The bot may separately store moderation records, server settings, security events and Modmail data according to the features enabled by the operator. Hosting providers may process request and infrastructure logs. The operator must explain their own retention, backup and deletion practices to server members." },
    { heading: "External services", text: "Discord processes sign-in and Discord API requests under its own privacy terms. Cloudflare or another hosting provider may process traffic when used to host the frontend or API. This project does not add analytics or advertising trackers to the dashboard frontend." }
  ]
};

function LegalPage({ title, description }: { title: string; description: string }) {
  const sections = LEGAL_SECTIONS[title] ?? [];
  return <PublicLayout><main className="legal-page"><div className="eyebrow">PROGRAMMING BOT / PROJECT INFORMATION</div><h1>{title}</h1><p>{description}</p>{sections.map(section => <section className="legal-note" key={section.heading}><strong>{section.heading}</strong><p>{section.text}</p>{section.items && <ul>{section.items.map(item => <li key={item}>{item}</li>)}</ul>}</section>)}<p className="legal-disclaimer">For a self-hosted installation, the operator must adapt these notices to the actual hosting providers, enabled features, local laws and retention practices.</p><Link to="/" className="text-link">← Back to home</Link></main></PublicLayout>;
}

function Dashboard() {
  const [user, setUser] = useState<User | null>(null);
  const [guilds, setGuilds] = useState<Guild[]>([]);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [menuOpen, setMenuOpen] = useState(false);
  const [dark, setDark] = useState(true);
  const location = useLocation();

  useEffect(() => {
    let active = true;
    Promise.all([
      fetch("/api/v1/me", { credentials: "include" }),
      fetch("/api/v1/guilds", { credentials: "include" }),
      fetch("/api/v1/overview", { credentials: "include" })
    ]).then(async ([meResponse, guildResponse, overviewResponse]) => {
      if (meResponse.status === 401 || guildResponse.status === 401 || overviewResponse.status === 401) {
        window.location.assign("/login");
        return;
      }
      if (!meResponse.ok || !guildResponse.ok || !overviewResponse.ok) throw new Error("The dashboard could not load your account, server list or health status.");
      const me = await meResponse.json() as User;
      const servers = await guildResponse.json() as Guild[];
      const health = await overviewResponse.json() as Overview;
      if (active) { setUser(me); setGuilds(servers); setOverview(health); }
    }).catch((reason: Error) => { if (active) setError(reason.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function logout() {
    if (!user) return;
    await fetch("/auth/logout", { method: "POST", credentials: "include", headers: { "X-CSRF-Token": user.csrf_token } });
    window.location.assign("/");
  }

  return <div className={dark ? "dashboard-shell" : "dashboard-shell light"}>
    <aside className={menuOpen ? "sidebar open" : "sidebar"}><Link to="/" className="side-brand"><span className="brand-mark">P</span><span>Programming Bot<small>CONTROL CENTER</small></span></Link><div className="side-label">WORKSPACE</div><Link className={location.pathname === "/dashboard" ? "side-link active" : "side-link"} to="/dashboard"><LayoutDashboard size={17}/> Overview</Link><Link className={location.pathname === "/dashboard/servers" ? "side-link active" : "side-link"} to="/dashboard/servers" onClick={() => setMenuOpen(false)}><Server size={17}/> Servers</Link><Link className={location.pathname === "/dashboard/installations" ? "side-link active" : "side-link"} to="/dashboard/installations" onClick={() => setMenuOpen(false)}><Server size={17}/> Installations</Link><div className="side-link side-disabled" aria-disabled="true"><Shield size={17}/> Moderation & security <small>PHASE 2</small></div><div className="side-link side-disabled" aria-disabled="true"><Users size={17}/> Staff & permissions <small>PHASE 2</small></div><div className="side-bottom"><button className="side-link" onClick={() => setDark(!dark)}>{dark ? <Sun size={17}/> : <Moon size={17}/>} {dark ? "Light theme" : "Dark theme"}</button><button className="side-link" onClick={logout}>Sign out</button></div></aside>
    {menuOpen && <button className="mobile-scrim" aria-label="Close menu" onClick={() => setMenuOpen(false)}/>}
    <main className="dashboard-main"><header className="dash-top"><button className="icon-button mobile-menu" onClick={() => setMenuOpen(!menuOpen)} aria-label="Toggle navigation">{menuOpen ? <X/> : <Menu/>}</button><div><span className="breadcrumb">Workspace</span><span className="crumb-divider">/</span><strong>{location.pathname === "/dashboard" ? "Overview" : "Dashboard"}</strong></div><div className="profile">{user?.avatar && <img src={`https://cdn.discordapp.com/avatars/${user.id}/${user.avatar}.png?size=64`} alt=""/>}<span>{user?.username ?? "Loading account"}</span><button className="icon-button" aria-label="Account options" onClick={logout}><ChevronDown size={16}/></button></div></header>
      <section className="dash-content"><div className="page-heading"><div><div className="eyebrow">YOUR CONTROL CENTER</div><h1>{location.pathname === "/dashboard/servers" ? "Servers" : "Overview"}</h1><p>Monitor your bot and manage the communities you have access to.</p></div><span className="status-pill"><i/> Dashboard API</span></div>
      {error && <div className="alert" role="alert">{error}</div>}
      <div className="stats-grid"><Stat icon={<Activity/>} label="API status" value={loading ? "Checking…" : error ? "Attention" : overview?.api.status === "ready" ? "Connected" : "Unavailable"} note={overview ? "API uptime: " + overview.api.uptime_seconds + " seconds" : "Authenticated session"}/><Stat icon={<Server/>} label="Manageable servers" value={loading ? "—" : String(guilds.length)} note="Based on your Discord permissions"/><Stat icon={<Bot/>} label="Bot runtime" value={overview?.bot.status === "ready" ? "Online" : overview?.bot.status === "agent_connected" ? "Agent connected" : overview?.bot.status === "not_connected" ? "Not connected" : overview?.bot.status ?? "Checking…"} note={overview?.bot.metrics_available ? "Guilds: " + (overview.bot.guild_count ?? "—") + " · Shards: " + (overview.bot.active_shards ?? "—") + "/" + (overview.bot.shard_count ?? "—") + " · Latency: " + (overview.bot.latency_ms ?? "—") + " ms" : overview?.bot.status === "restricted" ? "Global metrics are restricted to the Bot Owner" : overview?.bot.status === "agent_connected" ? (overview.bot.connected_installations ?? 0) + " remote installation(s) connected" : "No bot runtime or remote agent is connected"}/></div>
      <div className="section-heading"><div><h2>Your servers</h2><p>Select a server to manage its bot settings.</p></div><span className="subtle-tag">{guilds.length} AVAILABLE</span></div>
      {loading ? <div className="empty-state">Loading your Discord servers…</div> : guilds.length ? <div className="server-grid">{guilds.map(guild => <Link className="server-card" key={guild.id} to={"/dashboard/servers/" + guild.id}><div className="server-avatar">{guild.icon ? <img src={`https://cdn.discordapp.com/icons/${guild.id}/${guild.icon}.png?size=96`} alt=""/> : guild.name.slice(0,1).toUpperCase()}</div><div className="server-info"><strong>{guild.name}</strong><small>{guild.owner ? "Server owner" : "Manage server permission"}</small></div><ArrowRight className="server-arrow" size={17}/></Link>)}</div> : <div className="empty-state"><Server size={25}/><strong>No manageable servers found</strong><p>Make sure you own a server or have the Manage Server permission, and that the bot is invited there.</p></div>}
      <div className="notice"><SlidersHorizontal size={18}/><span><strong>Phase 1 foundation</strong><br/>Server selection, AutoMod controls and configuration history are available now. Broader moderation, security and staff controls are planned for later approved phases.</span></div>
      </section>
      <DashboardFooter />
    </main>
  </div>;
}

function ServerDetail() {
  const { guildId = "" } = useParams();
  const [guild, setGuild] = useState<Guild | null>(null);
  const [serverSettings, setServerSettings] = useState<ServerSettings | null>(null);
  const [botStatus, setBotStatus] = useState<"loading" | "installed" | "agent_offline" | "not_installed" | "not_configured" | "unavailable">("loading");
  const [error, setError] = useState("");
  const [csrfToken, setCsrfToken] = useState("");
  const [history, setHistory] = useState<Array<{ actor_id: string; changed_fields: string[]; timestamp?: string }>>([]);
  const [savingFeature, setSavingFeature] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const encodedId = encodeURIComponent(guildId);
        const [guildResponse, botResponse, settingsResponse, meResponse, historyResponse] = await Promise.all([
          fetch("/api/v1/guilds/" + encodedId, { credentials: "include" }),
          fetch("/api/v1/guilds/" + encodedId + "/bot-status", { credentials: "include" }),
          fetch("/api/v1/guilds/" + encodedId + "/settings", { credentials: "include" }),
          fetch("/api/v1/me", { credentials: "include" }),
          fetch("/api/v1/guilds/" + encodedId + "/settings/history", { credentials: "include" })
        ]);
        if ([guildResponse, botResponse, settingsResponse, meResponse, historyResponse].some(response => response.status === 401)) {
          window.location.assign("/login");
          return;
        }
        if (guildResponse.status === 404) throw new Error("This server is no longer available to your Discord account.");
        if (!guildResponse.ok) throw new Error("Server permissions could not be verified.");
        const server = await guildResponse.json() as Guild;
        const status = botResponse.ok ? await botResponse.json() as { status: string } : { status: "unavailable" };
        const configuration = settingsResponse.ok ? await settingsResponse.json() as ServerSettings : null;
        const account = meResponse.ok ? await meResponse.json() as { csrf_token: string } : null;
        const audit = historyResponse.ok ? await historyResponse.json() as Array<{ actor_id: string; changed_fields: string[]; timestamp?: string }> : [];
        if (active) {
          setGuild(server);
          setServerSettings(configuration);
          setCsrfToken(account?.csrf_token ?? "");
          setHistory(audit);
          setBotStatus(["installed", "agent_offline", "not_installed", "not_configured"].includes(status.status)
            ? status.status as "installed" | "agent_offline" | "not_installed" | "not_configured"
            : "unavailable");
        }
      } catch (reason) {
        if (active) setError(reason instanceof Error ? reason.message : "The server could not be loaded.");
      }
    }
    void load();
    return () => { active = false; };
  }, [guildId]);

  async function updateAutomod(feature: string, enabled: boolean) {
    if (!csrfToken || savingFeature) return;
    setSavingFeature(feature);
    setError("");
    try {
      const response = await fetch("/api/v1/guilds/" + encodeURIComponent(guildId) + "/settings", {
        method: "PUT",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
        body: JSON.stringify({ automod: { [feature]: enabled } })
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail ?? "The setting could not be saved.");
      }
      setServerSettings(current => current ? {
        ...current, automod: { ...current.automod, [feature]: enabled }
      } : current);
      const auditResponse = await fetch("/api/v1/guilds/" + encodeURIComponent(guildId) + "/settings/history", { credentials: "include" });
      if (auditResponse.ok) setHistory(await auditResponse.json());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The setting could not be saved.");
    } finally {
      setSavingFeature(null);
    }
  }

  return <div className="dashboard-shell"><aside className="sidebar"><Link to="/dashboard" className="side-brand"><span className="brand-mark">P</span><span>Programming Bot<small>CONTROL CENTER</small></span></Link><div className="side-label">WORKSPACE</div><Link className="side-link" to="/dashboard"><LayoutDashboard size={17}/> Overview</Link><Link className="side-link active" to="/dashboard/servers"><Server size={17}/> Servers</Link></aside><main className="dashboard-main"><header className="dash-top"><Link to="/dashboard/servers" className="text-link">← All servers</Link><strong>Server details</strong></header><section className="dash-content"><div className="page-heading"><div><div className="eyebrow">SERVER MANAGEMENT</div><h1>{guild?.name ?? "Server details"}</h1><p>Access is checked against your current Discord permissions.</p></div></div>{error && <div className="alert" role="alert">{error}</div>}{guild && <div className="stats-grid"><Stat icon={<Server/>} label="Discord access" value={guild.owner ? "Server owner" : "Manage Server"} note="Permission verified for this request"/><Stat icon={<Bot/>} label="Bot installation" value={botStatus === "loading" ? "Checking…" : botStatus.replaceAll("_", " ")} note={botStatus === "agent_offline" ? "This server is mapped to an installation, but its agent is currently offline." : botStatus === "not_configured" ? "No remote agent or central bot credential is configured." : "Checked through the connected bot agent or private bot API credential."}/></div>}{serverSettings && <><div className="section-heading"><div><h2>Configuration snapshot</h2><p>Read-only view of the bot current server settings.</p></div></div><div className="stats-grid"><Stat icon={<Shield/>} label="AutoMod features" value={Object.values(serverSettings.automod ?? {}).filter(Boolean).length + " enabled"} note={Object.keys(serverSettings.automod ?? {}).length + " configured features"}/><Stat icon={<Users/>} label="Staff role" value={serverSettings.staff_role ? "Configured" : "Not configured"} note="Role assignment from bot settings"/><Stat icon={<SlidersHorizontal/>} label="Security policy" value={serverSettings.security ? "Configured" : "Default"} note="Current stored server policy"/></div><div className="section-heading"><div><h2>AutoMod controls</h2><p>Toggle supported protections. Changes are saved immediately and recorded.</p></div></div><div className="stats-grid">{Object.entries(serverSettings.automod ?? {}).map(([feature, enabled]) => <label className="stat-card" key={feature} style={{ display: "flex", flexDirection: "row", alignItems: "center", gap: 12 }}><input type="checkbox" checked={Boolean(enabled)} disabled={!csrfToken || savingFeature !== null} onChange={event => void updateAutomod(feature, event.target.checked)} aria-label={"Enable " + feature}/><span>{feature.replaceAll("_", " ")}</span><small>{savingFeature === feature ? "Saving…" : enabled ? "Enabled" : "Disabled"}</small></label>)}</div><div className="section-heading"><div><h2>Configuration history</h2><p>Recent dashboard changes for this server.</p></div></div>{history.length ? <div className="stats-grid">{history.map((event, index) => <article className="stat-card" key={event.timestamp ?? index}><strong>{event.changed_fields.join(", ")}</strong><small>By Discord user {event.actor_id}</small><small>{event.timestamp ? new Date(event.timestamp).toLocaleString() : "Recorded change"}</small></article>)}</div> : <div className="empty-state">No dashboard configuration changes recorded yet.</div>}</>}<div className="notice"><Shield size={18}/><span><strong>Protected server access</strong><br/>The API rechecks your Discord permissions before returning server information. Bot credentials are never sent to the browser.</span></div></section><DashboardFooter /></main></div>;
}
function Stat({ icon, label, value, note }: { icon: React.ReactNode; label: string; value: string; note: string }) {
  return <article className="stat-card"><div className="stat-icon">{icon}</div><span>{label}</span><strong>{value}</strong><small>{note}</small></article>;
}

export default function App() {
  return <Routes><Route path="/" element={<Landing/>}/><Route path="/login" element={<Login/>}/><Route path="/dashboard" element={<Dashboard/>}/><Route path="/dashboard/servers" element={<Dashboard/>}/><Route path="/dashboard/installations" element={<Installations/>}/><Route path="/dashboard/servers/:guildId" element={<ServerDetail/>}/><Route path="/rules" element={<LegalPage title="Community rules" description="Guidelines for participating in the Programming Bot community."/>}/><Route path="/terms" element={<LegalPage title="Terms of use" description="Terms for using the hosted project services."/>}/><Route path="/legal" element={<LegalPage title="Legal notice" description="Project independence, third-party trademark attribution and limitations."/>}/><Route path="/legal/privacy" element={<LegalPage title="Privacy notice" description="How a self-hosted dashboard handles authentication and account information."/>}/><Route path="*" element={<PublicLayout><main className="center-page"><div className="login-card"><h1>Page not found</h1><Link to="/" className="text-link">Return home</Link></div></main></PublicLayout>}/></Routes>;
}