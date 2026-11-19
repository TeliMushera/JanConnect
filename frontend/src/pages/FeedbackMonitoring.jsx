import { useEffect, useState } from "react";
import { MessageCircle, RefreshCw, ShieldCheck } from "lucide-react";
import { api } from "../services/api";
import "../App.css";

function messageOf(error) {
  const detail = error.response?.data?.detail;
  return typeof detail === "string" ? detail : error.message || "Request failed.";
}

export default function FeedbackMonitoring() {
  const [campaigns, setCampaigns] = useState([]);
  const [report, setReport] = useState({ items: [], keywords: [], common_questions: [], total: 0 });
  const [filters, setFilters] = useState({ sentiment: "", language: "", campaign_id: "" });
  const [drafts, setDrafts] = useState({});
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get("/api/campaigns/"),
      api.get("/feedback", { params: Object.fromEntries(Object.entries(filters).filter(([, value]) => value)) }),
    ])
      .then(([campaignResult, feedbackResult]) => {
        if (active) {
          setCampaigns(campaignResult.data);
          setReport(feedbackResult.data);
        }
      })
      .catch((err) => { if (active) setError(messageOf(err)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [filters]);

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get("/feedback", {
        params: Object.fromEntries(Object.entries(filters).filter(([, value]) => value)),
      });
      setReport(data);
    } catch (err) {
      setError(messageOf(err));
    } finally {
      setLoading(false);
    }
  }

  async function resolve(item) {
    setBusyId(item.id);
    setError("");
    try {
      await api.patch(`/feedback/${item.id}/resolve`, null, { params: { resolved: !item.is_resolved } });
      setNotice(item.is_resolved ? "Feedback reopened." : "Feedback marked as resolved.");
      await refresh();
    } catch (err) {
      setError(messageOf(err));
    } finally {
      setBusyId(null);
    }
  }

  async function reply(item) {
    const message = (drafts[item.id] || "").trim();
    if (!message) return;
    setBusyId(item.id);
    setError("");
    setNotice("");
    try {
      const { data } = await api.post(`/feedback/${item.id}/reply`, { message });
      setNotice(data.status === "Sent" ? "Reply sent successfully." : `Reply failed: ${data.error || "provider error"}`);
      setDrafts((current) => ({ ...current, [item.id]: "" }));
      await refresh();
    } catch (err) {
      setError(messageOf(err));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <main className="task-page feedback-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">COMMUNITY VOICE · FOLLOW-UP</p>
          <h1>Feedback monitor</h1>
          <p>Understand the response, spot recurring concerns, and close the loop with consent-aware replies.</p>
        </div>
        <button type="button" className="button-secondary" onClick={refresh} disabled={loading}>
          <RefreshCw size={16} /> Refresh
        </button>
      </header>

      {error && <p className="inline-notice is-error" role="alert">{error}</p>}
      {notice && <p className="inline-notice is-success" role="status">{notice}</p>}

      <section className="analytics-filterbar" aria-label="Feedback filters">
        <label>Sentiment
          <select value={filters.sentiment} onChange={(event) => setFilters({ ...filters, sentiment: event.target.value })}>
            <option value="">All sentiments</option><option value="positive">Positive</option><option value="neutral">Neutral</option><option value="negative">Negative</option>
          </select>
        </label>
        <label>Language
          <input value={filters.language} onChange={(event) => setFilters({ ...filters, language: event.target.value })} placeholder="All languages" />
        </label>
        <label>Campaign
          <select value={filters.campaign_id} onChange={(event) => setFilters({ ...filters, campaign_id: event.target.value })}>
            <option value="">All campaigns</option>
            {campaigns.map((campaign) => <option key={campaign.id} value={campaign.id}>{campaign.title}</option>)}
          </select>
        </label>
      </section>

      <section className="analytics-grid">
        <article className="analytics-panel">
          <div className="analytics-panel-head"><div><p className="eyebrow">TOPICS</p><h2>Frequently mentioned</h2></div><MessageCircle size={19} /></div>
          {report.keywords.length ? (
            <div className="feedback-keywords">{report.keywords.map((item) => <span key={item.word}>{item.word}<b>{item.count}</b></span>)}</div>
          ) : <p className="analytics-empty">Keywords will appear as written feedback comes in.</p>}
        </article>
        <article className="analytics-panel">
          <div className="analytics-panel-head"><div><p className="eyebrow">QUESTIONS</p><h2>Common questions</h2></div><MessageCircle size={19} /></div>
          {report.common_questions.length ? (
            <ul className="feedback-questions">{report.common_questions.map((question, index) => <li key={`${index}-${question}`}>{question}</li>)}</ul>
          ) : <p className="analytics-empty">Questions from residents will be highlighted here.</p>}
        </article>
      </section>

      <section className="task-card feedback-list-card">
        <div className="analytics-panel-head"><div><p className="eyebrow">RESPONSES</p><h2>{report.total} pieces of feedback</h2></div></div>
        {loading ? <p className="analytics-empty">Loading feedback...</p> : report.items.length === 0 ? (
          <p className="analytics-empty">No responses match these filters yet.</p>
        ) : (
          <div className="feedback-response-list">
            {report.items.map((item) => (
              <article className="feedback-response" key={item.id}>
                <div className="feedback-response-top">
                  <div><strong>{item.recipient || "Website visitor"}</strong><small>{item.campaign_id && campaigns.find((campaign) => campaign.id === item.campaign_id)?.title} · {item.language} · {item.channel}</small></div>
                  <span className={`sentiment-tag sentiment-${item.sentiment}`}>{item.sentiment}</span>
                </div>
                <p>{item.comment || `Rating: ${item.rating || "—"} / 5`}</p>
                <div className="feedback-response-meta">
                  <span>{item.rating ? `${"★".repeat(item.rating)}${"☆".repeat(5 - item.rating)}` : "No star rating"}</span>
                  <span>{new Date(item.created_at).toLocaleString()}</span>
                </div>
                <div className="feedback-response-actions">
                  <button type="button" className="button-secondary" onClick={() => resolve(item)} disabled={busyId === item.id}>
                    <ShieldCheck size={15} /> {item.is_resolved ? "Reopen" : "Mark resolved"}
                  </button>
                  {item.sentiment === "negative" && (
                    <div className="feedback-reply">
                      <textarea
                        rows="2"
                        value={drafts[item.id] || ""}
                        onChange={(event) => setDrafts({ ...drafts, [item.id]: event.target.value })}
                        placeholder="Write a reply using the original channel"
                        aria-label={`Reply to feedback ${item.id}`}
                      />
                      <button type="button" className="button-primary" onClick={() => reply(item)} disabled={busyId === item.id || !(drafts[item.id] || "").trim()}>
                        {busyId === item.id ? "Sending..." : "Reply"}
                      </button>
                    </div>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
