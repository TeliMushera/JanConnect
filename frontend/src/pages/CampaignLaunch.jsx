import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, BellRing, Mail, Send, Smartphone, X } from "lucide-react";
import { api } from "../services/api";
import MessagePreview from "../components/MessagePreview";
import "../App.css";

const ICONS = { Email: Mail, SMS: Smartphone, Push: BellRing };

function errorText(error) {
  const detail = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((item) => item.msg).join(" | ");
  return error.message || "Something went wrong.";
}

export default function CampaignLaunch() {
  const { id } = useParams();
  const [campaign, setCampaign] = useState(null);
  const [preview, setPreview] = useState(null);
  const [progress, setProgress] = useState(null);
  const [engagement, setEngagement] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [sending, setSending] = useState(false);
  const [polling, setPolling] = useState(false);

  useEffect(() => {
    let active = true;

    async function load() {
      setLoading(true);
      setError("");
      try {
        const [campaignRes, previewRes, progressRes, engagementRes] = await Promise.all([
          api.get(`/api/campaigns/${id}`),
          api.get(`/campaigns/${id}/send/preview`),
          api.get(`/campaigns/${id}/send/progress`),
          api.get(`/campaigns/${id}/engagement`),
        ]);
        if (!active) return;
        setCampaign(campaignRes.data);
        setPreview({
          ...previewRes.data,
          content: previewRes.data.content.map((item) => ({
            ...item,
            text: item.text || item.preview,
          })),
        });
        setProgress(progressRes.data);
        setEngagement(engagementRes.data);
        // Page opened (or refreshed) while a send is still running.
        if (progressRes.data.total > 0 && !progressRes.data.finished) {
          setPolling(true);
        }
      } catch (err) {
        if (active) setError(errorText(err));
      } finally {
        if (active) setLoading(false);
      }
    }

    load();
    return () => {
      active = false;
    };
  }, [id, loadAttempt]);

  // Live progress: ask the server every ~1.2 seconds until the send is done.
  useEffect(() => {
    if (!polling) return undefined;
    const timer = setInterval(async () => {
      try {
        const { data } = await api.get(`/campaigns/${id}/send/progress`);
        setProgress(data);
        if (data.finished) {
          setPolling(false);
          const campaignRes = await api.get(`/api/campaigns/${id}`);
          setCampaign(campaignRes.data);
          const engagementRes = await api.get(`/campaigns/${id}/engagement`);
          setEngagement(engagementRes.data);
        }
      } catch (err) {
        setError(`Progress update failed: ${errorText(err)}`);
      }
    }, 1200);
    return () => clearInterval(timer);
  }, [polling, id]);

  async function sendNow() {
    setConfirmOpen(false);
    setSending(true);
    setError("");
    try {
      await api.post(`/campaigns/${id}/send`, null, { timeout: 60000 });
      const { data } = await api.get(`/campaigns/${id}/send/progress`);
      setProgress(data);
      setCampaign((current) => ({ ...current, status: "Running" }));
      setPolling(true);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setSending(false);
    }
  }

  if (loading) return <main className="task-page"><p>Loading...</p></main>;
  if (error && (!campaign || !preview)) {
    return (
      <main className="task-page campaign-page">
        <div className="inline-notice is-error" role="alert">
          Could not load this campaign launch preview: {error}
        </div>
        <div className="launch-error-actions">
          <button
            className="button-secondary"
            type="button"
            onClick={() => setLoadAttempt((attempt) => attempt + 1)}
          >
            Try again
          </button>
          <Link className="button-secondary" to="/dashboard/campaigns">
            <ArrowLeft size={16} /> Back to campaigns
          </Link>
        </div>
      </main>
    );
  }

  const hasProgress = progress && progress.total > 0;
  const done = hasProgress && progress.finished;
  const successful = hasProgress ? progress.sent + progress.delivered : 0;
  const channelText = preview?.by_channel
    ?.filter((item) => item.count > 0)
    .map((item) => `${item.channel} (${item.count})`)
    .join(" and ");
  const hasMockChannel = preview?.by_channel.some(
    (item) => item.count > 0 && item.mode === "mock",
  );
  const engagementEvents = engagement?.events || {};
  const funnel = [
    { label: "Sent", value: engagement?.sent || 0 },
    { label: "Delivered", value: progress?.delivered || 0 },
    { label: "Opened", value: engagementEvents.open || 0 },
    { label: "Clicked", value: engagementEvents.click || 0 },
    { label: "Responded", value: engagementEvents.responded || 0 },
  ];
  const funnelMaximum = Math.max(1, funnel[0].value);

  return (
    <main className="task-page campaign-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">LAUNCH CAMPAIGN</p>
          <h1>{campaign?.title || "Campaign"}</h1>
          <p>Review the audience, channels and content, then send.</p>
        </div>
        <Link className="button-secondary" to="/dashboard/campaigns">
          <ArrowLeft size={16} /> Back to campaigns
        </Link>
      </header>

      {error && <p className="inline-notice is-error" role="alert">{error}</p>}

      {preview && (
        <section className="task-card">
          <div className="launch-stats">
            <div className="launch-stat">
              <span>Campaign status</span>
              <strong>{campaign?.status}</strong>
            </div>
            <div className="launch-stat">
              <span>Audience in segments</span>
              <strong>{preview.audience_total}</strong>
            </div>
            <div className="launch-stat">
              <span>Will receive the message</span>
              <strong>{preview.eligible}</strong>
              <small>consented and reachable</small>
            </div>
            <div className="launch-stat">
              <span>Skipped</span>
              <strong>
                {preview.skipped.reduce((sum, item) => sum + item.count, 0)}
              </strong>
            </div>
          </div>

          {preview.blockers.length > 0 && !hasProgress && (
            <ul className="launch-blockers">
              {preview.blockers.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          )}

          <div className="launch-section">
            <h3>Channels</h3>
            <p>
              Each recipient is routed to one available campaign channel based on
              their preferred channel and contact details; selecting multiple
              channels does not send every person a copy on each channel.
            </p>
            {hasMockChannel && (
              <p className="inline-notice is-error" role="status">
                Mock mode is enabled for an active channel. Launching will simulate
                successful sends; it will not deliver real messages.
              </p>
            )}
            <table className="launch-table">
              <thead>
                <tr>
                  <th>Channel</th>
                  <th>Recipients</th>
                  <th>Mode</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {preview.by_channel.map((item) => {
                  const Icon = ICONS[item.channel] || Send;
                  return (
                    <tr key={item.channel}>
                      <td><Icon size={15} /> {item.channel}</td>
                      <td>{item.count}</td>
                      <td><span className={`mode-pill is-${item.mode}`}>{item.mode}</span></td>
                      <td>
                        <span className={`ready-pill ${item.ready ? "is-ok" : "is-bad"}`}>
                          {item.ready ? "Ready" : item.enabled ? "Needs setup" : "Off"}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {Object.keys(preview.by_language).length > 0 && (
            <div className="launch-section">
              <h3>Languages</h3>
              <p>
                {Object.entries(preview.by_language)
                  .map(([language, count]) => `${language}: ${count}`)
                  .join("  |  ")}
              </p>
            </div>
          )}

          {preview.skipped.length > 0 && (
            <div className="launch-section">
              <h3>Skipped recipients</h3>
              <ul className="launch-content-list">
                {preview.skipped.map((item) => (
                  <li key={item.reason}>
                    {item.reason}: <strong>{item.count}</strong>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="launch-section">
            <h3>Approved content ({preview.content.length})</h3>
            <ul className="launch-content-list">
              {preview.content.map((item) => (
                <li key={item.id ?? `generated-${item.generated_content_id}`}>
                  <strong>{item.language}</strong> | {item.segment} | {item.channel}
                  <small>{item.text}</small>
                  <MessagePreview
                    title={`${item.language} · ${item.segment}`}
                    subtitle={`${item.channel} · Approved campaign content`}
                    text={item.text}
                    language={item.language}
                  />
                </li>
              ))}
              {preview.content.length === 0 && <li>No approved content yet.</li>}
            </ul>
          </div>

          {!hasProgress && (
            <button
              type="button"
              className="button-primary"
              disabled={!preview.can_send || sending}
              onClick={() => setConfirmOpen(true)}
            >
              <Send size={16} /> {sending ? "Starting..." : "Send now"}
            </button>
          )}
        </section>
      )}

      {hasProgress && (
        <section className="task-card progress-block">
          <div className="progress-label">
            <span>
              {successful.toLocaleString()} of {progress.total.toLocaleString()} sent
            </span>
            <span>{progress.percent}%</span>
          </div>
          <div
            className="progress-track"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={progress.percent}
          >
            <div
              className={`progress-fill ${done ? "is-done" : ""}`}
              style={{ width: `${progress.percent}%` }}
            />
          </div>
          <p className="progress-sub">
            {done
              ? `Finished. ${progress.failed} failed. A "Sent" status means the provider accepted the request; it does not guarantee inbox or handset delivery.`
              : `Sending... ${progress.queued} waiting, ${progress.failed} failed so far.`}
          </p>

          <div className="channel-summary-grid" style={{ marginTop: 18, marginBottom: 0 }}>
            {progress.channels.map((item) => {
              const Icon = ICONS[item.channel] || Send;
              const ok = item.sent + item.delivered;
              return (
                <div className="launch-stat channel-summary-card" key={item.channel}>
                  <strong><Icon size={16} /> {item.channel}</strong>
                  <p>Total: {item.total}</p>
                  <p>Sent: {ok}</p>
                  <p>Failed: {item.failed}</p>
                  <p>Waiting: {item.queued}</p>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {engagement && (
        <section className="task-card campaign-report">
          <p className="eyebrow">CAMPAIGN REPORT</p>
          <h2>Delivery and response funnel</h2>
          <div className="campaign-funnel">
            {funnel.map((item, index) => (
              <article className="campaign-funnel-step" key={item.label}>
                <div>
                  <span>{index + 1}. {item.label}</span>
                  <strong>{item.value.toLocaleString()}</strong>
                </div>
                <div className="campaign-funnel-track">
                  <span style={{ width: `${Math.min(100, (item.value / funnelMaximum) * 100)}%` }} />
                </div>
              </article>
            ))}
          </div>
          <p className="schedule-intro">
            Opens and clicks require recipients to load the tracked email/link. Some email apps block open tracking, so treat opens as an estimate.
          </p>
        </section>
      )}

      {confirmOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="confirm-title">
          <section className="task-card modal-card">
            <button type="button" className="modal-close" aria-label="Close" onClick={() => setConfirmOpen(false)}>
              <X size={18} />
            </button>
            <h2 id="confirm-title">Send this campaign now?</h2>
            <p>
              <strong>{campaign?.title}</strong> will be sent to{" "}
              <strong>{preview?.eligible}</strong> people by {channelText || "the selected channels"}.
              Messages cannot be recalled once sent.
            </p>
            <div className="confirm-actions">
              <button type="button" className="button-secondary" onClick={() => setConfirmOpen(false)}>
                Cancel
              </button>
              <button type="button" className="button-primary" onClick={sendNow}>
                Yes, send now
              </button>
            </div>
          </section>
        </div>
      )}
    </main>
  );
}