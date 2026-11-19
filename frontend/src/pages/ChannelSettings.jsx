import { useEffect, useState } from "react";
import { Mail, MessageCircle, Radio, Smartphone } from "lucide-react";
import { api } from "../services/api";
import "../App.css";

const ICONS = {
  Email: Mail,
  SMS: Smartphone,
  WhatsApp: MessageCircle,
  Push: Smartphone,
};

function errorText(error) {
  const detail = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((item) => item.msg).join(" | ");
  return error.message || "Something went wrong.";
}

function ChannelCard({ channel }) {
  const key = encodeURIComponent(channel.channel.toLowerCase());
  const isWebBroadcast = channel.channel === "Web Broadcast";
  const isPush = channel.channel === "Push";
  const Icon = ICONS[channel.channel] || Radio;

  const [enabled, setEnabled] = useState(channel.enabled);
  const [mode, setMode] = useState(channel.mode);
  const [config, setConfig] = useState(channel.config || {});
  const [testTo, setTestTo] = useState("");
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [notice, setNotice] = useState(null);

  const defaults = Object.fromEntries(
    channel.fields.map((field) => [field.name, field.default ?? ""]),
  );
  const valueOf = (name) => config[name] ?? defaults[name] ?? "";
  const visibleFields = channel.fields.filter(
    (field) =>
      !field.show_when ||
      Object.entries(field.show_when).every(
        ([name, expected]) => valueOf(name) === expected,
      ),
  );

  async function save() {
    setSaving(true);
    setNotice(null);
    try {
      const payload = {
        enabled,
        mode,
        config: Object.fromEntries(
          channel.fields.map((field) => [field.name, valueOf(field.name)]),
        ),
      };
      const { data } = await api.put(`/channels/${key}`, payload);
      setConfig(data.config);
      setNotice({ type: "success", text: `${channel.channel} settings saved.` });
    } catch (error) {
      setNotice({ type: "error", text: errorText(error) });
    } finally {
      setSaving(false);
    }
  }

  async function sendTest() {
    if (!isWebBroadcast && !testTo.trim()) {
      setNotice({
        type: "error",
        text:
          channel.channel === "Email"
            ? "Enter an email address for the test."
            : isPush
              ? "Enter a Firebase device token for the test."
              : "Enter a phone number for the test.",
      });
      return;
    }
    setTesting(true);
    setNotice(null);
    try {
      const { data } = await api.post(
        `/channels/${key}/test`,
        { recipient: isWebBroadcast ? "public" : testTo.trim() },
        { timeout: 30000 },
      );
      setNotice(
        data.success
          ? {
              type: "success",
              text: `Test accepted in ${data.mode} mode. Provider ID: ${data.provider_message_id}`,
            }
          : { type: "error", text: `Test failed: ${data.error}` },
      );
    } catch (error) {
      setNotice({ type: "error", text: errorText(error) });
    } finally {
      setTesting(false);
    }
  }

  return (
    <section className="task-card channel-card">
      <div className="channel-card-head">
        <h2>
          <Icon size={22} /> {channel.channel}
          <span className={`mode-pill is-${mode}`}>{mode}</span>
        </h2>
        <label className="channel-switch">
          <input
            type="checkbox"
            checked={enabled}
            onChange={(event) => setEnabled(event.target.checked)}
          />
          {enabled ? "On" : "Off"}
        </label>
      </div>

      <label>
        Mode
        <select value={mode} onChange={(event) => setMode(event.target.value)}>
          <option value="mock">Mock (demo, nothing is really sent)</option>
          <option value="live">Live (uses the credentials below)</option>
        </select>
      </label>

      <div className="channel-fields">
        {visibleFields.map((field) => (
          <label key={field.name}>
            {field.label}
            {field.type === "select" ? (
              <select
                value={valueOf(field.name)}
                onChange={(event) =>
                  setConfig({ ...config, [field.name]: event.target.value })
                }
              >
                {field.options.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            ) : field.type === "textarea" ? (
              <textarea
                rows={4}
                value={valueOf(field.name)}
                placeholder={field.placeholder || ""}
                onChange={(event) =>
                  setConfig({ ...config, [field.name]: event.target.value })
                }
              />
            ) : (
              <input
                type={field.type === "password" ? "password" : field.type === "number" ? "number" : "text"}
                value={valueOf(field.name)}
                placeholder={field.placeholder || ""}
                autoComplete="off"
                onChange={(event) =>
                  setConfig({ ...config, [field.name]: event.target.value })
                }
              />
            )}
          </label>
        ))}
      </div>

      <div className="channel-actions">
        <button type="button" className="button-primary" onClick={save} disabled={saving}>
          {saving ? "Saving..." : "Save settings"}
        </button>
      </div>

      <div className="channel-test">
        <strong>{isWebBroadcast ? "Publish a test announcement" : "Send test message"}</strong>
        <small>Uses the saved settings, so save first.</small>
        <div className="channel-test-row">
          {!isWebBroadcast && (
            <input
              type={channel.channel === "Email" ? "email" : isPush ? "text" : "tel"}
              value={testTo}
              placeholder={
                channel.channel === "Email"
                  ? "you@example.com"
                  : isPush
                    ? "Firebase device token"
                    : "98765 43210"
              }
              onChange={(event) => setTestTo(event.target.value)}
            />
          )}
          <button type="button" className="button-secondary" onClick={sendTest} disabled={testing}>
            {testing ? "Sending..." : isWebBroadcast ? "Publish test" : "Send test message"}
          </button>
        </div>
      </div>

      {notice && (
        <p className={`inline-notice is-${notice.type}`} role="status">
          {notice.text}
        </p>
      )}
    </section>
  );
}

export default function ChannelSettings() {
  const [channels, setChannels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/channels")
      .then((response) => setChannels(response.data))
      .catch((err) => setError(errorText(err)))
      .finally(() => setLoading(false));
  }, []);

  return (
    <main className="task-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">DISTRIBUTION</p>
          <h1>Channel Settings</h1>
          <p>
            Turn delivery channels on, enter provider credentials, and send a
            test message. Use mock mode for demos.
          </p>
        </div>
      </header>

      {loading && <p>Loading channels...</p>}
      {error && <p className="inline-notice is-error">{error}</p>}

      <div className="channel-grid">
        {channels.map((channel) => (
          <ChannelCard key={channel.channel} channel={channel} />
        ))}
      </div>
    </main>
  );
}