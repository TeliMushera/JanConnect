import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  CheckCircle2,
  Circle,
  FileText,
  Megaphone,
  Send,
  Upload,
  UserPlus,
  Users,
  Layers,
  ShieldCheck,
} from "lucide-react";
import { api } from "../services/api";

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

function statusClass(status = "") {
  return `status-badge status-${status.toLowerCase().replaceAll(" ", "-")}`;
}

const STATUS_ORDER = ["Draft", "In Review", "Approved", "Scheduled", "Running", "Completed", "Failed"];

export default function Dashboard() {
  const user = JSON.parse(localStorage.getItem("user") || "null");
  const isAdmin = user?.role?.trim().toLowerCase() === "admin";

  const [loading, setLoading] = useState(true);
  const [audience, setAudience] = useState({ total_members: 0, by_language: {}, by_channel: {} });
  const [segmentTotal, setSegmentTotal] = useState(0);
  const [campaigns, setCampaigns] = useState([]);
  const [templateTotal, setTemplateTotal] = useState(0);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    let active = true;

    async function load() {
      const results = await Promise.allSettled([
        api.get("/api/audience/stats"),
        api.get("/api/segments/", { params: { page: 1, page_size: 1 } }),
        api.get("/api/campaigns/"),
        api.get("/api/templates/"),
      ]);

      if (!active) return;

      const [aud, seg, camp, temp] = results;

      if (aud.status === "fulfilled") setAudience(aud.value.data);
      if (seg.status === "fulfilled") {
        const data = seg.value.data;
        setSegmentTotal(Array.isArray(data) ? data.length : (data?.total ?? 0));
      }
      if (camp.status === "fulfilled" && Array.isArray(camp.value.data)) {
        setCampaigns(camp.value.data);
      }
      if (temp.status === "fulfilled" && Array.isArray(temp.value.data)) {
        setTemplateTotal(temp.value.data.length);
      }

      setOffline(results.every((r) => r.status === "rejected"));
      setLoading(false);
    }

    load();
    return () => {
      active = false;
    };
  }, []);

  const languages = Object.entries(audience.by_language || {})
    .map(([name, count]) => ({ name: name || "Not set", count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 6);
  const maxLanguage = Math.max(1, ...languages.map((l) => l.count));

  const statusCounts = STATUS_ORDER.map((status) => ({
    status,
    count: campaigns.filter((c) => c.status === status).length,
  })).filter((s) => s.count > 0);

  const recent = campaigns.slice(0, 5);

  const stats = [
    { label: "Audience members", value: audience.total_members ?? 0, icon: Users, tone: "violet", to: "/dashboard/audience" },
    { label: "Segments", value: segmentTotal, icon: Layers, tone: "teal", to: "/dashboard/segments" },
    { label: "Campaigns", value: campaigns.length, icon: Megaphone, tone: "gold", to: "/dashboard/campaigns" },
    { label: "Templates", value: templateTotal, icon: FileText, tone: "rose", to: "/dashboard/templates" },
  ];

  const steps = [
    { title: "Add your audience", text: "Add people one by one or bulk-import a CSV file.", done: (audience.total_members ?? 0) > 0, to: "/dashboard/audience" },
    { title: "Create a segment", text: "Group people with filter rules like language and city.", done: segmentTotal > 0, to: "/dashboard/segments" },
    { title: "Save a template", text: "Write a reusable message with {name} and {area}.", done: templateTotal > 0, to: "/dashboard/templates" },
    { title: "Plan a campaign", text: "Use the wizard to pick segments, channels and dates.", done: campaigns.length > 0, to: "/dashboard/campaigns" },
  ];
  const doneCount = steps.filter((s) => s.done).length;

  const actions = [
    { to: "/dashboard/audience", label: "Add audience", icon: UserPlus },
    { to: "/dashboard/audience", label: "Bulk upload", icon: Upload },
    { to: "/dashboard/campaigns", label: "New campaign", icon: Send },
    ...(isAdmin ? [{ to: "/dashboard/users", label: "Manage users", icon: ShieldCheck }] : []),
  ];

  const today = new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" });

  return (
    <div className="dash">
      <section className="dash-hero">
        <div className="dash-hero-copy">
          <p className="dash-eyebrow">{today}</p>
          <h1>
            {greeting()}, {user?.name?.split(" ")[0] || "there"}
          </h1>
          <p>Here is what is happening across your audience and campaigns today.</p>
          <div className="dash-hero-actions">
            {actions.map(({ to, label, icon: Icon }) => (
              <Link key={label} to={to} className="dash-chip">
                <Icon size={16} /> {label}
              </Link>
            ))}
          </div>
        </div>
        <div className="dash-hero-progress" aria-label={`${doneCount} of ${steps.length} setup steps done`}>
          <strong>{doneCount}/{steps.length}</strong>
          <span>setup steps done</span>
          <div className="dash-progress-track">
            <div style={{ width: `${(doneCount / steps.length) * 100}%` }} />
          </div>
        </div>
      </section>

      {offline && !loading && (
        <div className="dash-alert">
          Could not reach the server. Make sure the backend is running on port 8000.
        </div>
      )}

      <section className="dash-stats">
        {stats.map(({ label, value, icon: Icon, tone, to }) => (
          <Link to={to} className={`dash-stat dash-tone-${tone}`} key={label}>
            <span className="dash-stat-icon"><Icon size={22} /></span>
            <div>
              {loading ? <span className="dash-skeleton" /> : <strong>{value}</strong>}
              <small>{label}</small>
            </div>
            <ArrowRight size={16} className="dash-stat-arrow" />
          </Link>
        ))}
      </section>

      <div className="dash-columns">
        <section className="dash-panel">
          <div className="dash-panel-head">
            <h2>Recent campaigns</h2>
            <Link to="/dashboard/campaigns">View all <ArrowRight size={14} /></Link>
          </div>

          {loading ? (
            <div className="dash-skeleton-list"><span /><span /><span /></div>
          ) : recent.length === 0 ? (
            <div className="dash-empty">
              <Megaphone size={30} />
              <p>No campaigns yet.</p>
              <Link to="/dashboard/campaigns" className="button-primary">Create your first campaign</Link>
            </div>
          ) : (
            <ul className="dash-list">
              {recent.map((c) => (
                <li key={c.id}>
                  <div>
                    <strong>{c.title}</strong>
                    <small>{c.campaign_type} · Priority {c.priority}</small>
                  </div>
                  <span className={statusClass(c.status)}>{c.status}</span>
                </li>
              ))}
            </ul>
          )}

          {statusCounts.length > 0 && (
            <div className="dash-status-row">
              {statusCounts.map(({ status, count }) => (
                <span key={status} className={statusClass(status)}>{status} · {count}</span>
              ))}
            </div>
          )}
        </section>

        <section className="dash-panel">
          <div className="dash-panel-head">
            <h2>Getting started</h2>
            <span className="dash-muted">{doneCount} of {steps.length}</span>
          </div>
          <ol className="dash-steps">
            {steps.map((s) => (
              <li key={s.title} className={s.done ? "is-done" : ""}>
                <span className="dash-step-mark">
                  {s.done ? <CheckCircle2 size={22} /> : <Circle size={22} />}
                </span>
                <div>
                  <strong>{s.title}</strong>
                  <small>{s.text}</small>
                </div>
                <Link to={s.to} className="dash-step-link" aria-label={`Go to ${s.title}`}>
                  <ArrowRight size={16} />
                </Link>
              </li>
            ))}
          </ol>
        </section>
      </div>

      <section className="dash-panel">
        <div className="dash-panel-head">
          <h2>Audience by language</h2>
          <Link to="/dashboard/audience">Manage audience <ArrowRight size={14} /></Link>
        </div>
        {loading ? (
          <div className="dash-skeleton-list"><span /><span /></div>
        ) : languages.length === 0 ? (
          <p className="dash-muted">Add audience members to see the language split.</p>
        ) : (
          <div className="dash-bars">
            {languages.map((l) => (
              <div className="dash-bar-row" key={l.name}>
                <span>{l.name}</span>
                <div className="dash-bar-track">
                  <div style={{ width: `${(l.count / maxLanguage) * 100}%` }} />
                </div>
                <strong>{l.count}</strong>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}