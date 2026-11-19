import { useEffect, useState } from "react";
import { ArrowDownToLine, BarChart3, MousePointer2, Radio, Users, Activity, Sparkles, CheckCircle2, AlertTriangle, Clock3 } from "lucide-react";
import { api } from "../services/api";
import "../App.css";

const initialDate = new Date();
initialDate.setDate(initialDate.getDate() - 30);
const toInputDate = (value) => value.toISOString().slice(0, 10);

function errorText(error) {
  const detail = error.response?.data?.detail;
  return typeof detail === "string" ? detail : error.message || "Could not load analytics.";
}

function MetricCard({ label, value, note, icon: Icon, tone }) {
  return (
    <article className={`analytics-kpi analytics-kpi-${tone}`}>
      <span className="analytics-kpi-icon"><Icon size={19} /></span>
      <small>{label}</small>
      <strong>{value}</strong>
      <span className="analytics-kpi-note">{note}</span>
    </article>
  );
}

function BarList({ items, valueKey, color }) {
  const maximum = Math.max(1, ...items.map((item) => item[valueKey] || 0));
  if (!items.length) return <p className="analytics-empty">There is not enough delivery data yet.</p>;
  return (
    <div className="analytics-bars">
      {items.map((item) => (
        <div className="analytics-bar-row" key={item.name}>
          <div className="analytics-bar-label"><span>{item.name}</span><strong>{item[valueKey]}</strong></div>
          <div className="analytics-bar-track">
            <span style={{ width: `${Math.max(3, (item[valueKey] / maximum) * 100)}%`, background: color }} />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function AnalyticsDashboard() {
  const [report, setReport] = useState(null);
  const [insights, setInsights] = useState([]);
  const [campaigns, setCampaigns] = useState([]);
  const [segments, setSegments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [error, setError] = useState("");
  const [filters, setFilters] = useState({
    from_date: toInputDate(initialDate),
    to_date: toInputDate(new Date()),
    channel: "",
    language: "",
    campaign_id: "",
    segment_id: "",
  });

  useEffect(() => {
    let active = true;
    Promise.all([api.get("/api/campaigns/"), api.get("/api/segments/")])
      .then(([campaignResult, segmentResult]) => {
        if (active) {
          setCampaigns(campaignResult.data);
          setSegments(segmentResult.data.segments || []);
        }
      })
      .catch((err) => {
        if (active) setError(errorText(err));
      });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    const params = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));

    async function load() {
      setReport(null);
      setInsights([]);
      try {
        const [dashboard, insightResult] = await Promise.all([
          api.get("/analytics/dashboard", { params }),
          api.get("/analytics/insights", { params }),
        ]);
        if (active) {
          setReport(dashboard.data);
          setInsights(insightResult.data.insights || []);
        }
      } catch (err) {
        if (active) setError(errorText(err));
      } finally {
        if (active) setLoading(false);
      }
    }

    load();
    return () => { active = false; };
  }, [filters]);

  async function exportReport() {
    try {
      const params = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
      const { data } = await api.get("/analytics/export", { params, responseType: "blob" });
      const url = window.URL.createObjectURL(data);
      const link = document.createElement("a");
      link.href = url;
      link.download = "janconnect-analytics.csv";
      link.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function exportPdf() {
    setExportingPdf(true);
    setError("");
    try {
      const params = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
      const { data } = await api.get("/analytics/export.pdf", {
        params,
        responseType: "blob",
      });
      const url = window.URL.createObjectURL(data);
      const link = document.createElement("a");
      link.href = url;
      link.download = "janconnect-analytics.pdf";
      link.click();
      window.setTimeout(() => window.URL.revokeObjectURL(url), 1000);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setExportingPdf(false);
    }
  }

  const kpis = report?.kpis || {};
  const statusTotal = Object.values(report?.sentiment || {}).reduce((sum, count) => sum + count, 0);
  const unavailable = !report;
  const trendMaximum = Math.max(
    1,
    ...(report?.trends || []).flatMap((item) => [item.opens, item.clicks, item.replies]),
  );

  return (
    <main className="task-page analytics-page">
      <header className="analytics-hero">
        <div className="analytics-hero-copy">
          <p className="eyebrow">JANCONNECT · INSIGHTS STUDIO</p>
          <h1>Make every message count.</h1>
          <p>A clear view of audience reach, channel performance, language response and campaign momentum.</p>
        </div>
        <div className="analytics-export-actions">
          <button type="button" className="analytics-export" onClick={exportReport}>
            <ArrowDownToLine size={17} /> Export CSV
          </button>
          <button type="button" className="analytics-export" onClick={exportPdf} disabled={exportingPdf}>
            <ArrowDownToLine size={17} /> {exportingPdf ? "Preparing PDF..." : "Download PDF"}
          </button>
        </div>
      </header>

      <section className="analytics-filterbar" aria-label="Analytics filters">
        <label>From<input type="date" value={filters.from_date} onChange={(event) => { setLoading(true); setError(""); setFilters({ ...filters, from_date: event.target.value }); }} /></label>
        <label>To<input type="date" value={filters.to_date} onChange={(event) => { setLoading(true); setError(""); setFilters({ ...filters, to_date: event.target.value }); }} /></label>
        <label>Channel
          <select value={filters.channel} onChange={(event) => { setLoading(true); setError(""); setFilters({ ...filters, channel: event.target.value }); }}>
            <option value="">All channels</option><option>Email</option><option>SMS</option><option>WhatsApp</option><option>Push</option><option>Web Broadcast</option>
          </select>
        </label>
        <label>Language<input value={filters.language} onChange={(event) => { setLoading(true); setError(""); setFilters({ ...filters, language: event.target.value }); }} placeholder="All languages" /></label>
        <label>Campaign
          <select value={filters.campaign_id} onChange={(event) => { setLoading(true); setError(""); setFilters({ ...filters, campaign_id: event.target.value }); }}>
            <option value="">All campaigns</option>
            {campaigns.map((campaign) => <option key={campaign.id} value={campaign.id}>{campaign.title}</option>)}
          </select>
        </label>
        <label>Segment
          <select value={filters.segment_id} onChange={(event) => { setLoading(true); setError(""); setFilters({ ...filters, segment_id: event.target.value }); }}>
            <option value="">All segments</option>
            {segments.map((segment) => <option key={segment.id} value={segment.id}>{segment.name}</option>)}
          </select>
        </label>
      </section>

      {error && <p className="inline-notice is-error" role="alert">{error}</p>}
      {loading && <p className="analytics-loading">Refreshing your campaign signals...</p>}

      <section className="analytics-kpi-grid">
        <MetricCard label="Campaigns" value={unavailable ? "—" : (kpis.campaigns || 0).toLocaleString()} note={unavailable ? "Unavailable" : "In this report"} icon={Sparkles} tone="violet" />
        <MetricCard label="Reach" value={unavailable ? "—" : (kpis.reach || 0).toLocaleString()} note={unavailable ? "Unavailable" : `${(kpis.campaigns || 0).toLocaleString()} campaigns`} icon={Users} tone="violet" />
        <MetricCard label="Eligible sends" value={unavailable ? "—" : (kpis.eligible || 0).toLocaleString()} note={unavailable ? "Unavailable" : "Delivery records created"} icon={Radio} tone="teal" />
        <MetricCard label="Messages sent" value={unavailable ? "—" : (kpis.messages_sent || 0).toLocaleString()} note={unavailable ? "Unavailable" : "Provider accepted or delivered"} icon={Radio} tone="teal" />
        <MetricCard label="Delivered" value={unavailable ? "—" : (kpis.messages_delivered || 0).toLocaleString()} note={unavailable ? "Unavailable" : "Provider-confirmed delivery"} icon={CheckCircle2} tone="teal" />
        <MetricCard label="Failed" value={unavailable ? "—" : (kpis.messages_failed || 0).toLocaleString()} note={unavailable ? "Unavailable" : "Provider or delivery failures"} icon={AlertTriangle} tone="rose" />
        <MetricCard label="Pending" value={unavailable ? "—" : (kpis.messages_pending || 0).toLocaleString()} note={unavailable ? "Unavailable" : "Queued for delivery"} icon={Clock3} tone="gold" />
        <MetricCard label="Open rate" value={unavailable ? "—" : `${kpis.open_rate || 0}%`} note={unavailable ? "Unavailable" : `${report?.events?.opens || 0} unique opens`} icon={Activity} tone="gold" />
        <MetricCard label="Click-through" value={unavailable ? "—" : `${kpis.click_rate || 0}%`} note={unavailable ? "Unavailable" : `${report?.events?.clicks || 0} unique clicks`} icon={MousePointer2} tone="rose" />
        <MetricCard label="Response rate" value={unavailable ? "—" : `${kpis.response_rate || 0}%`} note={unavailable ? "Unavailable" : `${report?.events?.replies || 0} unique replies`} icon={Activity} tone="violet" />
      </section>

      <section className="analytics-grid">
        <article className="analytics-panel analytics-wide">
          <div className="analytics-panel-head"><div><p className="eyebrow">DELIVERY</p><h2>Delivery funnel</h2></div><Activity size={20} /></div>
          {report?.funnel?.length ? (
            <>
              <div className="campaign-funnel">
                {report.funnel.map((item, index) => {
                  const maximum = Math.max(1, ...report.funnel.map((step) => step.value));
                  return (
                    <article className="campaign-funnel-step" key={item.label}>
                      <div><span>{item.label}</span><strong>{item.value.toLocaleString()}</strong></div>
                      <div className="campaign-funnel-track" aria-label={`${item.label}: ${item.value}`}>
                        <span style={{ width: `${Math.min(100, (item.value / maximum) * 100)}%` }} />
                      </div>
                      <small>{index < 2 ? "Count" : `${maximum ? Math.round((item.value / maximum) * 100) : 0}% of largest stage`}</small>
                    </article>
                  );
                })}
              </div>
              <p className="analytics-empty">Counts use the selected filters. Audience is unique recipients represented by saved delivery records; eligible counts are per-recipient, per-channel message records. Skipped pre-send recipients are not stored and are not included.</p>
            </>
          ) : <p className="analytics-empty">Delivery funnel data is not available.</p>}
        </article>
        <article className="analytics-panel analytics-wide">
          <div className="analytics-panel-head"><div><p className="eyebrow">ENGAGEMENT</p><h2>Response over time</h2></div><BarChart3 size={20} /></div>
          {report?.trends?.length ? (
            <>
              <div className="analytics-trend-legend" aria-label="Trend series">
                <span><i className="trend-open" /> Opens</span>
                <span><i className="trend-click" /> Clicks</span>
                <span><i className="trend-reply" /> Replies</span>
              </div>
              <div className="analytics-trend">
                {report.trends.map((item) => {
                  return (
                    <div className="analytics-trend-day" key={item.date} title={`${item.date}: ${item.opens} opens, ${item.clicks} clicks, ${item.replies} replies`}>
                      <div className="analytics-trend-bars">
                        <span className="trend-open" style={{ height: `${Math.max(3, (item.opens / trendMaximum) * 100)}%` }} />
                        <span className="trend-click" style={{ height: `${Math.max(3, (item.clicks / trendMaximum) * 100)}%` }} />
                        <span className="trend-reply" style={{ height: `${Math.max(3, (item.replies / trendMaximum) * 100)}%` }} />
                      </div>
                      <small>{item.date.slice(5)}</small>
                    </div>
                  );
                })}
              </div>
              <p className="analytics-chart-note">Unique messages with each engagement event per day.</p>
            </>
          ) : <p className="analytics-empty">Opens and clicks will appear here as recipients engage.</p>}
        </article>

        <article className="analytics-panel">
          <div className="analytics-panel-head"><div><p className="eyebrow">CHANNEL MIX</p><h2>Channel performance</h2></div><Radio size={20} /></div>
          <BarList items={report?.channels || []} valueKey="sent" color="linear-gradient(90deg,#158b7b,#43c2ab)" />
          <div className="analytics-mini-metrics">{(report?.channels || []).map((item) => <span key={item.name}><b>{item.name}</b> {item.open_rate}% opens</span>)}</div>
        </article>

        <article className="analytics-panel">
          <div className="analytics-panel-head"><div><p className="eyebrow">AUDIENCE SEGMENTS</p><h2>Delivery by segment</h2></div><Users size={20} /></div>
          <BarList items={(report?.segments || []).filter((item) => item.reach !== null)} valueKey="reach" color="#268b7d" />
          {report?.segments?.some((item) => item.error) && <p className="analytics-chart-note">Some saved segments have invalid rules and were omitted.</p>}
        </article>

        <article className="analytics-panel">
          <div className="analytics-panel-head"><div><p className="eyebrow">LANGUAGE SIGNAL</p><h2>What resonates</h2></div><Sparkles size={20} /></div>
          <div className="analytics-language-list">
            {(report?.languages || []).map((item) => (
              <div className="analytics-language-row" key={item.name}>
                <span>{item.name}<small>{item.sent} sent</small></span>
                <strong>{item.open_rate}%<small>opens</small></strong>
                <div><i style={{ width: `${item.open_rate}%` }} /></div>
              </div>
            ))}
            {!report?.languages?.length && <p className="analytics-empty">Add message activity to compare language performance.</p>}
          </div>
        </article>

        <article className="analytics-panel">
          <div className="analytics-panel-head"><div><p className="eyebrow">COMMUNITY VOICE</p><h2>Feedback sentiment</h2></div><Users size={20} /></div>
          {statusTotal ? (
            <div className="analytics-sentiment">
              {["positive", "neutral", "negative"].map((item) => (
                <div key={item}><span className={`sentiment-dot sentiment-${item}`} /><span>{item}</span><strong>{report.sentiment[item] || 0}</strong></div>
              ))}
              <div className="analytics-sentiment-track">
                {["positive", "neutral", "negative"].map((item) => <i key={item} className={`sentiment-${item}`} style={{ width: `${((report.sentiment[item] || 0) / statusTotal) * 100}%` }} />)}
              </div>
            </div>
          ) : <p className="analytics-empty">Feedback sentiment appears here when people respond.</p>}
        </article>

        <article className="analytics-panel">
          <div className="analytics-panel-head"><div><p className="eyebrow">TOP CAMPAIGNS</p><h2>Best open rate</h2></div><Sparkles size={20} /></div>
          {(report?.top_campaigns || []).length ? report.top_campaigns.map((campaign) => (
            <div className="analytics-bar-row" key={campaign.id}>
              <div className="analytics-bar-label"><span>{campaign.title}</span><strong>{campaign.open_rate}%</strong></div>
              <div className="analytics-bar-track"><span style={{ width: `${Math.max(3, campaign.open_rate)}%`, background: "linear-gradient(90deg,#158b7b,#43c2ab)" }} /></div>
            </div>
          )) : <p className="analytics-empty">Top performers appear after campaigns gather opens.</p>}
        </article>

        <article className="analytics-panel">
          <div className="analytics-panel-head"><div><p className="eyebrow">NEEDS ATTENTION</p><h2>Campaigns to improve</h2></div><Activity size={20} /></div>
          {(report?.worst_campaigns || []).length ? report.worst_campaigns.map((campaign) => (
            <div className="analytics-bar-row" key={campaign.id}>
              <div className="analytics-bar-label"><span>{campaign.title}</span><strong>{campaign.open_rate}%</strong></div>
              <div className="analytics-bar-track"><span style={{ width: `${Math.max(3, campaign.open_rate)}%`, background: "linear-gradient(90deg,#e27a7a,#f3b064)" }} /></div>
            </div>
          )) : <p className="analytics-empty">There are no underperforming campaigns to show.</p>}
        </article>

        <article className="analytics-panel analytics-insight-panel">
          <div className="analytics-panel-head"><div><p className="eyebrow">RULE-BASED INSIGHTS</p><h2>Ideas to try next</h2></div><Sparkles size={20} /></div>
          {(insights.length ? insights : ["More campaign activity will unlock useful comparisons."]).map((tip) => <p className="analytics-insight" key={tip}>{tip}</p>)}
        </article>
      </section>
    </main>
  );
}
