import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { api } from "../services/api";

const emptyForm = {
  name: "",
  template_type: "Awareness",
  content: "",
  category: "General",
  tags: "",
  language: "English",
  created_by: "1",
};

export default function TemplateLibrary() {
  const [templates, setTemplates] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [preview, setPreview] = useState("");
  const [message, setMessage] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [showForm, setShowForm] = useState(false);

  async function loadTemplates() {
    try {
      const response = await api.get("/api/templates/", {
        params: {
          search: search || undefined,
          category: categoryFilter || undefined,
        },
      });
      setTemplates(response.data);
    } catch (error) {
      setMessage(error.response?.data?.detail || error.message);
    }
  }

  useEffect(() => {
    loadTemplates();
  }, [search, categoryFilter]);

  function updateField(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  async function saveTemplate(event) {
    event.preventDefault();
    setMessage("");

    const payload = {
      ...form,
      tags: form.tags
        .split(",")
        .map((tag) => tag.trim())
        .filter(Boolean),
      created_by: Number(form.created_by),
    };

    try {
      if (editingId) {
        await api.put(`/api/templates/${editingId}`, payload);
        setMessage("Template updated successfully.");
      } else {
        await api.post("/api/templates/", payload);
        setMessage("Template created successfully.");
      }

      setForm(emptyForm);
      setEditingId(null);
      setPreview("");
      setShowForm(false);
      await loadTemplates();
    } catch (error) {
      setMessage(error.response?.data?.detail || error.message);
    }
  }

  async function deleteTemplate(id) {
    if (!window.confirm("Delete this template?")) return;

    try {
      await api.delete(`/api/templates/${id}`);
      setMessage("Template deleted.");
      await loadTemplates();
    } catch (error) {
      setMessage(error.response?.data?.detail || error.message);
    }
  }

  function editTemplate(template) {
    setEditingId(template.id);
    setForm({
      name: template.name,
      template_type: template.template_type,
      content: template.content,
      category: template.category,
      tags: (template.tags || []).join(", "),
      language: template.language,
      created_by: String(template.created_by),
    });
    setPreview("");
    setShowForm(true);
  }

  function closeForm() {
    setEditingId(null);
    setForm(emptyForm);
    setPreview("");
    setShowForm(false);
  }

function createPreview() {
  setPreview(form.content);
}

  return (
    <main className="task-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">CONTENT MANAGEMENT</p>
          <h1>Template Library</h1>
          <p>
            Create reusable messages for awareness campaigns and public
            announcements.
          </p>
        </div>
        <button
          className="button-primary"
          onClick={() => {
            setEditingId(null);
            setForm(emptyForm);
            setPreview("");
            setShowForm(true);
          }}
        >
          + New Template
        </button>
      </header>

      {message && <p className="notice">{message}</p>}

      {showForm && (
      <div className="modal-backdrop" role="dialog" aria-modal="true">
      <section className="task-card modal-card">
        <button type="button" className="modal-close" aria-label="Close form" onClick={closeForm}>
            <X size={18} />
          </button>
        <h2>{editingId ? "Edit template" : "Create a template"}</h2>

        <form onSubmit={saveTemplate} className="task-form">
          <label>
            Template title
            <input
              name="name"
              value={form.name}
              onChange={updateField}
              required
            />
          </label>

          <div className="form-grid">
            <label>
              Category
              <select
                name="category"
                value={form.category}
                onChange={updateField}
              >
                <option>General</option>
                <option>Health</option>
                <option>Education</option>
                <option>Emergency</option>
                <option>Environment</option>
                <option>Organization</option>
              </select>
            </label>

            <label>
              Language
              <select
                name="language"
                value={form.language}
                onChange={updateField}
              >
                <option>English</option>
                <option>Kannada</option>
                <option>Hindi</option>
                <option>Tamil</option>
                <option>Telugu</option>
                <option>Malayalam</option>
              </select>
            </label>
          </div>

          <label>
            Template type
            <select
              name="template_type"
              value={form.template_type}
              onChange={updateField}
            >
              <option>Awareness</option>
              <option>Emergency Alert</option>
              <option>Educational</option>
              <option>Organizational Announcement</option>
            </select>
          </label>

          <label>
            Message body
            <textarea
              name="content"
              value={form.content}
              onChange={updateField}
              rows="5"
              placeholder="Hello {name}, an awareness event is taking place in {area}."
              required
            />
          </label>

          <p className="helper-text">
            Available placeholders: <code>{"{name}"}</code> and{" "}
            <code>{"{area}"}</code>
          </p>

          <label>
            Tags (comma-separated)
            <input
              name="tags"
              value={form.tags}
              onChange={updateField}
              placeholder="health, community, awareness"
            />
          </label>

          <label>
            Existing user ID
            <input
              name="created_by"
              type="number"
              min="1"
              value={form.created_by}
              onChange={updateField}
              required
            />
          </label>

          <div className="task-actions">
            <button
              type="button"
              className="button-secondary"
              onClick={createPreview}
            >
              Preview message
            </button>
            <button type="submit" className="button-primary">
              {editingId ? "Save changes" : "Create template"}
            </button>
            <button
              type="button"
              className="button-secondary"
              onClick={closeForm}
            >
              Cancel
            </button>
          </div>
        </form>

        {preview && (
          <div className="preview-panel">
            <h3>Live preview</h3>
            <p>{preview}</p>
          </div>
        )}
      </section>
      </div>
      )}

      <section className="task-card">
        <div className="section-heading template-toolbar">
          <h2>Saved templates</h2>
          <input
            aria-label="Search templates"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search templates..."
          />

          <div className="category-tabs">
            {[
              "All",
              "General",
              "Health",
              "Education",
              "Emergency",
              "Environment",
              "Organization",
            ].map((category) => (
              <button
                key={category}
                type="button"
                className={
                  (category === "All" ? "" : category) === categoryFilter
                    ? "button-primary"
                    : "button-secondary"
                }
                onClick={() =>
                  setCategoryFilter(category === "All" ? "" : category)
                }
              >
                {category}
              </button>
            ))}
          </div>
        </div>

        <div className="template-list">
          {templates.map((template) => (
            <article className="template-item" key={template.id}>
              <div>
                <h3>{template.name}</h3>
                <p>
                  {template.category} · {template.language}
                </p>
                <p>{template.content}</p>
                <p className="helper-text">
                  {(template.tags || []).map((tag) => `#${tag}`).join(" ")}
                </p>
              </div>

              <div className="task-actions">
                <button
                  className="button-secondary"
                  onClick={() => editTemplate(template)}
                >
                  Edit
                </button>
                <button
                  className="button-danger"
                  onClick={() => deleteTemplate(template.id)}
                >
                  Delete
                </button>
              </div>
            </article>
          ))}

          {templates.length === 0 && <p>No templates found.</p>}
        </div>
      </section>
    </main>
  );
}
