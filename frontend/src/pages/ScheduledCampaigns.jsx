import { useCallback, useEffect, useState } from "react";
import { CalendarClock, Pause, XCircle } from "lucide-react";
import { api } from "../services/api";
import "../App.css";

function messageOf(error) {
  const detail = error.response?.data?.detail;
  return typeof detail === "string" ? detail : error.message || "Request failed.";
}

export default function ScheduledCampaigns() {
  const localTimezone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  const [campaigns, setCampaigns] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [automationCampaignId, setAutomationCampaignId] = useState("");
  const [automationRules, setAutomationRules] = useState([]);
  const [sourceChannel, setSourceChannel] = useState("Email");
  const [fallbackChannel, setFallbackChannel] = useState("SMS");
  const [unopenedHours, setUnopenedHours] = useState("24");
  const [sendAt, setSendAt] = useState("");
  const [timezone, setTimezone] = useState(localTimezone);
  const [recurrence, setRecurrence] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      const { data } = await api.get("/api/campaigns/");
      setCampaigns(data);
      const automationEligible = data.find((item) =>
        ["Approved", "Scheduled", "Running", "Completed"].includes(item.status),
      );
      setAutomationCampaignId((current) => (
        data.some((item) =>
          ["Approved", "Scheduled", "Running", "Completed"].includes(item.status)
          && String(item.id) === current
        )
          ? current
          : String(automationEligible?.id || "")
      ));
      setSelectedId((current) => current || String(data.find((item) => item.status === "Approved")?.id || ""));
    } catch (err) {
      setError(messageOf(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    if (!automationCampaignId) return undefined;
    api.get(`/campaigns/${automationCampaignId}/automation-rules`)
      .then(({ data }) => { if (active) setAutomationRules(data); })
      .catch((err) => { if (active) setError(messageOf(err)); });
    return () => { active = false; };
  }, [automationCampaignId]);

  useEffect(() => {
    let active = true;
    api.get("/api/campaigns/")
      .then(({ data }) => {
        if (!active) return;
        setCampaigns(data);
        const automationEligible = data.find((item) =>
          ["Approved", "Scheduled", "Running", "Completed"].includes(item.status),
        );
        setAutomationCampaignId((current) => (
          data.some((item) =>
            ["Approved", "Scheduled", "Running", "Completed"].includes(item.status)
            && String(item.id) === current
          )
            ? current
            : String(automationEligible?.id || "")
        ));
        setSelectedId((current) => (
          data.some((item) => item.status === "Approved" && String(item.id) === current)
            ? current
            : String(data.find((item) => item.status === "Approved")?.id || "")
        ));
      })
      .catch((err) => { if (active) setError(messageOf(err)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function schedule(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await api.post(`/campaigns/${selectedId}/schedule`, {
        send_at: sendAt,
        timezone,
        recurrence: recurrence || null,
      });
      setNotice("Campaign scheduled. JanConnect will launch it automatically at the selected time.");
      setSendAt("");
      await load();
    } catch (err) {
      setError(messageOf(err));
    } finally {
      setSaving(false);
    }
  }

  async function updateSchedule(campaignId, action) {
    setError("");
    try {
      await api.post(`/campaigns/${campaignId}/${action}`);
      setNotice(action === "pause" ? "Scheduled campaign paused." : "Campaign cancelled.");
      await load();
    } catch (err) {
      setError(messageOf(err));
    }
  }

  async function createAutomationRule(event) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      await api.post(`/campaigns/${automationCampaignId}/automation-rules`, {
        source_channel: selectedSourceChannel,
        fallback_channel: selectedFallbackChannel,
        unopened_hours: Number(unopenedHours),
      });
      setNotice("Follow-up rule saved. The scheduler checks it every 15 seconds.");
      const { data } = await api.get(`/campaigns/${automationCampaignId}/automation-rules`);
      setAutomationRules(data);
    } catch (err) {
      setError(messageOf(err));
    }
  }

  async function toggleAutomationRule(rule) {
    setError("");
    try {
      const { data } = await api.patch(`/automation-rules/${rule.id}`, {
        enabled: !rule.enabled,
      });
      setAutomationRules((current) => current.map((item) => item.id === data.id ? data : item));
    } catch (err) {
      setError(messageOf(err));
    }
  }

  const scheduled = campaigns
    .filter((campaign) => ["Scheduled", "Running"].includes(campaign.status))
    .sort((a, b) => Date.parse(a.start_date || "") - Date.parse(b.start_date || ""));
  const approved = campaigns.filter((campaign) => campaign.status === "Approved");
  const automationEligibleCampaigns = campaigns.filter((campaign) =>
    ["Approved", "Scheduled", "Running", "Completed"].includes(campaign.status),
  );
  const automationCampaign = campaigns.find(
    (campaign) => String(campaign.id) === automationCampaignId,
  );
  const sourceOptions = (automationCampaign?.channels || [])
    .filter((channel) => ["Email", "SMS", "WhatsApp"].includes(channel));
  const fallbackOptions = (automationCampaign?.channels || [])
    .filter((channel) => ["Email", "SMS"].includes(channel));
  const selectedSourceChannel = sourceOptions.includes(sourceChannel)
    ? sourceChannel
    : sourceOptions[0] || "";
  const eligibleFallbackOptions = fallbackOptions.filter(
    (channel) => channel !== selectedSourceChannel,
  );
  const selectedFallbackChannel = eligibleFallbackOptions.includes(fallbackChannel)
    ? fallbackChannel
    : eligibleFallbackOptions[0] || "";

  return (
    <main className="task-page schedule-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">CAMPAIGN PLANNER · AUTOMATION</p>
          <h1>Schedule with confidence</h1>
          <p>Set the right moment for your message and let delivery run in the background.</p>
        </div>
        <span className="schedule-local-time"><CalendarClock size={17} /> {localTimezone}</span>
      </header>

      {error && <p className="inline-notice is-error" role="alert">{error}</p>}
      {notice && <p className="inline-notice is-success" role="status">{notice}</p>}

      <div className="schedule-layout">
        <section className="task-card schedule-form-card">
          <p className="eyebrow">NEW DELIVERY WINDOW</p>
          <h2>Plan a send</h2>
          <p className="schedule-intro">Only approved campaigns with ready channels and audience content can be scheduled.</p>
          {loading ? <p>Loading campaigns...</p> : approved.length === 0 ? (
            <p className="schedule-empty">No approved campaigns are ready to schedule.</p>
          ) : (
            <form onSubmit={schedule}>
              <label>Approved campaign
                <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)} required>
                  {approved.map((campaign) => <option key={campaign.id} value={campaign.id}>{campaign.title}</option>)}
                </select>
              </label>
              <label>Date and time
                <input type="datetime-local" value={sendAt} onChange={(event) => setSendAt(event.target.value)} required />
              </label>
              <label>Time zone
                <select value={timezone} onChange={(event) => setTimezone(event.target.value)}>
                  {[...new Set([localTimezone, "UTC", "Asia/Kolkata", "America/New_York", "Europe/London"])].map((zone) => <option key={zone}>{zone}</option>)}
                </select>
              </label>
              <label>Repeat
                <select value={recurrence} onChange={(event) => setRecurrence(event.target.value)}>
                  <option value="">One time</option><option value="daily">Every day</option><option value="weekly">Every week</option>
                </select>
              </label>
              <button type="submit" className="button-primary" disabled={saving || !sendAt}>
                <CalendarClock size={16} /> {saving ? "Scheduling..." : "Schedule campaign"}
              </button>
            </form>
          )}
        </section>

        <section className="task-card schedule-agenda-card">
          <div className="schedule-agenda-heading">
            <div><p className="eyebrow">DELIVERY AGENDA</p><h2>Upcoming and running</h2></div>
            <span>{scheduled.length} active</span>
          </div>

          {loading ? <p>Loading schedule...</p> : scheduled.length === 0 ? (
            <p className="schedule-empty">Your upcoming sends will appear here.</p>
          ) : (
            <ol className="schedule-agenda">
              {scheduled.map((campaign, index) => (
                <li key={campaign.id}>
                  <span className="schedule-agenda-line" aria-hidden="true"><i className={index === 0 ? "is-current" : ""} /></span>
                  <div className="schedule-agenda-date">
                    <strong>{campaign.start_date ? new Date(`${campaign.start_date}Z`).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : "Now"}</strong>
                    <small>{campaign.start_date ? new Date(`${campaign.start_date}Z`).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" }) : "In progress"}</small>
                  </div>
                  <div className="schedule-agenda-copy">
                    <strong>{campaign.title}</strong>
                    <small>{campaign.channels?.join(" · ") || "No channel"} · {campaign.recurrence || "One time"}</small>
                    <span className={`status-badge status-${campaign.status.toLowerCase()}`}>{campaign.status}</span>
                  </div>
                  {campaign.status === "Scheduled" && (
                    <div className="schedule-agenda-actions">
                      <button type="button" onClick={() => updateSchedule(campaign.id, "pause")} aria-label={`Pause ${campaign.title}`}><Pause size={15} /></button>
                      <button type="button" onClick={() => updateSchedule(campaign.id, "cancel")} aria-label={`Cancel ${campaign.title}`}><XCircle size={15} /></button>
                    </div>
                  )}
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>

      <section className="task-card automation-builder">
        <p className="eyebrow">AUTOMATED FOLLOW-UP</p>
        <h2>If unopened, send a reminder</h2>
        <p className="schedule-intro">
          The scheduler checks for an open event after the selected delay. It will
          only follow up when the person still has consent, the fallback channel
          is enabled, and approved content exists for that channel.
        </p>
        {automationEligibleCampaigns.length === 0 ? (
          <p className="schedule-empty">Only approved campaigns can use automated follow-up rules.</p>
        ) : (
          <form onSubmit={createAutomationRule}>
            <label>Campaign
              <select value={automationCampaignId} onChange={(event) => {
                setAutomationCampaignId(event.target.value);
                setAutomationRules([]);
              }}>
                {automationEligibleCampaigns.map((campaign) => (
                  <option key={campaign.id} value={campaign.id}>{campaign.title}</option>
                ))}
              </select>
            </label>
            <label>If a message from
              <select value={selectedSourceChannel} onChange={(event) => setSourceChannel(event.target.value)}>
                {sourceOptions.map((channel) => <option key={channel}>{channel}</option>)}
              </select>
            </label>
            <label>has no open after
              <input
                type="number"
                min="1"
                max="168"
                value={unopenedHours}
                onChange={(event) => setUnopenedHours(event.target.value)}
                required
              />
            </label>
            <label>Then send using
              <select value={selectedFallbackChannel} onChange={(event) => setFallbackChannel(event.target.value)}>
                {eligibleFallbackOptions.map((channel) => (
                  <option key={channel}>{channel}</option>
                ))}
              </select>
            </label>
            <button type="submit" className="button-primary" disabled={!selectedSourceChannel || !selectedFallbackChannel}>
              Save follow-up rule
            </button>
          </form>
        )}
        {automationCampaign && !selectedFallbackChannel && (
          <p className="inline-notice is-error" role="status">Select both an original channel and another Email/SMS channel in this campaign first.</p>
        )}
        {automationRules.length > 0 && (
          <ul className="automation-rule-list">
            {automationRules.map((rule) => (
              <li key={rule.id}>
                <span>If {rule.source_channel} is unopened for {rule.unopened_hours} hour(s), send by {rule.fallback_channel}</span>
                <button type="button" className="button-secondary" onClick={() => toggleAutomationRule(rule)}>
                  {rule.enabled ? "Pause rule" : "Enable rule"}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
