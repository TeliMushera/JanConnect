import { useEffect, useState } from "react";
import { ArrowDown, ArrowUp, X } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../services/api";
import "../App.css";
function getCurrentUserId() {
  let user;
  try {
    user = JSON.parse(localStorage.getItem("user") || "null");
  } catch {
    throw new Error(
      "Your saved user session is invalid. Please sign in again.",
    );
  }

  const userId = Number(user?.user_id);
  if (!Number.isInteger(userId) || userId < 1) {
    throw new Error(
      "Could not identify the signed-in user. Please sign in again.",
    );
  }
  return userId;
}

const initialForm = {
  title: "",
  description: "",
  campaign_type: "Awareness",
  objective: "",
  target_segments: [],
  channels: ["Email"],
  priority: "Normal",
  start_date: "",
  end_date: "",
  status: "Draft",
};

function getErrorMessage(error) {
  const detail = error.response?.data?.detail;

  if (Array.isArray(detail)) {
    return detail
      .map((item) =>
        typeof item === "object"
          ? `${item.loc?.join(".") || "Field"}: ${item.msg || "Invalid value"}`
          : String(item),
      )
      .join(" | ");
  }

  if (typeof detail === "string") {
    return detail;
  }

  if (detail && typeof detail === "object") {
    return JSON.stringify(detail);
  }

  return error.message || "Something went wrong.";
}

const statuses = [
  "Draft",
  "In Review",
  "Approved",
  "Scheduled",
  "Running",
  "Completed",
  "Failed",
  "Cancelled",
];

function formatCampaignDate(value) {
  if (!value) return "Not set";

  const dateOnly = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  const date = dateOnly
    ? new Date(
        Number(dateOnly[1]),
        Number(dateOnly[2]) - 1,
        Number(dateOnly[3]),
      )
    : new Date(value);
  if (Number.isNaN(date.getTime())) return value;

  const includesTime = !dateOnly && /T\d{2}:\d{2}/.test(value);
  const options = includesTime
    ? { dateStyle: "medium", timeStyle: "short" }
    : { dateStyle: "medium" };
  return new Intl.DateTimeFormat(undefined, options).format(date);
}

export default function CampaignManagement() {
  const [searchParams] = useSearchParams();
  const [campaigns, setCampaigns] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState("");
  const [templatePreview, setTemplatePreview] = useState("");
  const [segments, setSegments] = useState([]);
  const [segmentsLoading, setSegmentsLoading] = useState(true);
  const [segmentsError, setSegmentsError] = useState("");
  const [form, setForm] = useState(initialForm);
  const [step, setStep] = useState(1);
  const [editingId, setEditingId] = useState(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState(() => {
    const requestedStatus = searchParams.get("status") || "";
    return statuses.includes(requestedStatus) ? requestedStatus : "";
  });
  const [message, setMessage] = useState("");
  const [showForm, setShowForm] = useState(false);

  async function loadCampaigns() {
    try {
      const response = await api.get("/api/campaigns/", {
        params: { search, status: statusFilter || undefined },
      });
      setCampaigns(response.data);
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  }

  async function loadSegments() {
    setSegmentsLoading(true);
    setSegmentsError("");
    try {
      const response = await api.get("/api/segments/");
      const data = response.data;
      const segmentList = Array.isArray(data)
        ? data
        : Array.isArray(data?.items)
          ? data.items
          : Array.isArray(data?.segments)
            ? data.segments
            : null;
      if (!segmentList) {
        throw new Error("The segments API returned an unexpected response.");
      }
      setSegments(segmentList);
    } catch (error) {
      setSegments([]);
      setSegmentsError(
        error.response?.data?.detail ||
          error.message ||
          "Unable to load audience segments.",
      );
    } finally {
      setSegmentsLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    async function fetchCampaigns() {
      try {
        const response = await api.get("/api/campaigns/", {
          params: { search, status: statusFilter || undefined },
        });
        if (active) setCampaigns(response.data);
      } catch (error) {
        if (active) setMessage(getErrorMessage(error));
      }
    }
    fetchCampaigns();
    return () => {
      active = false;
    };
  }, [search, statusFilter]);

  useEffect(() => {
    let active = true;
    async function fetchSegmentsAndTemplates() {
      const [segmentResult, templateResult] = await Promise.allSettled([
        api.get("/api/segments/"),
        api.get("/api/templates/"),
      ]);
      if (!active) return;
      if (segmentResult.status === "fulfilled") {
        const segmentData = segmentResult.value.data;
        const segmentList = Array.isArray(segmentData)
          ? segmentData
          : Array.isArray(segmentData?.items)
            ? segmentData.items
            : Array.isArray(segmentData?.segments)
              ? segmentData.segments
              : null;
        if (!segmentList) {
          setSegments([]);
          setSegmentsError("The segments API returned an unexpected response.");
        } else {
          setSegments(segmentList);
        }
      } else {
        setSegments([]);
        setSegmentsError(
          segmentResult.reason.response?.data?.detail ||
            segmentResult.reason.message ||
            "Unable to load audience segments.",
        );
      }
      setSegmentsLoading(false);
      if (templateResult.status === "fulfilled") {
        setTemplates(
          Array.isArray(templateResult.value.data)
            ? templateResult.value.data
            : [],
        );
      } else {
        setMessage(getErrorMessage(templateResult.reason));
      }
    }
    fetchSegmentsAndTemplates();
    return () => {
      active = false;
    };
  }, []);

  function updateField(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  function useTemplate(event) {
    const templateId = event.target.value;
    setSelectedTemplateId(templateId);

    const template = templates.find((item) => String(item.id) === templateId);

    if (!template) {
      setTemplatePreview("");
      return;
    }

    const content = template.content || template.body || "";
    const campaignType = [
      "Awareness",
      "Emergency Alert",
      "Educational",
      "Organizational Announcement",
    ].includes(template.template_type)
      ? template.template_type
      : form.campaign_type;

    setForm((previous) => ({
      ...previous,
      title: template.name || template.title || previous.title,
      campaign_type: campaignType,
      description: content,
      priority: campaignType === "Emergency Alert" ? "High" : previous.priority,
    }));

    // setTemplatePreview(
    //   content.replaceAll("{name}", "Ananya").replaceAll("{area}", "Bengaluru"),
    // );

    setTemplatePreview(
      content
        .replace(/\{name\}/gi, "Ananya")
        .replace(/\{area\}/gi, "Bengaluru"),
    );
  }

  function toggleItem(field, value) {
    setForm((previous) => ({
      ...previous,
      [field]: previous[field].includes(value)
        ? previous[field].filter((item) => item !== value)
        : [...previous[field], value],
    }));
  }

  function moveChannel(index, direction) {
    setForm((previous) => {
      const next = [...previous.channels];
      const target = index + direction;
      if (target < 0 || target >= next.length) return previous;
      [next[index], next[target]] = [next[target], next[index]];
      return { ...previous, channels: next };
    });
  }

  function resetForm() {
    setForm(initialForm);
    setStep(1);
    setEditingId(null);
    setSelectedTemplateId("");
    setTemplatePreview("");
    setShowForm(false);
  }

  async function saveCampaign(event) {
    event.preventDefault();
    setMessage("");

    try {
      const payload = {
        ...form,
        ...(!editingId && { created_by: getCurrentUserId() }),
        target_segments: form.target_segments.map(Number),
        start_date: form.start_date
          ? new Date(form.start_date).toISOString()
          : null,
        end_date: form.end_date ? new Date(form.end_date).toISOString() : null,
        status: editingId ? form.status : "Draft",
        priority:
          form.campaign_type === "Emergency Alert" ? "High" : form.priority,
      };

      if (editingId) {
        await api.put(`/api/campaigns/${editingId}`, payload);
        setMessage("Campaign updated successfully.");
      } else {
        await api.post("/api/campaigns/", payload);
        setMessage("Campaign saved as draft.");
      }

      resetForm();
      await loadCampaigns();
    } catch (error) {
      console.error(
        "SAVE ERROR DETAILS:",
        JSON.stringify(error.response?.data, null, 2),
      );

      setMessage(getErrorMessage(error));
    }
  }

  async function editCampaign(campaign) {
    setEditingId(campaign.id);
    setForm({
      title: campaign.title,
      description: campaign.description || "",
      campaign_type: campaign.campaign_type,
      objective: campaign.objective || "",
      target_segments: campaign.target_segments || [],
      channels: campaign.channels || [],
      priority: campaign.priority,
      start_date: campaign.start_date ? campaign.start_date.slice(0, 16) : "",
      end_date: campaign.end_date ? campaign.end_date.slice(0, 16) : "",
      status: campaign.status || "Draft",
    });
    setStep(1);
    setShowForm(true);
  }

  async function deleteCampaign(id) {
    if (!window.confirm("Delete this campaign?")) return;

    try {
      await api.delete(`/api/campaigns/${id}`);
      setMessage("Campaign deleted.");
      await loadCampaigns();
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  }

  const viewCampaign = (campaign) => {
    alert(
      `Campaign Details\n\n` +
        `Title: ${campaign.title}\n` +
        `Type: ${campaign.campaign_type}\n` +
        `Objective: ${campaign.objective}\n` +
        `Priority: ${campaign.priority}\n` +
        `Status: ${campaign.status}\n` +
        `Channels: ${(campaign.channels || []).join(", ")}`,
    );
  };

  async function cloneCampaign(id) {
    try {
      await api.post(`/api/campaigns/${id}/clone`);
      setMessage("Campaign cloned as a draft.");
      await loadCampaigns();
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  }

  async function changeStatus(id, status) {
    try {
      await api.patch(`/api/campaigns/${id}/status`, null, {
        params: { status },
      });
      setMessage("Campaign status updated.");
      await loadCampaigns();
    } catch (error) {
      setMessage(getErrorMessage(error));
    }
  }

  return (
    <main className="task-page campaign-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">CAMPAIGN PLANNING</p>
          <h1>Campaign Management</h1>
          <p>Plan, organize, and manage public awareness campaigns.</p>
        </div>
        <button
          className="button-primary"
          onClick={() => {
            resetForm();
            setShowForm(true);
          }}
        >
          + New Campaign
        </button>
      </header>

      {message && <p className="notice">{message}</p>}

      {showForm && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <section className="task-card modal-card modal-wide">
            <button
              type="button"
              className="modal-close"
              aria-label="Close form"
              onClick={resetForm}
            >
              <X size={18} />
            </button>
            <h2>{editingId ? "Edit campaign" : "Create a campaign"}</h2>

            <div className="wizard-steps">
              {[1, 2, 3, 4].map((number) => (
                <button
                  type="button"
                  key={number}
                  className={
                    step === number ? "wizard-step active" : "wizard-step"
                  }
                  onClick={() => setStep(number)}
                >
                  {number}.{" "}
                  {["Basic Info", "Audience", "Delivery", "Review"][number - 1]}
                </button>
              ))}
            </div>

            <form
              className="task-form"
              onSubmit={(event) => {
                event.preventDefault();

                if (step !== 4) {
                  return;
                }

                saveCampaign(event);
              }}
            >
              {step === 1 && (
                <>
                  <label>
                    Use a saved template
                    <select value={selectedTemplateId} onChange={useTemplate}>
                      <option value="">Start without a template</option>

                      {templates.map((template) => (
                        <option key={template.id} value={String(template.id)}>
                          {template.name || template.title}
                        </option>
                      ))}
                    </select>
                  </label>

                  {templatePreview && (
                    <div className="preview-panel">
                      <h3>Template message preview</h3>
                      <p>{templatePreview}</p>
                      <p className="helper-text">
                        Sample values: name = Ananya, area = Bengaluru.
                      </p>
                    </div>
                  )}
                  <label>
                    Campaign title
                    <input
                      name="title"
                      value={form.title}
                      onChange={updateField}
                      required
                    />
                  </label>

                  <label>
                    Campaign type
                    <select
                      name="campaign_type"
                      value={form.campaign_type}
                      onChange={(event) => {
                        const value = event.target.value;
                        setForm({
                          ...form,
                          campaign_type: value,
                          priority:
                            value === "Emergency Alert"
                              ? "High"
                              : form.priority,
                        });
                      }}
                    >
                      <option>Awareness</option>
                      <option>Emergency Alert</option>
                      <option>Educational</option>
                      <option>Organizational Announcement</option>
                    </select>
                  </label>

                  <label>
                    Objective
                    <textarea
                      name="objective"
                      value={form.objective}
                      onChange={updateField}
                      rows="3"
                      placeholder="What should this campaign achieve?"
                    />
                  </label>

                  <label>
                    Description
                    <textarea
                      name="description"
                      value={form.description}
                      onChange={updateField}
                      rows="3"
                    />
                  </label>
                </>
              )}
              {step === 2 && (
                <section className="campaign-step-content">
                  <div className="campaign-step-heading">
                    <span className="campaign-step-number">STEP 2</span>
                    <h3>Choose your audience</h3>
                    <p>
                      Select the audience groups that should receive this
                      announcement.
                    </p>
                  </div>

                  {segmentsLoading && (
                    <div className="campaign-info-panel">
                      Loading audience segments...
                    </div>
                  )}

                  {!segmentsLoading && segmentsError && (
                    <div className="campaign-error-panel">
                      <strong>We couldn't load your segments.</strong>
                      <p>{segmentsError}</p>
                      <button
                        type="button"
                        className="button-secondary"
                        onClick={loadSegments}
                      >
                        Try again
                      </button>
                    </div>
                  )}

                  {!segmentsLoading &&
                    !segmentsError &&
                    segments.length === 0 && (
                      <div className="campaign-info-panel">
                        <h4>No audience segments yet</h4>
                        <p>
                          Go to the Segments page, create an audience group, and
                          return here. You can continue without selecting a
                          segment for this draft.
                        </p>
                      </div>
                    )}

                  {!segmentsLoading &&
                    !segmentsError &&
                    segments.length > 0 && (
                      <>
                        <div className="campaign-selection-summary">
                          <strong>{form.target_segments.length}</strong>{" "}
                          segment(s) selected
                        </div>

                        <div className="campaign-segment-list">
                          {segments.map((segment) => (
                            <label
                              className="campaign-segment-option"
                              key={segment.id}
                            >
                              <input
                                type="checkbox"
                                checked={form.target_segments.includes(
                                  Number(segment.id),
                                )}
                                onChange={() =>
                                  toggleItem(
                                    "target_segments",
                                    Number(segment.id),
                                  )
                                }
                              />

                              <span className="campaign-segment-details">
                                <strong>{segment.name}</strong>
                                <span>
                                  {segment.description || "Audience group"}
                                </span>
                              </span>

                              <span className="campaign-segment-check">
                                {form.target_segments.includes(
                                  Number(segment.id),
                                )
                                  ? "Selected"
                                  : "Select"}
                              </span>
                            </label>
                          ))}
                        </div>
                      </>
                    )}
                </section>
              )}

              {step === 3 && (
                <>
                  <h3>Delivery channels</h3>

                  {["WhatsApp", "Push", "SMS", "Email"].map((channel) => (
                    <label className="check-row" key={channel}>
                      <input
                        type="checkbox"
                        checked={form.channels.includes(channel)}
                        onChange={() => toggleItem("channels", channel)}
                      />
                      {channel}
                    </label>
                  ))}
                  {form.channels.length > 0 && (
                    <div className="channel-fallback-order">
                      <strong>Fallback order</strong>
                      <small>Recipients start on their preferred available channel. After a provider failure, JanConnect continues through the remaining channels in this order, rechecking consent and approved content.</small>
                      <ol>
                        {form.channels.map((channel, index) => (
                          <li key={channel}>
                            <span>{index + 1}</span>{channel}
                            <button type="button" onClick={() => moveChannel(index, -1)} disabled={index === 0} aria-label={`Move ${channel} earlier`}><ArrowUp size={15} /></button>
                            <button type="button" onClick={() => moveChannel(index, 1)} disabled={index === form.channels.length - 1} aria-label={`Move ${channel} later`}><ArrowDown size={15} /></button>
                          </li>
                        ))}
                      </ol>
                    </div>
                  )}

                  <div className="form-grid">
                    <label>
                      Start date and time
                      <input
                        type="datetime-local"
                        name="start_date"
                        value={form.start_date}
                        onChange={updateField}
                      />
                    </label>

                    <label>
                      End date and time
                      <input
                        type="datetime-local"
                        name="end_date"
                        value={form.end_date}
                        onChange={updateField}
                      />
                    </label>
                  </div>

                  <label>
                    Priority
                    <select
                      name="priority"
                      value={
                        form.campaign_type === "Emergency Alert"
                          ? "High"
                          : form.priority
                      }
                      disabled={form.campaign_type === "Emergency Alert"}
                      onChange={updateField}
                    >
                      <option>Low</option>
                      <option>Normal</option>
                      <option>High</option>
                    </select>
                    {form.campaign_type === "Emergency Alert" && (
                      <p className="helper-text">
                        Emergency Alert campaigns always use High priority.
                      </p>
                    )}
                  </label>
                </>
              )}

              {step === 4 && (
                <div className="preview-panel">
                  <h3>Review your campaign</h3>
                  <p>
                    <strong>Title:</strong> {form.title}
                  </p>
                  <p>
                    <strong>Type:</strong> {form.campaign_type}
                  </p>
                  <p>
                    <strong>Objective:</strong>{" "}
                    {form.objective || "Not specified"}
                  </p>
                  <p>
                    <strong>Segments:</strong> {form.target_segments.length}
                  </p>
                  <p>
                    <strong>Channels:</strong>{" "}
                    {form.channels.join(", ") || "None selected"}
                  </p>
                  <p>
                    <strong>Priority:</strong>{" "}
                    {form.campaign_type === "Emergency Alert"
                      ? "High"
                      : form.priority}
                  </p>
                  <p>
                    <strong>Status:</strong> Draft
                  </p>
                  <p>
                    Saving will create a draft. You can update its status later.
                  </p>
                </div>
              )}

              <div className="task-actions">
                {step > 1 && (
                  <button
                    type="button"
                    className="button-secondary"
                    onClick={() => setStep(step - 1)}
                  >
                    Previous
                  </button>
                )}

                {step < 4 ? (
                  <button
                    type="button"
                    className="button-primary"
                    onClick={() => {
                      setStep((current) => {
                        const nextStep = Math.min(current + 1, 4);
                        console.log("Campaign step:", current, "→", nextStep);
                        return nextStep;
                      });
                    }}
                  >
                    Next
                  </button>
                ) : (
                  <button type="submit" className="button-primary">
                    Save as Draft
                  </button>
                )}

                <button
                  type="button"
                  className="button-secondary"
                  onClick={resetForm}
                >
                  Cancel
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      <section className="task-card">
        <div className="section-heading">
          <h2>Campaigns</h2>
          <input
            placeholder="Search campaigns..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <select
            aria-label="Filter campaigns by status"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
          >
            <option value="">All statuses</option>
            {statuses.map((status) => (
              <option key={status}>{status}</option>
            ))}
          </select>
        </div>

        <div className="template-list campaign-card-grid">
          {campaigns.map((campaign) => (
            <article className="template-item campaign-card" key={campaign.id}>
              <div className="campaign-card-main">
                <div className="campaign-card-topline">
                  <span
                    className={`campaign-type-pill type-${campaign.campaign_type?.toLowerCase().replaceAll(" ", "-")}`}
                  >
                    {campaign.campaign_type}
                  </span>
                  <span
                    className={`status-badge status-${campaign.status.toLowerCase().replaceAll(" ", "-")}`}
                  >
                    {campaign.status}
                  </span>
                </div>
                <h3>{campaign.title}</h3>
                <p className="campaign-description">
                  {campaign.description ||
                    "No campaign description has been added yet."}
                </p>
                <div className="campaign-detail-grid">
                  <div className="campaign-detail-priority">
                    <span>Priority</span>
                    <strong
                      className={`priority-value priority-${campaign.priority?.toLowerCase() || "normal"}`}
                    >
                      {campaign.priority}
                    </strong>
                  </div>
                  <div className="campaign-detail-schedule">
                    <span>Schedule</span>
                    <strong>
                      {campaign.start_date || campaign.end_date
                        ? `${formatCampaignDate(campaign.start_date)} – ${formatCampaignDate(campaign.end_date)}`
                        : "Dates not set"}
                    </strong>
                  </div>
                </div>
                <div
                  className="campaign-channel-list"
                  aria-label="Delivery channels"
                >
                  {(campaign.channels || []).length ? (
                    campaign.channels.map((channel) => (
                      <span
                        className={`channel-badge channel-${channel.toLowerCase()}`}
                        key={channel}
                      >
                        {channel}
                      </span>
                    ))
                  ) : (
                    <span className="campaign-no-channels">
                      No channels selected
                    </span>
                  )}
                </div>
              </div>
              <div className="task-actions campaign-card-actions">
                <Link
                  className="button-primary"
                  to={`/dashboard/content-studio?campaign_id=${campaign.id}`}
                >
                  Build content <span aria-hidden="true">→</span>
                </Link>
                {[
                  "Approved",
                  "Scheduled",
                  "Running",
                  "Completed",
                  "Failed",
                ].includes(campaign.status) && (
                  <Link
                    className="button-primary"
                    to={`/dashboard/campaigns/${campaign.id}/launch`}
                  >
                    {["Approved", "Scheduled"].includes(campaign.status)
                      ? "Launch"
                      : "Delivery"}{" "}
                    <span aria-hidden="true">→</span>
                  </Link>
                )}
                <button
                  className="button-secondary"
                  onClick={() => editCampaign(campaign)}
                >
                  Edit
                </button>

                <button
                  className="button-secondary"
                  onClick={() => viewCampaign(campaign)}
                >
                  View
                </button>

                <button
                  className="button-secondary"
                  onClick={() => cloneCampaign(campaign.id)}
                >
                  Clone
                </button>

                <button
                  className="button-danger"
                  onClick={() => deleteCampaign(campaign.id)}
                >
                  Delete
                </button>

                <select
                  aria-label={`Change status for ${campaign.title}`}
                  value={campaign.status}
                  onChange={(event) =>
                    changeStatus(campaign.id, event.target.value)
                  }
                >
                  {statuses.map((status) => (
                    <option key={status}>{status}</option>
                  ))}
                </select>
              </div>
            </article>
          ))}

          {campaigns.length === 0 && <p>No campaigns found.</p>}
        </div>
      </section>
    </main>
  );
}
