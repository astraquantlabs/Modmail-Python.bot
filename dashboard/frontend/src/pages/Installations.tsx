import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, KeyRound, Plus, RefreshCw, Server, Shield, Trash2 } from "lucide-react";

type Installation = {
  installation_id: string;
  status: "active" | "revoked";
  created_at: number;
  connected?: boolean;
  last_seen?: number | null;
};

type CreatedCredential = {
  installation_id: string;
  agent_token: string;
};

export default function Installations() {
  const [items, setItems] = useState<Installation[]>([]);
  const [csrf, setCsrf] = useState("");
  const [credential, setCredential] = useState<CreatedCredential | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [meResponse, listResponse] = await Promise.all([
        fetch("/api/v1/me", { credentials: "include" }),
        fetch("/api/v1/installations", { credentials: "include" })
      ]);
      if (meResponse.status === 401 || listResponse.status === 401) {
        window.location.assign("/login");
        return;
      }
      if (!meResponse.ok || !listResponse.ok) throw new Error("Installations could not be loaded.");
      const me = await meResponse.json() as { csrf_token: string };
      const installations = await listResponse.json() as Installation[];
      setCsrf(me.csrf_token);
      setItems(installations);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Installations could not be loaded.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, []);

  async function mutate(url: string, method: "POST" | "DELETE") {
    if (!csrf || busy) return;
    setBusy(true);
    setError("");
    setCredential(null);
    try {
      const response = await fetch(url, {
        method,
        credentials: "include",
        headers: { "X-CSRF-Token": csrf }
      });
      if (!response.ok && response.status !== 204) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail ?? "The installation request failed.");
      }
      if (method === "POST") setCredential(await response.json() as CreatedCredential);
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The installation request failed.");
    } finally {
      setBusy(false);
    }
  }

  return <div className="dashboard-shell">
    <aside className="sidebar">
      <Link to="/dashboard" className="side-brand"><span className="brand-mark">P</span><span>Programming Bot<small>CONTROL CENTER</small></span></Link>
      <div className="side-label">WORKSPACE</div>
      <Link className="side-link" to="/dashboard"><Server size={17}/> Overview</Link>
      <Link className="side-link" to="/dashboard/servers"><Server size={17}/> Servers</Link>
      <Link className="side-link active" to="/dashboard/installations"><KeyRound size={17}/> Installations</Link>
      <div className="side-bottom"><Link className="side-link" to="/dashboard"><ArrowLeft size={17}/> Back to dashboard</Link></div>
    </aside>
    <main className="dashboard-main">
      <header className="dash-top"><div><span className="breadcrumb">Workspace</span><span className="crumb-divider">/</span><strong>Installations</strong></div><span className="status-pill"><i/> Secure agent setup</span></header>
      <section className="dash-content">
        <div className="page-heading"><div><div className="eyebrow">MULTI-HOST CONTROL PLANE</div><h1>Bot installations</h1><p>Connect bot processes running on different hosting providers to this dashboard.</p></div><button className="button button-primary" disabled={busy || loading} onClick={() => void mutate("/api/v1/installations", "POST")}><Plus size={16}/> Register installation</button></div>
        {error && <div className="alert" role="alert">{error}</div>}
        {credential && <div className="notice" role="status"><KeyRound size={18}/><span><strong>Save this agent token now — it is shown only once.</strong><br/>Installation ID: <code>{credential.installation_id}</code><br/><code className="agent-token">{credential.agent_token}</code><br/>Add this token as DASHBOARD_AGENT_TOKEN on the bot host. Never publish it.</span></div>}
        <div className="section-heading"><div><h2>Registered installations</h2><p>Only installations owned by your signed-in Discord account appear here.</p></div><button className="icon-button" onClick={() => void load()} aria-label="Refresh installations"><RefreshCw size={16}/></button></div>
        {loading ? <div className="empty-state">Loading installations…</div> : items.length ? <div className="server-grid">{items.map(item => <article className="server-card installation-card" key={item.installation_id}><div className="server-avatar"><Server size={20}/></div><div className="server-info"><strong>{item.installation_id}</strong><small>{new Date(item.created_at * 1000).toLocaleString()}</small><small>{item.status === "active" ? "Active" : "Revoked"} · {item.connected ? "Agent connected" : "Agent offline"}</small>{item.last_seen && <small>Last heartbeat: {new Date(item.last_seen * 1000).toLocaleString()}</small>}</div><div className="installation-actions">{item.status === "active" && <><button className="icon-button" title="Rotate credential" aria-label={"Rotate " + item.installation_id} disabled={busy} onClick={() => void mutate("/api/v1/installations/" + encodeURIComponent(item.installation_id) + "/rotate", "POST")}><RefreshCw size={15}/></button><button className="icon-button" title="Revoke installation" aria-label={"Revoke " + item.installation_id} disabled={busy} onClick={() => void mutate("/api/v1/installations/" + encodeURIComponent(item.installation_id), "DELETE")}><Trash2 size={15}/></button></>}</div></article>)}</div> : <div className="empty-state"><Shield size={24}/><strong>No installations registered</strong><p>Register one installation for each independently hosted bot process.</p></div>}
        <div className="notice"><Shield size={18}/><span><strong>Security model</strong><br/>Agent tokens are stored as hashes, returned only during registration or rotation, and never placed in a URL. The agent makes an outbound WebSocket connection, so the bot host does not need an inbound public port. The agent supports signed heartbeats and allowlisted health/settings/history operations. It does not execute arbitrary code or arbitrary Discord commands.</span></div>
        <p className="text-link"><Link to="/dashboard">Return to overview</Link> · <a href="https://github.com/astraquantlabs/Modmail-Python.bot/blob/feature/universal-dashboard-control-plane/dashboard/AGENT_SETUP.md">Agent setup guide</a></p>
      </section>
    </main>
  </div>;
}
