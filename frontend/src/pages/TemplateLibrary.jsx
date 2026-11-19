import { useEffect, useState } from "react";
import { FileText, Pencil, Plus, Search, Tag, Trash2, X } from "lucide-react";
import { api } from "../services/api";
import MessagePreview from "../components/MessagePreview";
import "../App.css";
function getCurrentUserId() {
  let user;
  try {
    user = JSON.parse(localStorage.getItem("user") || "null");
  } catch {
    throw new Error("Your saved user session is invalid. Please sign in again.");
  }

  const userId = Number(user?.user_id);
  if (!Number.isInteger(userId) || userId < 1) {
    throw new Error("Could not identify the signed-in user. Please sign in again.");
  }
  return userId;
}

function renderPreview(content) {
  return content
    .replace(/\{name\}/gi, "Ananya")
    .replace(/\{area\}/gi, "Bengaluru");
}

const emptyForm = {
  name: "",
  template_type: "Awareness",
  content: "",
  category: "General",
  tags: "",
  language: "English",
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
    let active = true;
    async function fetchTemplates() {
      try {
        const response = await api.get("/api/templates/", {
          params: {
            search: search || undefined,
            category: categoryFilter || undefined,
          },
        });
        if (active) setTemplates(response.data);
      } catch (error) {
        if (active) setMessage(error.response?.data?.detail || error.message);
      }
    }
    fetchTemplates();
    return () => {
      active = false;
    };
  }, [search, categoryFilter]);

  function updateField(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
    if (name === "content") setPreview(renderPreview(value));
  }

  async function saveTemplate(event) {
    event.preventDefault();
    setMessage("");

    try {
      const payload = {
        ...form,
        tags: form.tags
          .split(",")
          .map((tag) => tag.trim())
          .filter(Boolean),
        ...(!editingId && { created_by: getCurrentUserId() }),
      };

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
    setPreview(renderPreview(form.content));
  }

  return (
    <main className="task-page template-page">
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
          <Plus size={17} /> New template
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
        <div className="template-library-heading">
          <div>
            <span className="eyebrow">Reusable content</span>
            <h2>Saved templates <span className="template-count">{templates.length}</span></h2>
          </div>
          <label className="template-search"><Search size={17} /><input
            aria-label="Search templates"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search by title, message, or tag"
          /></label>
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
                className={`category-filter ${(category === "All" ? "" : category) === categoryFilter ? "is-active" : ""}`}
                onClick={() =>
                  setCategoryFilter(category === "All" ? "" : category)
                }
              >
                {category}
              </button>
            ))}
          </div>
        </div>

        <div className="template-list template-card-grid">
          {templates.map((template) => (
            <article className="template-item library-template-card" key={template.id}>
              <div className="library-template-content">
                <div className="library-template-meta">
                  <span className="template-category-pill">{template.category}</span>
                  <span>{template.language}</span>
                </div>
                <h3><FileText size={18} />{template.name}</h3>
                <p className="template-type">{template.template_type}</p>
                <p className="template-message-preview">{template.content}</p>
                <MessagePreview
                  title={template.name}
                  subtitle={`${template.language} · Sample values shown`}
                  text={renderPreview(template.content)}
                  language={template.language}
                />
                {(template.tags || []).length > 0 && (
                  <div className="template-tags">
                    {(template.tags || []).map((tag) => <span key={tag}><Tag size={12} />{tag}</span>)}
                  </div>
                )}
              </div>
              <div className="task-actions library-template-actions">
                <button
                  className="button-secondary"
                  onClick={() => editTemplate(template)}
                >
                  <Pencil size={15} />
                  Edit
                </button>
                <button
                  className="button-danger"
                  onClick={() => deleteTemplate(template.id)}
                >
                  <Trash2 size={15} />
                  Delete
                </button>
              </div>
            </article>
          ))}

          {templates.length === 0 && <div className="template-empty"><FileText size={26} /><strong>No templates found</strong><span>Try another search or create a reusable message template.</span></div>}
        </div>
      </section>
    </main>
  );
}
