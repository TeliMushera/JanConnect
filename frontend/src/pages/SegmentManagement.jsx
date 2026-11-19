import { useEffect, useState } from "react";
import { api } from "../services/api";
import { Plus, Trash2, Users, RefreshCw, Save, Eye, X } from "lucide-react";

const FIELDS = [
  { value: "city", label: "City", type: "text" },
  { value: "state", label: "State", type: "text" },
  { value: "preferred_language", label: "Preferred language", type: "text" },
  { value: "occupation", label: "Occupation", type: "text" },
  { value: "organization_department", label: "Department", type: "text" },
  { value: "gender", label: "Gender", type: "text" },
  { value: "age", label: "Age", type: "number" },
  {
    value: "engagement_history", label: "Engagement history", type: "engagement",
  },
];

const OPERATORS = [
  { value: "equals", label: "Equals" },
  { value: "not_equals", label: "Does not equal" },
  { value: "contains", label: "Contains" },
  { value: "greater_than", label: "Greater than" },
  { value: "greater_than_or_equal", label: "At least" },
  { value: "less_than", label: "Less than" },
  { value: "less_than_or_equal", label: "At most" },
  { value: "between", label: "Between (age)" },
  { value: "is_empty", label: "Is empty" },
  { value: "is_not_empty", label: "Is not empty" },
  { value: "opened_in_last_days", label: "Opened in last days" },
];

const newRule = () => ({
  field: "city",
  operator: "equals",
  value: "",
});

export default function SegmentManagement() {
  const [segments, setSegments] = useState([]);
  const [rules, setRules] = useState([newRule()]);
  const [logic, setLogic] = useState("AND");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [preview, setPreview] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [segmentsLoading, setSegmentsLoading] = useState(true);
  const [segmentsLoadError, setSegmentsLoadError] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [selectedSegment, setSelectedSegment] = useState(null);
  const [members, setMembers] = useState([]);
  const [languageCounts, setLanguageCounts] = useState([]);
  const [memberPage, setMemberPage] = useState(1);

  const filterRules = {
    logic,
    rules: rules.map((rule) => {
      let value = rule.value;

      if (rule.operator === "between") {
        value = {
          min: Number(rule.min),
          max: Number(rule.max),
        };
      } else if (
        [
          "greater_than",
          "greater_than_or_equal",
          "less_than",
          "less_than_or_equal",
          "opened_in_last_days",
        ].includes(rule.operator)
      ) {
        value = Number(value);
      }

      return {
        field: rule.field,
        operator: rule.operator,
        value: ["is_empty", "is_not_empty"].includes(rule.operator)
          ? null
          : value,
      };
    }),
  };

  async function loadSegments() {
    setSegmentsLoading(true);
    setSegmentsLoadError("");
    try {
      const response = await api.get("/api/segments/");
      const data = response.data;
      const loadedSegments = Array.isArray(data)
        ? data
        : data?.segments || data?.items;
      if (!Array.isArray(loadedSegments)) {
        throw new Error("The server returned an unexpected segments response.");
      }
      setSegments(loadedSegments);
    } catch (err) {
      const message =
        err.response?.data?.detail ||
        err.message ||
        "Could not load segments.";
      setError(message);
      setSegmentsLoadError(message);
    } finally {
      setSegmentsLoading(false);
    }
  }

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadSegments();
    }, 0);
    return () => window.clearTimeout(timer);
  }, []);


function updateRule(index, key, value) {
  setRules((current) =>
    current.map((rule, i) => {
      if (i !== index) return rule;

      const updated = { ...rule, [key]: value };

      if (key === "field") {
        updated.operator =
          value === "engagement_history" ? "opened_in_last_days" : "equals";
        updated.value = "";
        delete updated.min;
        delete updated.max;
      }

      if (key === "operator") {
        updated.value = "";

        if (value === "between") {
          updated.min = "";
          updated.max = "";
        } else {
          delete updated.min;
          delete updated.max;
        }
      }

      return updated;
    }),
  );

  setPreview(null);
}


  function addRule() {
    if (rules.length < 10) setRules((current) => [...current, newRule()]);
  }

  function removeRule(index) {
    setRules((current) => current.filter((_, i) => i !== index));
    setPreview(null);
  }

  async function runPreview() {
    setError("");
    setMessage("");
    setLoading(true);

    try {
      const response = await api.post("/api/segments/preview", {
        filter_rules: filterRules,
        sample_size: 5,
      });
      setPreview(response.data);
    } catch (err) {
      setError(
        err.response?.data?.detail
          ? JSON.stringify(err.response.data.detail)
          : "Preview failed. Check the filter values and try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  function startNew() {
    setEditingId(null);
    setName("");
    setDescription("");
    setRules([newRule()]);
    setLogic("AND");
    setPreview(null);
    setSelectedSegment(null);
    setMembers([]);
    setMessage("");
    setError("");
  }

  function editSegment(segment) {
    const saved = segment.filter_rules || { logic: "AND", rules: [] };
    setEditingId(segment.id);
    setName(segment.name);
    setDescription(segment.description || "");
    setLogic(saved.logic || "AND");
    setRules(
      (saved.rules || []).map((rule) => {
        if (rule.operator === "between") {
          return {
            ...rule,
            min: rule.value?.min ?? "",
            max: rule.value?.max ?? "",
            value: "",
          };
        }
        return { ...rule, value: rule.value ?? "" };
      }),
    );
    setPreview(null);
    setSelectedSegment(null);
    setError("");
    setMessage("");
    setShowForm(true);
  }

  async function saveSegment(event) {
    event.preventDefault();
    setError("");
    setMessage("");

    if (!name.trim()) {
      setError("Enter a name for this segment.");
      return;
    }

    setLoading(true);
    try {
      const payload = {
        name: name.trim(),
        description: description.trim() || null,
        filter_rules: filterRules,
      };

      if (editingId) {
        await api.put(`/api/segments/${editingId}`, payload);
        setMessage("Segment updated successfully.");
      } else {
        await api.post("/api/segments/", payload);
        setMessage("Segment created successfully.");
      }

      await loadSegments();
      setEditingId(null);
      setName("");
      setDescription("");
      setRules([newRule()]);
      setLogic("AND");
      setPreview(null);
      setShowForm(false);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save the segment.");
    } finally {
      setLoading(false);
    }
  }

  async function deleteSegment(segment) {
    if (!window.confirm(`Delete "${segment.name}"?`)) return;

    try {
      await api.delete(`/api/segments/${segment.id}`);
      setMessage("Segment deleted.");
      if (selectedSegment?.id === segment.id) {
        setSelectedSegment(null);
        setMembers([]);
      }
      await loadSegments();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not delete segment.");
    }
  }

  async function viewSegment(segment, page = 1) {
    setError("");
    setSelectedSegment(segment);
    setMemberPage(page);

    try {
      const response = await api.get(`/api/segments/${segment.id}/members`, {
        params: { page, page_size: 10 },
      });

      const data = response.data;
      const list = data.members || [];
      setMembers(list);

      const counts = {};
      list.forEach((member) => {
        const language = member.preferred_language || "Unknown";
        counts[language] = (counts[language] || 0) + 1;
      });

      setLanguageCounts(
        Object.entries(counts).map(([language, count]) => ({
          language,
          count,
        })),
      );
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load members.");
    }
  }

  return (
    <main className="segment-page">
      <div className="segment-heading">
        <div>
          <p className="segment-eyebrow">AUDIENCE MANAGEMENT</p>
          <h1>Audience Segments</h1>
          <p>
            Build targeted groups using audience attributes and filter rules.
          </p>
        </div>
        <button
          className="segment-button primary"
          onClick={() => {
            startNew();
            setShowForm(true);
          }}
        >
          <Plus size={17} /> New segment
        </button>
      </div>

      {message && <div className="segment-notice success">{message}</div>}
      {error && <div className="segment-notice error">{error}</div>}

      {showForm && (
      <div className="modal-backdrop" role="dialog" aria-modal="true">
      <section className="segment-card modal-card modal-wide">
        <button type="button" className="modal-close" aria-label="Close form" onClick={() => { startNew(); setShowForm(false); }}>
          <X size={18} />
        </button>
        <div className="segment-card-heading">
          <div>
            <h2>{editingId ? "Edit segment" : "Build a segment"}</h2>
            <p>Choose rules and preview the matching audience before saving.</p>
          </div>
          <Users size={23} />
        </div>

        <form onSubmit={saveSegment}>
          <div className="segment-form-grid">
            <label>
              Segment name
              <input
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="e.g. Chennai Tamil-speaking farmers"
                maxLength={100}
                required
              />
            </label>
            <label>
              Description
              <input
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                placeholder="What is this audience for?"
              />
            </label>
          </div>

          <div className="segment-rules-title">
            <h3>Filter rules</h3>
            <select
              value={logic}
              onChange={(event) => {
                setLogic(event.target.value);
                setPreview(null);
              }}
            >
              <option value="AND">Match ALL rules (AND)</option>
              <option value="OR">Match ANY rule (OR)</option>
            </select>
          </div>

          <div className="segment-rule-list">
            {rules.map((rule, index) => {
              const field = FIELDS.find((item) => item.value === rule.field);
              const isAge = field?.type === "number";
              const isEngagement = field?.type === "engagement";
              return (
                <div className="segment-rule" key={index}>
                  <span className="rule-index">{index + 1}</span>
                  <select
                    aria-label="Filter field"
                    value={rule.field}
                    onChange={(event) =>
                      updateRule(index, "field", event.target.value)
                    }
                  >
                    {FIELDS.map((item) => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}
                  </select>

                  <select
                    aria-label="Filter operator"
                    value={rule.operator}
                    onChange={(event) =>
                      updateRule(index, "operator", event.target.value)
                    }
                  >
                    {(isEngagement
                      ? [
                          {
                            value: "opened_in_last_days",
                            label: "Opened in last days",
                          },
                        ]
                      : OPERATORS.filter(
                          (op) =>
                            isAge ||
                            ![
                              "greater_than",
                              "greater_than_or_equal",
                              "less_than",
                              "less_than_or_equal",
                              "between",
                              "opened_in_last_days",
                            ].includes(op.value),
                        )
                    ).map((op) => (
                      <option key={op.value} value={op.value}>
                        {op.label}
                      </option>
                    ))}
                  </select>

                  {rule.operator === "between" ? (
                    <>
                      <input
                        type="number"
                        placeholder="Min age"
                        value={rule.min ?? ""}
                        onChange={(event) =>
                          updateRule(index, "min", event.target.value)
                        }
                        required
                      />
                      <input
                        type="number"
                        placeholder="Max age"
                        value={rule.max ?? ""}
                        onChange={(event) =>
                          updateRule(index, "max", event.target.value)
                        }
                        required
                      />
                    </>
                  ) : ["is_empty", "is_not_empty"].includes(rule.operator) ? (
                    <span className="segment-no-value">No value needed</span>
                  ) : (
                    <input
                      type={isAge || isEngagement ? "number" : "text"}
                      min={isEngagement ? 1 : undefined}
                      step={isEngagement ? 1 : undefined}
                      placeholder={
                        isEngagement
                          ? "Number of days (e.g. 30)"
                          : isAge
                            ? "Enter age"
                            : "Enter value"
                      }
                      value={rule.value}
                      onChange={(event) =>
                        updateRule(index, "value", event.target.value)
                      }
                      required
                    />
                  )}

                  <button
                    type="button"
                    className="icon-button"
                    aria-label="Remove rule"
                    disabled={rules.length === 1}
                    onClick={() => removeRule(index)}
                  >
                    <Trash2 size={17} />
                  </button>
                </div>
              );
            })}
          </div>

          <div className="segment-rule-actions">
            <button
              type="button"
              className="segment-button secondary"
              onClick={addRule}
            >
              <Plus size={16} /> Add rule
            </button>
            <button
              type="button"
              className="segment-button dark"
              onClick={runPreview}
              disabled={loading}
            >
              <Eye size={16} /> {loading ? "Checking..." : "Preview audience"}
            </button>
          </div>

          {preview && (
            <div className="segment-preview">
              <div className="segment-preview-count">
                <span>Matching audience</span>
                <strong>{preview.member_count}</strong>
                <small>members match these rules</small>
              </div>
              <div className="segment-preview-sample">
                <h3>Sample members</h3>
                {preview.sample_members.length === 0 ? (
                  <p>No members match these rules yet.</p>
                ) : (
                  preview.sample_members.map((member) => (
                    <div className="segment-member-row" key={member.id}>
                      <span className="member-avatar">
                        {(member.name || "?").charAt(0).toUpperCase()}
                      </span>
                      <span>
                        <strong>{member.name}</strong>
                        <small>
                          {[
                            member.city,
                            member.preferred_language,
                            member.occupation,
                          ]
                            .filter(Boolean)
                            .join(" · ")}
                        </small>
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          <div className="segment-save-actions">
            <button
              type="submit"
              className="segment-button primary"
              disabled={loading}
            >
              <Save size={16} />{" "}
              {loading
                ? "Saving..."
                : editingId
                  ? "Update segment"
                  : "Save segment"}
            </button>
            <button
              type="button"
              className="segment-button secondary"
              onClick={() => {
                startNew();
                setShowForm(false);
              }}
            >
              <X size={16} /> Cancel
            </button>
          </div>
        </form>
      </section>
      </div>
      )}

      <section className="segment-card">
        <div className="segment-card-heading">
          <div>
            <h2>Saved segments</h2>
            <p>Manage saved audience groups and inspect their members.</p>
          </div>
          <button
            className="icon-button"
            onClick={loadSegments}
            title="Refresh segments"
          >
            <RefreshCw size={17} />
          </button>
        </div>

        {segmentsLoading ? (
          <p className="segment-empty">Loading saved segments...</p>
        ) : segmentsLoadError ? (
          <p className="segment-empty">
            Saved segments could not be loaded. Refresh to try again.
          </p>
        ) : segments.length === 0 ? (
          <p className="segment-empty">
            No segments saved yet. Click "New segment" to create your first one.
          </p>
        ) : (
          <div className="segment-table-wrap">
            <table className="segment-table">
              <thead>
                <tr>
                  <th>Segment</th>
                  <th>Rules</th>
                  <th>Members</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {segments.map((segment) => (
                  <tr key={segment.id}>
                    <td>
                      <strong>{segment.name}</strong>
                      <small>{segment.description || "No description"}</small>
                    </td>
                    <td>
                      {(segment.filter_rules?.rules || []).length} rules ·{" "}
                      {segment.filter_rules?.logic || "AND"}
                    </td>
                    <td>
                      {segment.member_count ?? "—"}
                      {segment.member_count_error && (
                        <small className="segment-count-error" role="status">
                          Count unavailable: {segment.member_count_error}
                        </small>
                      )}
                    </td>
                    <td>
                      <div className="segment-row-actions">
                        <button
                          className="text-action"
                          onClick={() => viewSegment(segment)}
                        >
                          View
                        </button>
                        <button
                          className="text-action"
                          onClick={() => editSegment(segment)}
                        >
                          Edit
                        </button>
                        <button
                          className="text-action danger"
                          onClick={() => deleteSegment(segment)}
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {selectedSegment && (
        <section className="segment-card">
          <div className="segment-card-heading">
            <div>
              <h2>{selectedSegment.name}: members</h2>
              <p>Page {memberPage} · Showing up to 10 members</p>
            </div>
            <button
              className="icon-button"
              onClick={() => setSelectedSegment(null)}
            >
              <X size={18} />
            </button>
          </div>

          {members.length === 0 ? (
            <p className="segment-empty">No matching members on this page.</p>
          ) : (
            <div className="segment-table-wrap">
              <table className="segment-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>City</th>
                    <th>Language</th>
                    <th>Occupation</th>
                  </tr>
                </thead>
                <tbody>
                  {members.map((member) => (
                    <tr key={member.id}>
                      <td>{member.name}</td>
                      <td>{member.city || "—"}</td>
                      <td>{member.preferred_language || "—"}</td>
                      <td>{member.occupation || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="segment-language">
            <h3>Language distribution on this page</h3>
            {languageCounts.length === 0 ? (
              <p>No language data available.</p>
            ) : (
              languageCounts.map(({ language, count }) => (
                <div className="language-bar-row" key={language}>
                  <span>{language}</span>
                  <div className="language-bar-track">
                    <div
                      className="language-bar-fill"
                      style={{
                        width: `${(count / Math.max(...languageCounts.map((x) => x.count))) * 100}%`,
                      }}
                    />
                  </div>
                  <strong>{count}</strong>
                </div>
              ))
            )}
          </div>

          <div className="segment-save-actions">
            <button
              className="segment-button secondary"
              disabled={memberPage <= 1}
              onClick={() => viewSegment(selectedSegment, memberPage - 1)}
            >
              Previous
            </button>
            <button
              className="segment-button secondary"
              disabled={members.length < 10}
              onClick={() => viewSegment(selectedSegment, memberPage + 1)}
            >
              Next
            </button>
          </div>
        </section>
      )}
    </main>
  );
}
