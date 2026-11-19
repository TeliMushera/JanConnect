import { useEffect, useState } from "react";
import { BellRing, Globe2, Megaphone, Radio } from "lucide-react";
import { api } from "../services/api";
import PushEnrollmentButton from "../components/PushEnrollmentButton";
import "../App.css";

const LANGUAGES = [
  "English",
  "ಕನ್ನಡ",
  "हिन्दी",
  "தமிழ்",
  "తెలుగు",
  "മലയാളം",
  "বাংলা",
  "ગુજરાતી",
  "ਪੰਜਾਬੀ",
  "اردو",
];
const LANGUAGE_CODES = {
  English: "English",
  ಕನ್ನಡ: "Kannada",
  हिन्दी: "Hindi",
  தமிழ்: "Tamil",
  తెలుగు: "Telugu",
  മലയാളം: "Malayalam",
  বাংলা: "Bengali",
  ગુજરાતી: "Gujarati",
  ਪੰਜਾਬੀ: "Punjabi",
  اردو: "Urdu",
};

function websocketUrl(language) {
  const url = new URL("/announcements/stream", api.defaults.baseURL);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.searchParams.set("language", language);
  return url.toString();
}

export default function Announcements() {
  const [language, setLanguage] = useState("English");
  const [announcements, setAnnouncements] = useState([]);
  const [connection, setConnection] = useState("connecting");
  const [error, setError] = useState("");
  const [publisherRole, setPublisherRole] = useState("");
  const [editingAnnouncementId, setEditingAnnouncementId] = useState(null);
const [editTitle, setEditTitle] = useState("");
const [editMessage, setEditMessage] = useState("");
const [editEmergency, setEditEmergency] = useState(false);
const [savingEdit, setSavingEdit] = useState(false);
  const [campaigns, setCampaigns] = useState([]);
  const [campaignId, setCampaignId] = useState("");
  const [campaignContents, setCampaignContents] = useState([]);
  const [contentId, setContentId] = useState("");
  const [isEmergency, setIsEmergency] = useState(false);
  const [notificationTitle, setNotificationTitle] = useState("");
  const [notificationMessage, setNotificationMessage] = useState("");
  const [publishing, setPublishing] = useState(false);
  const [publishError, setPublishError] = useState("");
  const [publishNotice, setPublishNotice] = useState("");

  const startEditing = (item) => {
  setEditingAnnouncementId(item.id);
  setEditTitle(item.title || "");
  setEditMessage(item.content || item.message || "");
  setEditEmergency(Boolean(item.is_emergency));
};

const cancelEditing = () => {
  setEditingAnnouncementId(null);
  setEditTitle("");
  setEditMessage("");
  setEditEmergency(false);
};

const saveEditedAnnouncement = async (event) => {
  event.preventDefault();

  if (!editTitle.trim() || !editMessage.trim()) {
    setError("Title and message cannot be empty.");
    return;
  }

  try {
    setSavingEdit(true);
    setError("");

    await api.put(`/announcements/${editingAnnouncementId}`, {
      title: editTitle.trim(),
      message: editMessage.trim(),
      is_emergency: editEmergency,
    });

    setAnnouncements((current) =>
      current.map((item) =>
        item.id === editingAnnouncementId
          ? {
              ...item,
              title: editTitle.trim(),
              content: editMessage.trim(),
              is_emergency: editEmergency,
            }
          : item
      )
    );

    cancelEditing();
    setPublishNotice("Announcement updated successfully.");
  } catch (err) {
    setError(
      err.response?.data?.detail || "Could not update the announcement."
    );
  } finally {
    setSavingEdit(false);
  }
};

const deleteAnnouncement = async (item) => {
  if (!window.confirm(`Delete "${item.title}" permanently?`)) return;

  try {
    await api.delete(`/announcements/${item.id}`);

    setAnnouncements((current) =>
      current.filter((announcement) => announcement.id !== item.id)
    );
  } catch (err) {
    setError(
      err.response?.data?.detail || "Could not delete the announcement."
    );
  }
};

const duplicateAnnouncement = (item) => {
  setCampaignId(String(item.campaign_id));
  setNotificationTitle(item.title || "");
  setNotificationMessage(item.content || item.message || "");
  setIsEmergency(Boolean(item.is_emergency));
  setPublishError("");
  setPublishNotice("Announcement copied to the publishing form. Review it before publishing.");

  window.scrollTo({ top: 0, behavior: "smooth" });
};

  function errorText(err) {
    const detail = err.response?.data?.detail;
    return typeof detail === "string"
      ? detail
      : err.message || "Request failed.";
  }

  useEffect(() => {
    let active = true;
    api
      .get("/auth/me")
      .then(async ({ data }) => {
        if (!active || !["Admin", "Campaign Manager"].includes(data.role))
          return;
        setPublisherRole(data.role);
        const { data: campaignData } = await api.get("/api/campaigns/");
        if (!active) return;
        setCampaigns(campaignData);
        setCampaignId(String(campaignData[0]?.id || ""));
      })
      .catch(() => {
        // The announcements page remains public; publishing requires an authorized account.
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    if (!campaignId || !publisherRole) return undefined;
    api
      .get(`/campaigns/${campaignId}/content`)
      .then(({ data }) => {
        if (!active) return;
        const approved = data.filter((item) => item.status === "Approved");
        setCampaignContents(approved);
        setContentId(String(approved[0]?.id || ""));
      })
      .catch((err) => {
        if (active) setPublishError(errorText(err));
      });
    return () => {
      active = false;
    };
  }, [campaignId, publisherRole]);

  async function publishAnnouncement(event) {
    event.preventDefault();
    setPublishError("");
    setPublishNotice("");
    setPublishing(true);
    try {
      const { data } = await api.post("/announcements/publish", {
        campaign_content_id: Number(contentId),
        title: notificationTitle,
        message: notificationMessage,
        is_emergency: isEmergency,
      });
      const pushStatus = data.push?.enabled
        ? ` Push notifications: ${data.push.sent} sent, ${data.push.failed} failed.`
        : " Push notifications are not enabled.";
      setPublishNotice(
        `Announcement published to the public announcements feed.${pushStatus}`,
      );
      const { data: latest } = await api.get("/announcements", {
        params: { language: LANGUAGE_CODES[language] || language },
      });
      setAnnouncements(latest);
    } catch (err) {
      setPublishError(errorText(err));
    } finally {
      setPublishing(false);
    }
  }

  useEffect(() => {
    let active = true;
    let socket;
    let reconnectTimer;
    const connect = () => {
      if (!active) return;
      socket = new WebSocket(
        websocketUrl(LANGUAGE_CODES[language] || language),
      );
      socket.onopen = () => {
        if (active) setConnection("live");
      };
      socket.onclose = () => {
        if (!active) return;
        setConnection("offline");
        reconnectTimer = window.setTimeout(connect, 3000);
      };
      socket.onerror = () => {
        if (active) setConnection("offline");
      };
      socket.onmessage = (event) => {
        try {
          const item = JSON.parse(event.data);
          if (!active) return;
          setAnnouncements((current) => [
            {
              ...item,
              id: item.id || `live-${Date.now()}`,
              created_at: item.created_at || new Date().toISOString(),
            },
            ...current.filter((announcement) => announcement.id !== item.id),
          ]);
        } catch {
          if (active) setError("A live announcement could not be displayed.");
        }
      };
    };
    async function load() {
      try {
        const { data } = await api.get("/announcements", {
          params: { language: LANGUAGE_CODES[language] || language },
        });
        if (active) setAnnouncements(data);
      } catch (err) {
        if (active)
          setError(
            err.response?.data?.detail ||
              "Announcements are temporarily unavailable.",
          );
      }

      if (!active) return;
      connect();
    }
    load();
    return () => {
      active = false;
      window.clearTimeout(reconnectTimer);
      socket?.close();
    };
  }, [language]);

  return (
    <main className="announcements-page">
      <header className="announcements-hero">
        <div className="announcements-orbit" aria-hidden="true" />
        <div className="announcements-hero-copy">
          <span className="announcements-brand">
            <Megaphone size={18} /> JANCONNECT · COMMUNITY DESK
          </span>
          <h1>Important news, in your language.</h1>
          <p>
            Trusted public updates from your local teams, delivered as they
            happen.
          </p>
        </div>
        <div className={`announcements-live is-${connection}`}>
          <i />{" "}
          {connection === "live"
            ? "Live updates on"
            : connection === "offline"
              ? "Reconnecting soon"
              : "Connecting"}
        </div>
      </header>

      <section className="announcements-content">
        {publisherRole && (
          <section
            className="task-card"
            aria-labelledby="announcement-publish-heading"
          >
            <p className="eyebrow">CAMPAIGN MANAGER · ADMIN</p>
            <h2 id="announcement-publish-heading">
              Publish an approved announcement
            </h2>
            <p>
              Select approved campaign content to add it to the public feed and
              notify currently connected feed viewers.
            </p>
            {publishError && (
              <p className="inline-notice is-error" role="alert">
                {publishError}
              </p>
            )}
            {publishNotice && (
              <p className="inline-notice is-success" role="status">
                {publishNotice}
              </p>
            )}
            {campaigns.length === 0 ? (
              <p>
                No campaigns are available. Create a campaign and approve its
                content first.
              </p>
            ) : (
              <form onSubmit={publishAnnouncement}>
                <label>
                  Campaign
                  <select
                    value={campaignId}
                    onChange={(event) => {
                      setCampaignContents([]);
                      setContentId("");
                      setPublishError("");
                      setCampaignId(event.target.value);
                    }}
                  >
                    {campaigns.map((campaign) => (
                      <option key={campaign.id} value={campaign.id}>
                        {campaign.title}
                      </option>
                    ))}
                  </select>
                </label>
                {campaignContents.length === 0 ? (
                  <p>No approved content is available for this campaign yet.</p>
                ) : (
                  <>
                    <label>
                      Approved content
                      <select
                        value={contentId}
                        onChange={(event) => setContentId(event.target.value)}
                        required
                      >
                        {campaignContents.map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.language} · {item.segment} · {item.channel}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Notification Title
                      <input
                        type="text"
                        placeholder="Enter notification title"
                        value={notificationTitle}
                        onChange={(event) =>
                          setNotificationTitle(event.target.value)
                        }
                        maxLength={200}
                      />
                    </label>

                    <label>
                      Notification Message
                      <textarea
                        placeholder="Enter notification message"
                        value={notificationMessage}
                        onChange={(event) =>
                          setNotificationMessage(event.target.value)
                        }
                        rows={4}
                        maxLength={10000}
                      />
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        checked={isEmergency}
                        onChange={(event) =>
                          setIsEmergency(event.target.checked)
                        }
                      />
                      Mark as an emergency announcement
                    </label>
                    <button
                      type="submit"
                      className="button-primary"
                      disabled={publishing || !contentId}
                    >
                      {publishing ? "Publishing..." : "Publish announcement"}
                    </button>
                  </>
                )}
              </form>
            )}
          </section>
        )}
        <div className="announcements-toolbar">
          <div>
            <p className="eyebrow">LATEST UPDATES</p>
            <h2>Community announcements</h2>
          </div>
          <label>
            <Globe2 size={17} />
            <span className="sr-only">Choose language</span>
            <select
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
            >
              {LANGUAGES.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <PushEnrollmentButton
            trackingId={
              new URLSearchParams(window.location.search).get("tracking_id") ||
              ""
            }
          />
        </div>
        {error && (
          <p className="inline-notice is-error" role="alert">
            {error}
          </p>
        )}
        <div className="announcement-list" aria-live="polite">
          {announcements.map((item) => (
            <article
              className={`announcement-card ${item.is_emergency ? "is-emergency" : ""}`}
              key={item.id}
            >
              <span className="announcement-icon">
                {item.is_emergency ? (
                  <BellRing size={19} />
                ) : (
                  <Radio size={19} />
                )}
              </span>
              <div>
                <div className="announcement-meta">
                  <span>
                    {item.is_emergency ? "URGENT ALERT" : "PUBLIC UPDATE"}
                  </span>
                  <time dateTime={item.created_at}>
                    {new Date(item.created_at).toLocaleString(undefined, {
                      dateStyle: "medium",
                      timeStyle: "short",
                    })}
                  </time>
                </div>
                {editingAnnouncementId === item.id ? (
                  <form onSubmit={saveEditedAnnouncement}>
                    <label>
                      Title
                      <input
                        value={editTitle}
                        onChange={(event) => setEditTitle(event.target.value)}
                        maxLength={200}
                        required
                      />
                    </label>

                    <label>
                      Message
                      <textarea
                        value={editMessage}
                        onChange={(event) => setEditMessage(event.target.value)}
                        rows={4}
                        maxLength={10000}
                        required
                      />
                    </label>

                    <label>
                      <input
                        type="checkbox"
                        checked={editEmergency}
                        onChange={(event) =>
                          setEditEmergency(event.target.checked)
                        }
                      />
                      Mark as emergency
                    </label>

                    <button type="submit" disabled={savingEdit}>
                      {savingEdit ? "Saving..." : "Save changes"}
                    </button>
                    <button type="button" onClick={cancelEditing}>
                      Cancel
                    </button>
                  </form>
                ) : (
                  <>
                    <h3>{item.title}</h3>
                    <p lang={LANGUAGE_CODES[language] || language}>
                      {item.content || item.message}
                    </p>
                    <small>{item.language || LANGUAGE_CODES[language]}</small>

                    {publisherRole === "Admin" && (
                      <div className="announcement-actions">
                        <button type="button" onClick={() => startEditing(item)}>
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => duplicateAnnouncement(item)}
                        >
                          Duplicate
                        </button>
                        <button
                          type="button"
                          onClick={() => deleteAnnouncement(item)}
                        >
                          Delete
                        </button>
                      </div>
                    )}
                  </>
                )}
              </div>
            </article>
          ))}
          {!announcements.length && !error && (
            <div className="announcements-empty">
              <span>
                <Megaphone size={24} />
              </span>
              <strong>All quiet for now</strong>
              <p>There are no recent announcements in this language.</p>
            </div>
          )}
        </div>
      </section>
    </main>
  );
}
