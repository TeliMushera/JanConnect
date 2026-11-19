import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Eye, EyeOff, LogIn, ShieldCheck } from "lucide-react";
import { api } from "../services/api";

function Login() {
  const navigate = useNavigate();
  const location = useLocation();

  const [form, setForm] = useState({
    email: "",
    password: "",
  });

  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleChange = (e) => {
    const { name, value } = e.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));

    setError("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    const email = form.email.trim().toLowerCase();

    if (!email || !form.password) {
      setError("Please enter your email address and password.");
      return;
    }

    setLoading(true);

    try {
      // This endpoint will be connected to the backend login route.
      const response = await api.post("/auth/login", {
        email,
        password: form.password,
      });

      // Store authentication details only after the backend
      // successfully verifies the user's credentials.


const data = response.data;

if (!data.access_token || !data.user) {
  setError("Login failed. The server returned an incomplete response.");
  return;
}

localStorage.setItem("access_token", data.access_token);
localStorage.setItem("user", JSON.stringify(data.user));

navigate("/dashboard");


    } catch (err) {
      if (err.response?.status === 401) {
        setError("Invalid email address or password.");
      } else if (err.response?.status === 403) {
        setError("Your account does not have permission to sign in.");
      } else if (err.response?.status === 404) {
        setError("Login is not available yet. Please try again later.");
      } else {
        setError(
          err.response?.data?.detail ||
            "Unable to sign in. Please check your connection and try again."
        );
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="login-page">
      <div className="login-layout">
        <aside className="login-side">
          <div className="login-side-content">
            <div className="login-brand-icon">
              <ShieldCheck size={32} />
            </div>

            <p className="login-eyebrow">WELCOME BACK</p>

            <h1>Communication that brings people together.</h1>

            <p className="login-side-description">
              Sign in to manage campaigns, coordinate communication,
              and keep your organization connected through JanConnect.
            </p>

            <div className="login-side-note">
              <ShieldCheck size={18} />
              <span>A dedicated space for your communication team.</span>
            </div>
          </div>
        </aside>

        <div className="login-form-panel">
          <form className="login-form" onSubmit={handleSubmit}>
            <div className="login-heading">
              <span className="login-form-icon">
                <LogIn size={22} />
              </span>

              <h2>Welcome back</h2>

              <p>Enter your details to sign in to JanConnect.</p>
            </div>

            {error && (
              <div className="login-error" role="alert">
                {error}
              </div>
            )}
            {location.state?.logoutWarning && (
              <div className="login-error" role="status">
                {location.state.logoutWarning}
              </div>
            )}

            <div className="login-field">
              <label htmlFor="login-email">Email address</label>

              <input
                id="login-email"
                type="email"
                name="email"
                placeholder="name@organisation.org"
                value={form.email}
                onChange={handleChange}
                autoComplete="email"
                required
              />
            </div>

            <div className="login-field">
              <label htmlFor="login-password">Password</label>

              <div className="login-password-wrapper">
                <input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  name="password"
                  placeholder="Enter your password"
                  value={form.password}
                  onChange={handleChange}
                  autoComplete="current-password"
                  required
                />

                <button
                  type="button"
                  className="login-password-toggle"
                  onClick={() => setShowPassword((previous) => !previous)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? (
                    <EyeOff size={19} />
                  ) : (
                    <Eye size={19} />
                  )}
                </button>
              </div>
            </div>

            <button
              type="submit"
              className="login-submit"
              disabled={loading}
            >
              {loading ? "Signing in..." : "Sign in"}
            </button>

            <p className="login-register-prompt">
              Don't have an account?{" "}
              <Link to="/register">Create an account</Link>
            </p>
          </form>
        </div>
      </div>
    </section>
  );
}

export default Login;
