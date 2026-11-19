import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Clock3, RefreshCw, Search, Send } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../services/api";
import "../App.css";

function messageOf(error) {
  const detail = error.response?.data?.detail;
  return typeof detail === "string" ? detail : error.message || "Request failed.";
}

async function fetchDelivery(campaignId, status, search) {
  const [summaryResult, messagesResult] = await Promise.all([
    api.get(`/campaigns/${campaignId}/delivery`),
    api.get(`/campaigns/${campaignId}/delivery/messages`, {
      params: {
        status: status || undefined,
        search: search.trim() || undefined,
        page_size: 100,
      },
    }),
  ]);
  return { summary: summaryResult.data, messages: messagesResult.data.messages };
}

const STATUS_CARDS = [
  { key: "sent", title: "Sent", icon: Send, tone: "violet" },
  { key: "delivered", title: "Delivered", icon: CheckCircle2, tone: "teal" },
  { key: "failed", title: "Failed", icon: AlertTriangle, tone: "rose" },
  { key: "queued", title: "Pending", icon: Clock3, tone: "gold" },
];

export default function DeliveryTracking() {
  const [campaigns, setCampaigns] = useState([]);
  const [campaignId, setCampaignId] = useState("");
  const [summary, setSummary] = useState(null);
  const [messages, setMessages] = useState([]);
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    async function loadCampaigns() {
      try {
        const { data } = await api.get("/api/campaigns/");
        if (!active) return;
        setCampaigns(data);
        setCampaignId((current) => current || String(data[0]?.id || ""));
        if (!data.length) setLoading(false);
      } catch (err) {
        if (active) {
          setError(messageOf(err));
          setLoading(false);
        }
      }
    }
    loadCampaigns();
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    async function loadDelivery() {
      if (!campaignId) return;
      try {
        const result = await fetchDelivery(campaignId, status, search);
        if (active) {
          setSummary(result.summary);
          setMessages(result.messages);
        }
      } catch (err) {
        if (active) setError(messageOf(err));
      } finally {
        if (active) setLoading(false);
      }
    }
    loadDelivery();
    return () => { active = false; };
  }, [campaignId, search, status]);

  function updateFilter(setter, value) {
    setLoading(true);
    setError("");
    setter(value);
  }

  async function retry(id) {
    setBusyId(id);
    setNotice("");
    try {
      await api.post(`/messages/${id}/retry`);
      setNotice("Retry queued. Delivery status will update as the provider responds.");
      const result = await fetchDelivery(campaignId, status, search);
      setSummary(result.summary);
      setMessages(result.messages);
    } catch (err) {
      setError(messageOf(err));
    } finally {
      setBusyId(null);
    }
  }

  async function retryAll() {
    if (!campaignId || !window.confirm("Retry all eligible failed messages for this campaign?")) return;
    setBusyId("all");
    setNotice("");
    try {
      const { data } = await api.post(`/campaigns/${campaignId}/retry-failed`);
      setNotice(`${data.queued} failed message${data.queued === 1 ? "" : "s"} queued for retry.`);
      const result = await fetchDelivery(campaignId, status, search);
      setSummary(result.summary);
      setMessages(result.messages);
    } catch (err) {
      setError(messageOf(err));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <main className="task-page delivery-page">
      <header className="page-heading delivery-heading">
        <div>
          <p className="eyebrow">DISTRIBUTION · OPERATIONS</p>
          <h1>Delivery control room</h1>
          <p>Follow every recipient across channels, diagnose failures, and retry safely.</p>
        </div>
        <label className="delivery-campaign-select">
          Campaign
          <select value={campaignId} onChange={(event) => updateFilter(setCampaignId, event.target.value)}>
            <option value="">Select a campaign</option>
            {campaigns.map((campaign) => (
              <option key={campaign.id} value={campaign.id}>{campaign.title}</option>
            ))}
          </select>
        </label>
      </header>

      {error && <p className="inline-notice is-error" role="alert">{error}</p>}
      {notice && <p className="inline-notice is-success" role="status">{notice}</p>}

      <section className="delivery-stat-grid" aria-label="Delivery totals">
        {STATUS_CARDS.map(({ key, title, icon: Icon, tone }) => (
          <article className={`delivery-stat delivery-tone-${tone}`} key={key}>
            <span className="delivery-stat-icon"><Icon size={20} /></span>
            <div>
              <small>{title}</small>
              <strong>{loading || !summary ? "—" : (summary[key] || 0).toLocaleString()}</strong>
            </div>
          </article>
        ))}
      </section>

      <section className="task-card delivery-table-card">
        <div className="delivery-tools">
          <div>
            <p className="eyebrow">MESSAGE LOG</p>
            <h2>Recipient activity</h2>
          </div>
          <div className="delivery-filters">
            <label className="delivery-search">
              <Search size={16} />
              <input
                value={search}
                onChange={(event) => updateFilter(setSearch, event.target.value)}
                placeholder="Search recipient"
                aria-label="Search recipient"
              />
            </label>
            <select value={status} onChange={(event) => updateFilter(setStatus, event.target.value)} aria-label="Filter by status">
              <option value="">All statuses</option>
              <option value="Queued">Pending</option>
              <option value="Sent">Sent</option>
              <option value="Delivered">Delivered</option>
              <option value="Failed">Failed</option>
            </select>
            <button type="button" className="button-secondary" onClick={retryAll} disabled={!summary?.failed || busyId === "all"}>
              <RefreshCw size={15} /> {busyId === "all" ? "Queuing..." : "Retry all failed"}
            </button>
          </div>
        </div>

        {loading ? (
          <p className="delivery-empty">Loading delivery activity...</p>
        ) : !campaignId ? (
          <div className="delivery-empty-state" role="status">
            <h3>{campaigns.length ? "Select a campaign" : "No campaigns yet"}</h3>
            <p>
              {campaigns.length
                ? "Choose a campaign above to view its messages and delivery results."
                : "Create a campaign first. Delivery tracking will appear after you launch it."}
            </p>
            {!campaigns.length && <Link className="button-secondary" to="/dashboard/campaigns">Go to campaigns</Link>}
          </div>
        ) : !summary && error ? (
          <p className="delivery-empty" role="status">Delivery records could not be loaded. Check the error above, then try again.</p>
        ) : summary?.total === 0 ? (
          <div className="delivery-empty-state" role="status">
            <h3>No delivery messages yet</h3>
            <p>
              This campaign has not created any recipient messages. Delivery counts and rows appear after approved content is launched.
            </p>
            <ol>
              <li>Approve the campaign content.</li>
              <li>Enable a channel in Mock mode for a safe demo.</li>
              <li>Open Launch and choose <strong>Send now</strong>.</li>
            </ol>
            <Link className="button-secondary" to={`/dashboard/campaigns/${campaignId}/launch`}>Open campaign launch</Link>
          </div>
        ) : messages.length === 0 ? (
          <p className="delivery-empty">No messages match these filters.</p>
        ) : (
          <div className="delivery-table-wrap">
            <table className="delivery-table">
              <thead>
                <tr><th>Recipient</th><th>Channel</th><th>Language</th><th>Status</th><th>Attempts</th><th>Failure detail</th><th /></tr>
              </thead>
              <tbody>
                {messages.map((message) => (
                  <tr key={message.id}>
                    <td>{message.recipient || "—"}</td>
                    <td>{message.channel}</td>
                    <td>{message.language}</td>
                    <td><span className={`status-badge status-${message.status.toLowerCase()}`}>{message.status}</span></td>
                    <td>{message.attempts}</td>
                    <td className="delivery-failure">{message.error_message || "—"}</td>
                    <td>
                      {message.status === "Failed" && message.attempts < 3 && (
                        <button
                          type="button"
                          className="delivery-retry"
                          onClick={() => retry(message.id)}
                          disabled={busyId === message.id}
                        >
                          <RefreshCw size={14} /> {busyId === message.id ? "Retrying" : "Retry"}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}
