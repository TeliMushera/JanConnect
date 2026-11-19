import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  FileText,
  Megaphone,
  Send,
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

const LANGUAGE_COLORS = ["#6254d8", "#168b79", "#df8a15", "#d34d77", "#3980c5", "#8791a8"];
const STATUS_COLORS = {
  Draft: "#8791a8",
  "In Review": "#d28a16",
  Approved: "#168b79",
  Scheduled: "#6254d8",
  Running: "#25976e",
  Completed: "#3980c5",
  Failed: "#d34d4d",
};

function DonutChart({ items, selectedKey, onSelect, total, centerLabel, label }) {
  const [hoveredKey, setHoveredKey] = useState("");
  const radius = 72;
  const circumference = 2 * Math.PI * radius;
  const chartItems = items.filter((item) => item.count > 0);
  const segments = chartItems.reduce((result, item) => {
    const previous = result[result.length - 1];
    const length = (item.count / Math.max(total, 1)) * circumference;
    const offset = previous ? previous.offset + previous.length : 0;
    return [...result, { ...item, length, offset }];
  }, []);
  const hovered = chartItems.find((item) => item.key === hoveredKey);

  return (
    <svg
      className="dash-donut"
      viewBox="0 0 200 200"
      role="group"
      aria-label={label}
    >
      <circle className="dash-donut-track" cx="100" cy="100" r={radius} />
      {segments.map((item) => (
        <circle
          key={item.key}
          className={`dash-donut-segment ${selectedKey === item.key ? "is-selected" : ""}`}
          cx="100"
          cy="100"
          r={radius}
          stroke={item.color}
          strokeDasharray={`${item.length} ${circumference - item.length}`}
          strokeDashoffset={-item.offset}
          role="button"
          tabIndex="0"
          aria-label={`${item.label}: ${item.count}`}
          aria-pressed={selectedKey === item.key}
          onClick={() => onSelect(item.key)}
          onMouseEnter={() => setHoveredKey(item.key)}
          onMouseLeave={() => setHoveredKey("")}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              onSelect(item.key);
            }
          }}
        />
      ))}
      <text className="dash-donut-total" x="100" y="96" textAnchor="middle">
        {hovered ? hovered.count : total}
      </text>
      <text className="dash-donut-caption" x="100" y="118" textAnchor="middle">
        {hovered ? hovered.label : centerLabel}
      </text>
    </svg>
  );
}

export default function Dashboard() {
  const user = JSON.parse(localStorage.getItem("user") || "null");
  const isAdmin = user?.role?.trim().toLowerCase() === "admin";

  const [loading, setLoading] = useState(true);
  const [audience, setAudience] = useState({ total_members: 0, by_language: {}, by_channel: {} });
  const [segmentTotal, setSegmentTotal] = useState(0);
  const [campaigns, setCampaigns] = useState([]);
  const [templateTotal, setTemplateTotal] = useState(0);
  const [offline, setOffline] = useState(false);
  const [loadErrors, setLoadErrors] = useState([]);
  const [selectedLanguage, setSelectedLanguage] = useState("");
  const [selectedCampaignStatus, setSelectedCampaignStatus] = useState("");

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
      const requestLabels = ["audience", "segments", "campaigns", "templates"];
      setLoadErrors(
        results.flatMap((result, index) =>
          result.status === "rejected" ? [requestLabels[index]] : [],
        ),
      );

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

  const allLanguages = Object.entries(audience.by_language || {})
    .map(([name, count]) => ({ name: name || "Not set", count }))
    .sort((a, b) => b.count - a.count)
    .filter((language) => language.count > 0);
  const displayedLanguages = allLanguages.slice(0, 5);
  if (allLanguages.length > 5) {
    displayedLanguages.push({
      name: "Other",
      count: allLanguages.slice(5).reduce((sum, language) => sum + language.count, 0),
    });
  }
  const languageTotal = allLanguages.reduce((sum, language) => sum + language.count, 0);
  const languageChartItems = displayedLanguages.map((language, index) => ({
    key: language.name,
    label: language.name,
    count: language.count,
    color: LANGUAGE_COLORS[index % LANGUAGE_COLORS.length],
  }));
  const languageSelection = languageChartItems.find(
    (language) => language.key === selectedLanguage,
  ) || languageChartItems[0];

  const campaignStatuses = STATUS_ORDER.map((status) => ({
    status,
    count: campaigns.filter((campaign) => campaign.status === status).length,
    color: STATUS_COLORS[status],
  }));
  const campaignStatusChartItems = campaignStatuses.map((status) => ({
    key: status.status,
    label: status.status,
    count: status.count,
    color: status.color,
  }));
  const campaignStatusSelection = campaignStatusChartItems.find(
    (status) => status.key === selectedCampaignStatus,
  ) || campaignStatusChartItems.find((status) => status.count > 0);
  const matchingStatusCampaigns = campaigns
    .filter((campaign) => campaign.status === campaignStatusSelection?.key)
    .slice(0, 4);

  const recent = [...campaigns]
    .sort((left, right) => {
      const leftDate = Date.parse(left.updated_at || left.created_at || "");
      const rightDate = Date.parse(right.updated_at || right.created_at || "");
      return (Number.isNaN(rightDate) ? 0 : rightDate) - (Number.isNaN(leftDate) ? 0 : leftDate);
    })
    .slice(0, 5);
  const activeCampaignCount = campaigns.filter((campaign) =>
    ["Scheduled", "Running"].includes(campaign.status),
  ).length;
  const reviewCount = campaigns.filter((campaign) => campaign.status === "In Review").length;
  const attentionItems = [
    {
      status: "Failed",
      title: "Failed campaigns",
      description: "Check what prevented these campaigns from progressing.",
      icon: AlertTriangle,
    },
    {
      status: "In Review",
      title: "Waiting for review",
      description: "Review and approve content before it can be scheduled.",
      icon: ShieldCheck,
    },
    {
      status: "Draft",
      title: "Draft campaigns",
      description: "Continue building content or finish campaign details.",
      icon: FileText,
    },
  ]
    .map((item) => ({
      ...item,
      count: campaigns.filter((campaign) => campaign.status === item.status).length,
    }))
    .filter((item) => item.count > 0);

  const stats = [
    { label: "Audience members", value: loadErrors.includes("audience") ? "—" : audience.total_members ?? 0, icon: Users, tone: "violet", to: "/dashboard/audience" },
    { label: "Segments", value: loadErrors.includes("segments") ? "—" : segmentTotal, icon: Layers, tone: "teal", to: "/dashboard/segments" },
    { label: "Campaigns", value: loadErrors.includes("campaigns") ? "—" : campaigns.length, icon: Megaphone, tone: "gold", to: "/dashboard/campaigns" },
    { label: "Templates", value: loadErrors.includes("templates") ? "—" : templateTotal, icon: FileText, tone: "rose", to: "/dashboard/templates" },
  ];

  const actions = [
    { to: "/dashboard/audience", label: "Add audience", icon: UserPlus },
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
          <p>
            {loading
              ? "Your audience and campaign activity at a glance."
              : loadErrors.includes("audience") || loadErrors.includes("campaigns")
                ? "Some activity totals could not be loaded."
                : `${audience.total_members ?? 0} audience members · ${activeCampaignCount} active or scheduled campaigns · ${reviewCount} awaiting review.`}
          </p>
          <div className="dash-hero-actions">
            {actions.map(({ to, label, icon: Icon }) => (
              <Link key={label} to={to} className="dash-chip">
                <Icon size={16} /> {label}
              </Link>
            ))}
          </div>
        </div>
        <div className="dash-hero-summary">
          <div>
            <span className="dash-summary-icon"><Megaphone size={18} /></span>
            <span><strong>{loading || loadErrors.includes("campaigns") ? "—" : activeCampaignCount}</strong><small>Active or scheduled</small></span>
          </div>
          <div>
            <span className="dash-summary-icon dash-summary-review"><ShieldCheck size={18} /></span>
            <span><strong>{loading || loadErrors.includes("campaigns") ? "—" : reviewCount}</strong><small>Awaiting review</small></span>
          </div>
        </div>
      </section>

      {offline && !loading && (
        <div className="dash-alert">
          Could not reach the server. Make sure the backend is running on port 8000.
        </div>
      )}
      {!offline && !loading && loadErrors.length > 0 && (
        <div className="dash-alert" role="status">
          Could not load {loadErrors.join(", ")} data. Refresh the page to try again.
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
          ) : loadErrors.includes("campaigns") ? (
            <p className="dash-muted">Campaign data could not be loaded.</p>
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

        </section>

        <section className="dash-panel dash-attention-panel">
          <div className="dash-panel-head">
            <h2>Needs attention</h2>
            <Link to="/dashboard/campaigns">Campaigns <ArrowRight size={14} /></Link>
          </div>
          {loading ? (
            <div className="dash-skeleton-list"><span /><span /></div>
          ) : loadErrors.includes("campaigns") ? (
            <p className="dash-muted">Campaign data could not be loaded.</p>
          ) : attentionItems.length ? (
            <ul className="dash-attention-list">
              {attentionItems.map(({ status, title, description, count, icon: Icon }) => (
                <li key={status}>
                  <span className={`dash-attention-icon dash-attention-${status.toLowerCase().replaceAll(" ", "-")}`}>
                    <Icon size={18} />
                  </span>
                  <div>
                    <strong>{title}</strong>
                    <small>{description}</small>
                  </div>
                  <span className="dash-attention-count">{count}</span>
                  <Link to="/dashboard/campaigns" aria-label={`View ${title}`}>
                    <ArrowRight size={16} />
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <div className="dash-clear-state">
              <div className="dash-clear-art" aria-hidden="true">
                <span className="dash-clear-orbit dash-clear-orbit-one" />
                <span className="dash-clear-orbit dash-clear-orbit-two" />
                <span className="dash-clear-icon"><CheckCircle2 size={32} /></span>
                <span className="dash-clear-spark"><ShieldCheck size={15} /></span>
              </div>
              <div className="dash-clear-copy">
                <strong>Nothing needs attention</strong>
                <p>There are no failed, in-review, or draft campaigns right now.</p>
              </div>
            </div>
          )}
          {!loading && attentionItems.length > 0 && (
            <div className="dash-attention-footer">
              <span className="dash-attention-footer-mark" aria-hidden="true">
                <ShieldCheck size={24} />
              </span>
              <span>
                <strong>Every message, checked</strong>
                <small>Keep reviews moving before scheduled delivery.</small>
              </span>
            </div>
          )}
        </section>
      </div>

      <section className="dash-panel dash-chart-panel">
        <div className="dash-panel-head">
          <div>
            <h2>Audience language mix</h2>
            <p className="dash-panel-subtitle">Plan messages around the languages your audience uses.</p>
          </div>
          <Link to="/dashboard/audience">Manage audience <ArrowRight size={14} /></Link>
        </div>
        {loading ? (
          <div className="dash-skeleton-list"><span /><span /></div>
        ) : loadErrors.includes("audience") ? (
          <p className="dash-muted">Audience language data could not be loaded.</p>
        ) : languageChartItems.length === 0 ? (
          <p className="dash-muted">Add audience members to see the language split.</p>
        ) : (
          <div className="dash-chart-layout">
            <DonutChart
              items={languageChartItems}
              selectedKey={languageSelection?.key}
              onSelect={setSelectedLanguage}
              total={languageTotal}
              centerLabel="people"
              label="Audience members grouped by preferred language"
            />
            <div className="dash-chart-detail">
              <p className="dash-chart-summary">
                {languageSelection
                  ? `${languageSelection.count} ${languageSelection.count === 1 ? "person" : "people"} prefer ${languageSelection.label}.`
                  : "Select a language to see its audience share."}
              </p>
              <div className="dash-chart-legend">
                {languageChartItems.map((language) => (
                  <button
                    className={`dash-legend-item ${languageSelection?.key === language.key ? "is-selected" : ""}`}
                    key={language.key}
                    type="button"
                    aria-pressed={languageSelection?.key === language.key}
                    onClick={() => setSelectedLanguage(language.key)}
                  >
                    <span style={{ "--legend-color": language.color }} />
                    <strong>{language.label}</strong>
                    <small>{language.count} · {languageTotal ? Math.round((language.count / languageTotal) * 100) : 0}%</small>
                  </button>
                ))}
              </div>
              {languageSelection?.key !== "Other" && languageSelection && (
                <Link
                  className="dash-chart-link"
                  to={`/dashboard/audience?language=${encodeURIComponent(languageSelection.key)}`}
                >
                  View {languageSelection.label} audience <ArrowRight size={14} />
                </Link>
              )}
            </div>
          </div>
        )}
      </section>

      <section className="dash-panel dash-chart-panel dash-pipeline-panel">
        <div className="dash-panel-head">
          <div>
            <h2>Campaign pipeline</h2>
            <p className="dash-panel-subtitle">A quick count of campaigns at each stage.</p>
          </div>
          <span className="dash-muted">
            {loadErrors.includes("campaigns") ? "—" : campaigns.length} total
          </span>
        </div>
        {loading ? (
          <div className="dash-skeleton-list"><span /><span /></div>
        ) : loadErrors.includes("campaigns") ? (
          <p className="dash-muted">Campaign data could not be loaded.</p>
        ) : campaigns.length ? (
          <div className="dash-chart-layout dash-campaign-chart-layout">
            <DonutChart
              items={campaignStatusChartItems}
              selectedKey={campaignStatusSelection?.key}
              onSelect={setSelectedCampaignStatus}
              total={campaigns.length}
              centerLabel="campaigns"
              label="Campaigns grouped by workflow status"
            />
            <div className="dash-chart-detail">
              <p className="dash-chart-summary">
                {campaignStatusSelection
                  ? `${campaignStatusSelection.count} ${campaignStatusSelection.count === 1 ? "campaign" : "campaigns"} ${campaignStatusSelection.count === 1 ? "is" : "are"} ${campaignStatusSelection.label.toLowerCase()}.`
                  : "No campaign statuses to show."}
              </p>
              <div className="dash-chart-legend">
                {campaignStatusChartItems.map((status) => (
                  <button
                    className={`dash-legend-item ${campaignStatusSelection?.key === status.key ? "is-selected" : ""} ${status.count === 0 ? "is-empty" : ""}`}
                    key={status.key}
                    type="button"
                    disabled={status.count === 0}
                    aria-pressed={campaignStatusSelection?.key === status.key}
                    onClick={() => setSelectedCampaignStatus(status.key)}
                  >
                    <span style={{ "--legend-color": status.color }} />
                    <strong>{status.label}</strong>
                    <small>{status.count}</small>
                  </button>
                ))}
              </div>
              <div className="dash-chart-results">
                {matchingStatusCampaigns.length ? (
                  matchingStatusCampaigns.map((campaign) => (
                    <div className="dash-chart-campaign" key={campaign.id}>
                      <span>
                        <strong>{campaign.title}</strong>
                        <small>{campaign.campaign_type}</small>
                      </span>
                      <span className={statusClass(campaign.status)}>{campaign.status}</span>
                    </div>
                  ))
                ) : (
                  <p className="dash-muted">No campaigns in this stage.</p>
                )}
              </div>
              {campaignStatusSelection && (
                <Link
                  className="dash-chart-link"
                  to={`/dashboard/campaigns?status=${encodeURIComponent(campaignStatusSelection.key)}`}
                >
                  View {campaignStatusSelection.label.toLowerCase()} campaigns <ArrowRight size={14} />
                </Link>
              )}
            </div>
          </div>
        ) : (
          <div className="dash-empty">
            <CalendarDays size={28} />
            <p>Create a campaign to start tracking its progress here.</p>
            <Link to="/dashboard/campaigns" className="button-primary">Plan a campaign</Link>
          </div>
        )}
      </section>
    </div>
  );
}