import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  CheckCircle,
  Eye,
  EyeOff,
  LoaderCircle,
  ShieldCheck,
} from "lucide-react";
import { api } from "../services/api";
import { useEffect } from "react";

const ROLES = ["Admin", "Campaign Manager", "Communication Team"];

function getPasswordStrength(password) {
  let score = 0;

  if (password.length >= 8) score++;
  if (/[A-Z]/.test(password)) score++;
  if (/[a-z]/.test(password)) score++;
  if (/\d/.test(password)) score++;
  if (/[^A-Za-z0-9]/.test(password)) score++;

  return score;
}

export default function Register() {
  const navigate = useNavigate();

  const [form, setForm] = useState({
    name: "",
    email: "",
    phone: "",
    organization_name: "",
    role: "Communication Team",
    password: "",
    confirmPassword: "",
  });

  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const strength = getPasswordStrength(form.password);

  useEffect(() => {
    if (!success) return;

    const timer = setTimeout(() => {
      navigate("/login");
    }, 1500);

    return () => clearTimeout(timer);
  }, [success, navigate]);

  function handleChange(event) {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));

    setErrors((previous) => ({
      ...previous,
      [name]: "",
    }));

    setServerError("");
  }

  function validateForm() {
    const nextErrors = {};

    if (form.name.trim().length < 2) {
      nextErrors.name = "Enter your full name.";
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
      nextErrors.email = "Enter a valid email address.";
    }

    if (
      !/^[+0-9() -]{7,20}$/.test(form.phone.trim()) ||
      (form.phone.match(/\d/g) || []).length < 7
    ) {
      nextErrors.phone = "Enter a valid phone number.";
    }

    if (form.organization_name.trim().length < 2) {
      nextErrors.organization_name = "Enter your organization name.";
    }

    if (!ROLES.includes(form.role)) {
      nextErrors.role = "Select a valid role.";
    }

    if (form.password.length < 8) {
      nextErrors.password = "Password must contain at least 8 characters.";
    } else if (
      !/[A-Z]/.test(form.password) ||
      !/[a-z]/.test(form.password) ||
      !/\d/.test(form.password) ||
      !/[^A-Za-z0-9]/.test(form.password)
    ) {
      nextErrors.password =
        "Include uppercase, lowercase, a number and a special character.";
    }

    if (form.confirmPassword !== form.password) {
      nextErrors.confirmPassword = "Passwords do not match.";
    }

    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setServerError("");
    setSuccess("");

    if (!validateForm()) return;

    setLoading(true);

    try {
      const response = await api.post("/auth/register", {
        name: form.name.trim(),
        email: form.email.trim().toLowerCase(),
        phone: form.phone.trim(),
        organization_name: form.organization_name.trim(),
        role: form.role,
        password: form.password,
      });

      setSuccess(response.data.message || "Registration successful!");
    } catch (error) {
      if (error.response?.status === 409) {
        setServerError(
          "Email already exists. Please log in or use another email.",
        );
      } else if (error.response?.status === 422) {
        const detail = error.response.data?.detail;
        const message = Array.isArray(detail)
          ? detail.map((item) => item.msg).join(" ")
          : "Please check your details and try again.";

        setServerError(message);
      } else if (error.response?.data?.detail) {
        setServerError(error.response.data.detail);
      } else {
        setServerError(
          "Unable to connect to the server. Please check that the backend is running.",
        );
      }
    } finally {
      setLoading(false);
    }
  }

  const strengthLabel =
    form.password.length === 0
      ? "Enter a password"
      : strength <= 2
        ? "Weak"
        : strength <= 4
          ? "Medium"
          : "Strong";

  return (
    <section className="auth">
      <div className="auth-side">
        <Link to="/" className="logo logo-light" aria-label="JanConnect home">
          <span className="logo-mark">J</span>
          <span className="logo-text">JanConnect</span>
        </Link>

        <h1>Reach more people, in more languages.</h1>
        <p>
          Set up your workspace and plan your first multilingual awareness
          campaign.
        </p>

        <span className="auth-badge">
          <ShieldCheck size={16} /> Recipient data stays private
        </span>
      </div>

      <form
        className="auth-form register-form"
        onSubmit={handleSubmit}
        noValidate
      >
        <h2>Create your account</h2>
        <p>Enter your details to join JanConnect.</p>

        {serverError && (
          <div className="form-message form-error" role="alert">
            {serverError}
          </div>
        )}

        {success && (
          <div className="form-message form-success" role="status">
            <CheckCircle size={18} />
            {success} Redirecting you to Login...
          </div>
        )}

        <label>
          Full name
          <input
            name="name"
            type="text"
            placeholder="Your full name"
            autoComplete="name"
            value={form.name}
            onChange={handleChange}
            required
          />
          {errors.name && <span className="field-error">{errors.name}</span>}
        </label>
        <div className="register-fields-grid">
          <label>
            Email address
            <input
              name="email"
              type="email"
              placeholder="name@organisation.org"
              autoComplete="email"
              value={form.email}
              onChange={handleChange}
              required
            />
            {errors.email && (
              <span className="field-error">{errors.email}</span>
            )}
          </label>

          <label>
            Phone number
            <input
              name="phone"
              type="tel"
              placeholder="9876543210"
              autoComplete="tel"
              value={form.phone}
              onChange={handleChange}
              required
            />
            {errors.phone && (
              <span className="field-error">{errors.phone}</span>
            )}
          </label>
        </div>
        <div className="register-fields-grid">
          <label>
            Organization name
            <input
              name="organization_name"
              type="text"
              placeholder="Your organization"
              autoComplete="organization"
              value={form.organization_name}
              onChange={handleChange}
              required
            />
            {errors.organization_name && (
              <span className="field-error">{errors.organization_name}</span>
            )}
          </label>

          <label>
            Role
            <select
              name="role"
              value={form.role}
              onChange={handleChange}
              required
            >
              {ROLES.map((role) => (
                <option key={role} value={role}>
                  {role}
                </option>
              ))}
            </select>
            {errors.role && <span className="field-error">{errors.role}</span>}
          </label>
        </div>

        <div className="register-fields-grid">
          <label>
            Password
            <span className="password-input">
              <input
                name="password"
                type={showPassword ? "text" : "password"}
                placeholder="Create a strong password"
                autoComplete="new-password"
                value={form.password}
                onChange={handleChange}
                required
              />
              <button
                type="button"
                className="password-toggle"
                onClick={() => setShowPassword((value) => !value)}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </span>
            <div className="password-strength">
              <span
                className="strength-track"
                aria-label={`Password strength: ${strengthLabel}`}
              >
                {[1, 2, 3, 4, 5].map((part) => (
                  <span
                    key={part}
                    className={
                      part <= strength
                        ? `strength-part strength-${
                            strength <= 2
                              ? "weak"
                              : strength <= 4
                                ? "medium"
                                : "strong"
                          }`
                        : "strength-part"
                    }
                  />
                ))}
              </span>
              <span className="strength-label">{strengthLabel}</span>
              <span className="field-hint">
                Use 8+ characters with uppercase, lowercase, a number and a
                special character.
              </span>
            </div>
            {errors.password && (
              <span className="field-error">{errors.password}</span>
            )}
          </label>

          <label>
            Confirm password
            <span className="password-input">
              <input
                name="confirmPassword"
                type={showConfirmPassword ? "text" : "password"}
                placeholder="Enter your password again"
                autoComplete="new-password"
                value={form.confirmPassword}
                onChange={handleChange}
                required
              />
              <button
                type="button"
                className="password-toggle"
                onClick={() => setShowConfirmPassword((value) => !value)}
                aria-label={
                  showConfirmPassword
                    ? "Hide confirm password"
                    : "Show confirm password"
                }
              >
                {showConfirmPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </span>
            {errors.confirmPassword && (
              <span className="field-error">{errors.confirmPassword}</span>
            )}
          </label>
        </div>

        <button
          className="btn btn-primary btn-lg register-submit"
          type="submit"
          disabled={loading || Boolean(success)}
        >
          {loading ? (
            <>
              <LoaderCircle className="spinner" size={18} />
              Creating account...
            </>
          ) : (
            "Create account"
          )}
        </button>

        <p className="auth-switch">
          Already registered? <Link to="/login">Log in</Link>
        </p>
      </form>
    </section>
  );
}
