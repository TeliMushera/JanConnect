import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Search,
  Plus,
  Upload,
  Download,
  RefreshCw,
  Users,
  Languages,
  MapPin,
  MessageSquare,
  Pencil,
  Trash2,
  X,
  FileSpreadsheet,
} from "lucide-react";
import { api } from "../services/api";
import "../App.css";

const LANGUAGES = [
  "English",
  "Hindi",
  "Kannada",
  "Tamil",
  "Telugu",
  "Malayalam",
  "Bengali",
  "Marathi",
  "Gujarati",
  "Punjabi",
  "Odia",
  "Urdu",
];

const CHANNELS = ["SMS", "Email", "WhatsApp", "Push", "Web"];

const EMPTY_FORM = {
  name: "",
  email: "",
  phone: "",
  age: "",
  gender: "",
  city: "",
  state: "",
  preferred_language: "English",
  occupation: "",
  organization_department: "",
  preferred_channel: "SMS",
  consent_status: false,
};

function AudienceManagement() {
  const [searchParams] = useSearchParams();
  const [members, setMembers] = useState([]);
  const [stats, setStats] = useState({
    total_members: 0,
    by_language: {},
    by_city: {},
    by_channel: {},
  });

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [search, setSearch] = useState("");
  const [language, setLanguage] = useState(() => searchParams.get("language") || "");
  const [city, setCity] = useState("");
  const [occupation, setOccupation] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);
  const [pageSize] = useState(10);
  const [total, setTotal] = useState(0);

  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadFile, setUploadFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadSummary, setUploadSummary] = useState(null);

  const [deleteMember, setDeleteMember] = useState(null);

  async function loadStats() {
    try {
      const response = await api.get("/api/audience/stats");
      setStats(response.data);
    } catch (err) {
      console.error("Could not load audience statistics:", err);
    }
  }

  async function loadMembers() {
    setLoading(true);
    setError("");

    try {
      const params = {
        page,
        page_size: pageSize,
        sort_by: sortBy,
        sort_order: sortOrder,
      };

      if (search.trim()) params.search = search.trim();
      if (language) params.language = language;
      if (city) params.city = city;
      if (occupation) params.occupation = occupation;

      const response = await api.get("/api/audience/", { params });

      // Supports either a paginated response object or a plain array.
      if (Array.isArray(response.data)) {
        setMembers(response.data);
        setTotal(response.data.length);
      } else {
        setMembers(
          response.data.items ||
            response.data.members ||
            response.data.results ||
            [],
        );
        setTotal(
          response.data.total ??
            response.data.total_count ??
            response.data.count ??
            0,
        );
      }
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Could not load audience members. Check that the backend is running.",
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadMembers();
      loadStats();
    }, 0);
    return () => window.clearTimeout(timer);
    // Load again when the search, filters, sorting or page changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, search, language, city, occupation, sortBy, sortOrder]);

  function openAddForm() {
    setEditingId(null);
    setForm({ ...EMPTY_FORM });
    setError("");
    setNotice("");
    setFormOpen(true);
  }

  function openEditForm(member) {
    setEditingId(member.id);
    setForm({
      ...EMPTY_FORM,
      ...member,
      age: member.age ?? "",
      consent_status: Boolean(member.consent_status),
    });
    setError("");
    setNotice("");
    setFormOpen(true);
  }

  function updateForm(event) {
    const { name, value, type, checked } = event.target;

    setForm((current) => ({
      ...current,
      [name]: type === "checkbox" ? checked : value,
    }));
  }

  async function saveMember(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");

    const payload = {
      ...form,
      age: form.age === "" ? null : Number(form.age),
      email: form.email.trim() || null,
      phone: form.phone.trim() || null,
      gender: form.gender || null,
      city: form.city.trim() || null,
      state: form.state.trim() || null,
      occupation: form.occupation.trim() || null,
      organization_department: form.organization_department.trim() || null,
    };

    try {
      if (editingId !== null) {
        await api.put(`/api/audience/${editingId}`, payload);
        setNotice("Audience member updated successfully.");
      } else {
        await api.post("/api/audience/", payload);
        setNotice("Audience member added successfully.");
      }

      setFormOpen(false);
      setPage(1);
      await Promise.all([loadMembers(), loadStats()]);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Could not save the audience member. Check the entered details.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function confirmDelete() {
    if (!deleteMember) return;

    setError("");
    setNotice("");

    try {
      await api.delete(`/api/audience/${deleteMember.id}`);
      setNotice("Audience member deleted successfully.");
      setDeleteMember(null);

      const nextPage = members.length === 1 && page > 1 ? page - 1 : page;
      setPage(nextPage);

      await Promise.all([loadMembers(), loadStats()]);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Could not delete this audience member.",
      );
      setDeleteMember(null);
    }
  }

  function downloadTemplate() {
    const headers = [
      "name",
      "email",
      "phone",
      "age",
      "gender",
      "city",
      "state",
      "preferred_language",
      "occupation",
      "organization_department",
      "preferred_channel",
      "consent_status",
    ];

    const sample = [
      "Ananya Rao",
      "ananya@example.com",
      "9000000101",
      "22",
      "Female",
      "Bengaluru",
      "Karnataka",
      "Kannada",
      "Student",
      "DSCE",
      "SMS",
      "true",
    ];

    const csv = [headers, sample]
      .map((row) =>
        row.map((value) => `"${String(value).replace(/"/g, '""')}"`).join(","),
      )
      .join("\r\n");

    const blob = new Blob([csv], {
      type: "text/csv;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "janconnect_audience_template.csv";
    link.click();

    URL.revokeObjectURL(url);
  }

  async function uploadAudience(event) {
    event.preventDefault();

    if (!uploadFile) {
      setError("Choose a CSV or Excel file first.");
      return;
    }

    setUploading(true);
    setError("");
    setNotice("");
    setUploadSummary(null);

    const data = new FormData();
    data.append("file", uploadFile);

    try {
      const response = await api.post("/api/audience/bulk-upload", data, {
        timeout: 120000,
      });

      setUploadSummary(response.data);
      setUploadFile(null);
      setPage(1);

      await Promise.all([loadMembers(), loadStats()]);

      if (response.data.failed === 0) {
        setNotice(
          `${response.data.added} audience members imported successfully.`,
        );
      } else {
        setNotice(
          `Import completed: ${response.data.added} added and ${response.data.failed} failed.`,
        );
      }
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Upload failed. Check the file format and try again.",
      );
    } finally {
      setUploading(false);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <main className="audience-page">
      <div className="audience-heading">
        <div>
          <p className="audience-eyebrow">AUDIENCE MANAGEMENT</p>
          <h1>Audience</h1>
          <p className="audience-subtitle">
            Manage your community and their communication preferences.
          </p>
        </div>

        <div className="audience-heading-actions">
          <button
            type="button"
            className="audience-button audience-button-secondary"
            onClick={() => {
              setUploadSummary(null);
              setUploadFile(null);
              setUploadOpen(true);
              setError("");
            }}
          >
            <Upload size={17} /> Import audience
          </button>

          <button
            type="button"
            className="audience-button audience-button-primary"
            onClick={openAddForm}
          >
            <Plus size={17} /> Add member
          </button>
        </div>
      </div>

      {notice && (
        <div className="audience-notice" role="status">
          {notice}
          <button
            type="button"
            aria-label="Dismiss message"
            onClick={() => setNotice("")}
          >
            <X size={16} />
          </button>
        </div>
      )}

      {error && (
        <div className="audience-error" role="alert">
          {error}
          <button
            type="button"
            aria-label="Dismiss error"
            onClick={() => setError("")}
          >
            <X size={16} />
          </button>
        </div>
      )}

      <section className="audience-stat-grid" aria-label="Audience statistics">
        <article className="audience-stat-card">
          <span className="audience-stat-icon">
            <Users size={20} />
          </span>
          <p>Total audience</p>
          <strong>{stats.total_members ?? 0}</strong>
          <small>Registered members</small>
        </article>

        <article className="audience-stat-card">
          <span className="audience-stat-icon">
            <Languages size={20} />
          </span>
          <p>Languages</p>
          <strong>{Object.keys(stats.by_language || {}).length}</strong>
          <small>Preferred languages</small>
        </article>

        <article className="audience-stat-card">
          <span className="audience-stat-icon">
            <MapPin size={20} />
          </span>
          <p>Cities</p>
          <strong>{Object.keys(stats.by_city || {}).length}</strong>
          <small>Locations represented</small>
        </article>

        <article className="audience-stat-card">
          <span className="audience-stat-icon">
            <MessageSquare size={20} />
          </span>
          <p>Channels</p>
          <strong>{Object.keys(stats.by_channel || {}).length}</strong>
          <small>Communication preferences</small>
        </article>
      </section>

      <section className="audience-table-card">
        <div className="audience-table-heading">
          <div>
            <h2>Audience members</h2>
            <p>Search, filter and manage your contacts.</p>
          </div>

          <div className="audience-heading-actions">
            <button
              type="button"
              className="audience-clear-filters"
              onClick={() => {
                setSearch("");
                setLanguage("");
                setCity("");
                setOccupation("");
                setSortBy("created_at");
                setSortOrder("desc");
                setPage(1);
              }}
            >
              Clear Filters
            </button>

            <button
              type="button"
              className="audience-icon-button"
              onClick={() => {
                loadMembers();
                loadStats();
              }}
              title="Refresh audience"
              aria-label="Refresh audience"
            >
              <RefreshCw size={17} />
            </button>
          </div>
        </div>

        <div className="audience-filters">
          <label className="audience-search">
            <Search size={17} />
            <input
              type="search"
              placeholder="Search name, email or phone..."
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
            />
          </label>

          <select
            aria-label="Filter by language"
            value={language}
            onChange={(event) => {
              setLanguage(event.target.value);
              setPage(1);
            }}
          >
            <option value="">All languages</option>
            {LANGUAGES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>

          <input
            aria-label="Filter by city"
            placeholder="Filter by city"
            value={city}
            onChange={(event) => {
              setCity(event.target.value);
              setPage(1);
            }}
          />

          <input
            aria-label="Filter by occupation"
            placeholder="Filter by occupation"
            value={occupation}
            onChange={(event) => {
              setOccupation(event.target.value);
              setPage(1);
            }}
          />

          <select
            aria-label="Sort audience"
            value={`${sortBy}:${sortOrder}`}
            onChange={(event) => {
              const [field, order] = event.target.value.split(":");
              setSortBy(field);
              setSortOrder(order);
              setPage(1);
            }}
          >
            <option value="created_at:desc">Newest first</option>
            <option value="created_at:asc">Oldest first</option>
            <option value="name:asc">Name A–Z</option>
            <option value="name:desc">Name Z–A</option>
            <option value="city:asc">City A–Z</option>
            <option value="id:desc">ID: newest first</option>
          </select>
        </div>

        <div className="audience-table-wrap">
          <table className="audience-table">
            <thead>
              <tr>
                <th>Member</th>
                <th>Location</th>
                <th>Language</th>
                <th>Occupation</th>
                <th>Channel</th>
                <th>Consent</th>
                <th>Actions</th>
              </tr>
            </thead>

            <tbody>
              {loading ? (
                <tr>
                  <td colSpan="7" className="audience-empty">
                    Loading audience members...
                  </td>
                </tr>
              ) : members.length === 0 ? (
                <tr>
                  <td colSpan="7" className="audience-empty">
                    No audience members found. Add a member or change your
                    filters.
                  </td>
                </tr>
              ) : (
                members.map((member) => (
                  <tr key={member.id}>
                    <td>
                      <div className="audience-member-name">{member.name}</div>
                      <div className="audience-member-contact">
                        {member.email || member.phone || "No contact details"}
                      </div>
                    </td>
                    <td>
                      {member.city || "—"}
                      {member.state ? `, ${member.state}` : ""}
                    </td>
                    <td>
                      <span className="audience-language-tag">
                        {member.preferred_language || "English"}
                      </span>
                    </td>
                    <td>{member.occupation || "—"}</td>
                    <td>{member.preferred_channel || "—"}</td>
                    <td>
                      <span
                        className={`audience-consent ${
                          member.consent_status ? "is-consented" : "is-pending"
                        }`}
                      >
                        {member.consent_status ? "Consented" : "Not given"}
                      </span>
                    </td>
                    <td>
                      <div className="audience-row-actions">
                        <button
                          type="button"
                          className="audience-icon-button"
                          aria-label={`Edit ${member.name}`}
                          title="Edit member"
                          onClick={() => openEditForm(member)}
                        >
                          <Pencil size={16} />
                        </button>
                        <button
                          type="button"
                          className="audience-icon-button audience-delete-button"
                          aria-label={`Delete ${member.name}`}
                          title="Delete member"
                          onClick={() => setDeleteMember(member)}
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="audience-pagination">
          <span>
            {total === 0
              ? "No results"
              : `Showing ${(page - 1) * pageSize + 1}–${Math.min(
                  page * pageSize,
                  total,
                )} of ${total} members`}
          </span>

          <div>
            <button
              type="button"
              disabled={page <= 1 || loading}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              Previous
            </button>
            <span>
              Page {page} of {totalPages}
            </span>
            <button
              type="button"
              disabled={page >= totalPages || loading}
              onClick={() =>
                setPage((current) => Math.min(totalPages, current + 1))
              }
            >
              Next
            </button>
          </div>
        </div>
      </section>

      {formOpen && (
        <div className="audience-modal-backdrop">
          <section
            className="audience-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="audience-form-title"
          >
            <div className="audience-modal-heading">
              <div>
                <p className="audience-eyebrow">
                  {editingId !== null ? "UPDATE CONTACT" : "NEW CONTACT"}
                </p>
                <h2 id="audience-form-title">
                  {editingId !== null
                    ? "Edit audience member"
                    : "Add audience member"}
                </h2>
              </div>
              <button
                type="button"
                className="audience-icon-button"
                aria-label="Close form"
                onClick={() => setFormOpen(false)}
              >
                <X size={19} />
              </button>
            </div>

            <form onSubmit={saveMember}>
              <div className="audience-form-grid">
                <label>
                  Full name *
                  <input
                    name="name"
                    value={form.name}
                    onChange={updateForm}
                    required
                    maxLength={100}
                  />
                </label>

                <label>
                  Email
                  <input
                    name="email"
                    type="email"
                    value={form.email || ""}
                    onChange={updateForm}
                  />
                </label>

                <label>
                  Phone
                  <input
                    name="phone"
                    type="tel"
                    value={form.phone || ""}
                    onChange={updateForm}
                    maxLength={20}
                  />
                </label>

                <label>
                  Age
                  <input
                    name="age"
                    type="number"
                    min="0"
                    max="120"
                    value={form.age}
                    onChange={updateForm}
                  />
                </label>

                <label>
                  Gender
                  <select
                    name="gender"
                    value={form.gender || ""}
                    onChange={updateForm}
                  >
                    <option value="">Select gender</option>
                    <option value="Female">Female</option>
                    <option value="Male">Male</option>
                    <option value="Other">Other</option>
                    <option value="Prefer not to say">Prefer not to say</option>
                  </select>
                </label>

                <label>
                  Preferred language *
                  <select
                    name="preferred_language"
                    value={form.preferred_language}
                    onChange={updateForm}
                    required
                  >
                    {LANGUAGES.map((item) => (
                      <option key={item} value={item}>
                        {item}
                      </option>
                    ))}
                  </select>
                </label>

                <label>
                  City
                  <input
                    name="city"
                    value={form.city || ""}
                    onChange={updateForm}
                    maxLength={100}
                  />
                </label>

                <label>
                  State
                  <input
                    name="state"
                    value={form.state || ""}
                    onChange={updateForm}
                    maxLength={100}
                  />
                </label>

                <label>
                  Occupation
                  <input
                    name="occupation"
                    value={form.occupation || ""}
                    onChange={updateForm}
                    maxLength={100}
                  />
                </label>

                <label>
                  Organisation / Department
                  <input
                    name="organization_department"
                    value={form.organization_department || ""}
                    onChange={updateForm}
                    maxLength={100}
                  />
                </label>

                <label>
                  Preferred channel *
                  <select
                    name="preferred_channel"
                    value={form.preferred_channel}
                    onChange={updateForm}
                    required
                  >
                    {CHANNELS.map((item) => (
                      <option key={item} value={item}>
                        {item}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <label className="audience-consent-field">
                <input
                  type="checkbox"
                  name="consent_status"
                  checked={Boolean(form.consent_status)}
                  onChange={updateForm}
                />
                This person has consented to receive communications.
              </label>

              <div className="audience-modal-actions">
                <button
                  type="button"
                  className="audience-button audience-button-secondary"
                  onClick={() => setFormOpen(false)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="audience-button audience-button-primary"
                  disabled={saving}
                >
                  {saving
                    ? "Saving..."
                    : editingId !== null
                      ? "Save changes"
                      : "Add member"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      {uploadOpen && (
        <div className="audience-modal-backdrop">
          <section
            className="audience-modal audience-upload-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="audience-upload-title"
          >
            <div className="audience-modal-heading">
              <div>
                <p className="audience-eyebrow">BULK IMPORT</p>
                <h2 id="audience-upload-title">Import audience members</h2>
                <p>Upload a CSV or Excel spreadsheet.</p>
              </div>
              <button
                type="button"
                className="audience-icon-button"
                aria-label="Close upload"
                onClick={() => setUploadOpen(false)}
              >
                <X size={19} />
              </button>
            </div>

            <button
              type="button"
              className="audience-template-button"
              onClick={downloadTemplate}
            >
              <Download size={17} /> Download CSV template
            </button>

            <form onSubmit={uploadAudience}>
              <label className="audience-dropzone">
                <FileSpreadsheet size={32} />
                <strong>
                  {uploadFile ? uploadFile.name : "Choose your spreadsheet"}
                </strong>
                <span>CSV, XLSX or XLS file</span>
                <input
                  type="file"
                  accept=".csv,.xlsx,.xls"
                  onChange={(event) => {
                    setUploadFile(event.target.files?.[0] || null);
                    setUploadSummary(null);
                  }}
                />
              </label>

              <p className="audience-upload-hint">
                Your file must contain a <code>name</code> column. Other columns
                can include email, phone, city, state, preferred_language,
                occupation, organization_department, preferred_channel and
                consent_status.
              </p>

              <div className="audience-modal-actions">
                <button
                  type="button"
                  className="audience-button audience-button-secondary"
                  onClick={() => setUploadOpen(false)}
                >
                  Close
                </button>
                <button
                  type="submit"
                  className="audience-button audience-button-primary"
                  disabled={uploading || !uploadFile}
                >
                  <Upload size={16} />
                  {uploading ? "Importing..." : "Upload file"}
                </button>
              </div>
            </form>

            {uploadSummary && (
              <div className="audience-upload-results">
                <h3>Import summary</h3>
                <div className="audience-upload-counts">
                  <span>
                    Total rows: <strong>{uploadSummary.total_rows}</strong>
                  </span>
                  <span>
                    Added: <strong>{uploadSummary.added}</strong>
                  </span>
                  <span>
                    Failed: <strong>{uploadSummary.failed}</strong>
                  </span>
                </div>

                {uploadSummary.failures?.length > 0 && (
                  <div className="audience-failures">
                    <h4>Rows that need attention</h4>
                    {uploadSummary.failures.map((failure, index) => (
                      <div key={`${failure.row}-${index}`}>
                        <strong>Row {failure.row}</strong>
                        {failure.email ? ` (${failure.email})` : ""}:{" "}
                        {failure.reason}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </section>
        </div>
      )}

      {deleteMember && (
        <div className="audience-modal-backdrop">
          <section
            className="audience-modal audience-delete-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="audience-delete-title"
          >
            <div className="audience-modal-heading">
              <div>
                <p className="audience-eyebrow">CONFIRM ACTION</p>
                <h2 id="audience-delete-title">Delete audience member?</h2>
              </div>
              <button
                type="button"
                className="audience-icon-button"
                aria-label="Close confirmation"
                onClick={() => setDeleteMember(null)}
              >
                <X size={19} />
              </button>
            </div>

            <p>
              This will permanently delete <strong>{deleteMember.name}</strong>.
              This action cannot be undone.
            </p>

            <div className="audience-modal-actions">
              <button
                type="button"
                className="audience-button audience-button-secondary"
                onClick={() => setDeleteMember(null)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="audience-button audience-button-danger"
                onClick={confirmDelete}
              >
                <Trash2 size={16} /> Delete member
              </button>
            </div>
          </section>
        </div>
      )}
    </main>
  );
}

export default AudienceManagement;
