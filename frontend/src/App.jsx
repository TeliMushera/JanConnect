import { lazy, Suspense, useEffect, useState } from "react";
import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  NavLink,
  Outlet,
  useLocation,
  Navigate,
  useNavigate,
} from "react-router-dom";
import { api } from "./services/api";
import {
  Megaphone,
  Languages,
  Sparkles,
  Radio,
  BarChart3,
  Activity,
  CalendarClock,
  Menu,
  X,
  ArrowRight,
  MessageCircle,
  Mail,
  Smartphone,
  LayoutDashboard,
  Users,
  Send,
  Settings,
  Check,
} from "lucide-react";
import "./App.css";

const Register = lazy(() => import("./pages/Register"));
const Login = lazy(() => import("./pages/Login"));
const UserManagement = lazy(() => import("./pages/UserManagement"));
const AudienceManagement = lazy(() => import("./pages/AudienceManagement"));
const SegmentManagement = lazy(() => import("./pages/SegmentManagement"));
const CampaignManagement = lazy(() => import("./pages/CampaignManagement"));
const TemplateLibrary = lazy(() => import("./pages/TemplateLibrary"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const ContentStudio = lazy(() => import("./pages/ContentStudio"));
const ComplianceRules = lazy(() =>
  import("./pages/ContentStudio").then((module) => ({
    default: module.ComplianceRules,
  })),
);
const ChannelSettings = lazy(() => import("./pages/ChannelSettings"));
const CampaignLaunch = lazy(() => import("./pages/CampaignLaunch"));
const AnalyticsDashboard = lazy(() => import("./pages/AnalyticsDashboard"));
const DeliveryTracking = lazy(() => import("./pages/DeliveryTracking"));
const ScheduledCampaigns = lazy(() => import("./pages/ScheduledCampaigns"));
const FeedbackMonitoring = lazy(() => import("./pages/FeedbackMonitoring"));
const PublicFeedback = lazy(() => import("./pages/PublicFeedback"));
const Announcements = lazy(() => import("./pages/Announcements"));

function useHealth() {
  const [status, setStatus] = useState("checking");

  useEffect(() => {
    api
      .get("/health")
      .then((res) => {
        console.log("Backend health:", res.data);
        setStatus("online");
      })
      .catch((err) => {
        console.error("Backend health check failed:", err.message);
        setStatus("offline");
      });
  }, []);

  return status;
}

/* ------------------------------------------------------------------ */
/*  Content                                                            */
/* ------------------------------------------------------------------ */

const LANGS = [
  {
    name: "English",
    native: "English",
    text: "Free health camp this Sunday at 9 AM. Bring your family.",
  },
  {
    name: "Kannada",
    native: "ಕನ್ನಡ",
    text: "ಈ ಭಾನುವಾರ ಬೆಳಿಗ್ಗೆ 9 ಗಂಟೆಗೆ ಉಚಿತ ಆರೋಗ್ಯ ಶಿಬಿರ. ನಿಮ್ಮ ಕುಟುಂಬದೊಂದಿಗೆ ಬನ್ನಿ.",
  },
  {
    name: "Hindi",
    native: "हिन्दी",
    text: "इस रविवार सुबह 9 बजे मुफ़्त स्वास्थ्य शिविर। अपने परिवार के साथ आइए।",
  },
  {
    name: "Tamil",
    native: "தமிழ்",
    text: "இந்த ஞாயிற்றுக்கிழமை காலை 9 மணிக்கு இலவச மருத்துவ முகாம். உங்கள் குடும்பத்துடன் வாருங்கள்.",
  },
  {
    name: "Telugu",
    native: "తెలుగు",
    text: "ఈ ఆదివారం ఉదయం 9 గంటలకు ఉచిత ఆరోగ్య శిబిరం. మీ కుటుంబంతో రండి.",
  },
  {
    name: "Malayalam",
    native: "മലയാളം",
    text: "ഈ ഞായറാഴ്ച രാവിലെ 9 മണിക്ക് സൗജന്യ ആരോഗ്യ ക്യാമ്പ്. കുടുംബത്തോടൊപ്പം വരൂ.",
  },
  {
    name: "Bengali",
    native: "বাংলা",
    text: "এই রবিবার সকাল ৯টায় বিনামূল্যে স্বাস্থ্য শিবির। পরিবার নিয়ে আসুন।",
  },
  {
    name: "Marathi",
    native: "मराठी",
    text: "या रविवारी सकाळी ९ वाजता मोफत आरोग्य शिबिर. कुटुंबासह या.",
  },
];

const CHANNELS = [
  {
    id: "whatsapp",
    label: "WhatsApp",
    icon: MessageCircle,
    sender: "District Health Office",
  },
  { id: "sms", label: "SMS", icon: Smartphone, sender: "VM-HLTHCP" },
  { id: "email", label: "Email", icon: Mail, sender: "Public Health Office" },
];

const STEPS = [
  {
    title: "Create a campaign",
    body: "Name the campaign, pick its type (awareness drive, emergency alert, announcement) and set a goal and date.",
  },
  {
    title: "Choose who should hear it",
    body: "Filter your audience by location, language, occupation or past engagement and save the group as a segment.",
  },
  {
    title: "Generate and translate",
    body: "Describe the message in a sentence. The AI drafts it, translates it into each language in your segment and flags anything that needs review.",
  },
  {
    title: "Pick channels and send",
    body: "Send by SMS, WhatsApp, email or push notification, now or on a schedule. Failed deliveries are retried automatically.",
  },
  {
    title: "See what landed",
    body: "Track opens, clicks, replies and feedback sentiment by language, so the next message works harder.",
  },
];

function Logo({ light = false }) {
  return (
    <Link
      to="/"
      className={`logo ${light ? "logo-light" : ""}`}
      aria-label="JanConnect home"
    >
      <span className="logo-mark">
        <Megaphone size={18} strokeWidth={2.4} />
      </span>
      <span className="logo-text">JanConnect</span>
    </Link>
  );
}

function Navbar() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const close = () => setOpen(false);

  return (
    <header className={`navbar ${scrolled ? "navbar-scrolled" : ""}`}>
      <div className="container navbar-inner">
        <Logo />

        <nav
          className={`nav-links ${open ? "nav-links-open" : ""}`}
          aria-label="Main"
        >
          <a href="/#features" onClick={close}>
            Features
          </a>
          <a href="/#how-it-works" onClick={close}>
            How it works
          </a>
          <a href="/#languages" onClick={close}>
            Languages
          </a>
          <Link to="/announcements" onClick={close}>Announcements</Link>
          <div className="nav-auth-mobile">
            <Link to="/login" className="btn btn-ghost" onClick={close}>
              Log in
            </Link>
            <Link to="/register" className="btn btn-primary" onClick={close}>
              Register
            </Link>
          </div>
        </nav>

        <div className="nav-auth">
          <Link to="/login" className="btn btn-ghost">
            Log in
          </Link>
          <Link to="/register" className="btn btn-primary">
            Register
          </Link>
        </div>

        <button
          className="nav-toggle"
          onClick={() => setOpen((v) => !v)}
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
        >
          {open ? <X size={22} /> : <Menu size={22} />}
        </button>
      </div>
    </header>
  );
}

function Footer({ health }) {
  const labels = {
    checking: "Checking server…",
    online: "Server online",
    offline: "Server offline",
  };
  return (
    <footer className="footer">
      <div className="container footer-inner">
        <div className="footer-brand">
          <Logo light />
          <p>Public information, in the language people actually speak.</p>
        </div>
        <div className="footer-col">
          <h4>Platform</h4>
          <a href="/#features">Features</a>
          <a href="/#how-it-works">How it works</a>
          <a href="/#languages">Languages</a>
        </div>
        <div className="footer-col">
          <h4>Account</h4>
          <Link to="/login">Log in</Link>
          <Link to="/register">Register</Link>
        </div>
        <div className="footer-col">
          <h4>Status</h4>
          <span className={`health health-${health}`}>
            <i /> {labels[health]}
          </span>
        </div>
      </div>
      <div className="container footer-bottom">
        <span>© {new Date().getFullYear()} JanConnect</span>
        <span>
          AI-Powered Multilingual Public Awareness and Mass Communication
          Platform
        </span>
      </div>
    </footer>
  );
}

function PublicLayout() {
  const health = useHealth();
  const { pathname } = useLocation();

  const isAuthPage = pathname === "/login" || pathname === "/register";

  return (
    <div className={isAuthPage ? "public-layout auth-layout" : "public-layout"}>
      <Navbar />

      <main className="public-main">
        <Outlet />
      </main>

      {!isAuthPage && <Footer health={health} />}
    </div>
  );
}

function ProtectedRoute() {
  const token = localStorage.getItem("access_token");

  if (!token) {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}

function AdminRoute() {
  const token = localStorage.getItem("access_token");
  const user = JSON.parse(localStorage.getItem("user") || "null");

  if (!token) {
    return <Navigate to="/login" replace />;
  }

  if (user?.role?.trim().toLowerCase() !== "admin") {
    return <Navigate to="/dashboard" replace />;
  }

  return <Outlet />;
}

/* Sidebar placeholder: used by the logged-in area in later tasks */

const SIDE_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/announcements", label: "Announcements", icon: Megaphone },
  { to: "/dashboard/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/dashboard/delivery", label: "Delivery tracking", icon: Activity },
  { to: "/dashboard/scheduled", label: "Schedule", icon: CalendarClock },
  { to: "/dashboard/feedback", label: "Feedback", icon: MessageCircle },
  { to: "/dashboard/audience", label: "Audience", icon: Users },
  { to: "/dashboard/segments", label: "Segments", icon: Users },
  { to: "/dashboard/campaigns", label: "Campaigns", icon: Send },
  { to: "/dashboard/content-studio", label: "Content Studio", icon: Sparkles },
    {
    to: "/dashboard/channels",
    label: "Channel Settings",
    icon: Radio,
    adminOnly: true,
  },
  {
    to: "/dashboard/templates",
    label: "Template Library",
    icon: Mail,
  },
  { to: "/dashboard/settings", label: "Settings", icon: Settings },
  {
    to: "/dashboard/users",
    label: "User Management",
    icon: Users,
    adminOnly: true,
  },
  {
    to: "/dashboard/compliance-rules",
    label: "Compliance Rules",
    icon: Check,
    adminOnly: true,
  },
];

function AppLayout() {
  const [menuOpen, setMenuOpen] = useState(false);
  const user = JSON.parse(localStorage.getItem("user") || "null");
  const navigate = useNavigate();

  const handleLogout = async () => {
    let logoutWarning = "";
    try {
      await api.post("/auth/logout");
    } catch (error) {
      if (error.response?.status !== 401) {
        logoutWarning =
          "The browser session was cleared, but the server could not confirm token revocation.";
      }
    }

    localStorage.removeItem("access_token");
    localStorage.removeItem("user");
    navigate("/login", {
      replace: true,
      state: logoutWarning ? { logoutWarning } : null,
    });
  };

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="sidebar-header">
          <Logo light />

          <button
            type="button"
            className={`menu-toggle ${menuOpen ? "is-open" : ""}`}
            aria-label={menuOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={menuOpen}
            aria-controls="sidebar-nav"
            onClick={() => setMenuOpen((open) => !open)}
          >
            <span />
            <span />
            <span />
          </button>
        </div>

        <nav id="sidebar-nav" className={menuOpen ? "is-open" : ""}>
          {SIDE_ITEMS.filter(
            (item) =>
              !item.adminOnly || user?.role?.trim().toLowerCase() === "admin",
          ).map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end
              className="side-link"
              onClick={() => setMenuOpen(false)}
            >
              <Icon size={18} /> {label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <section className="app-content">
        <header className="app-topbar">
          <span>
            Welcome, {user?.name || "User"}
            {user?.role && <em className="role-pill">{user.role}</em>}
          </span>
          <button type="button" onClick={handleLogout}>
            Log out
          </button>
        </header>
        <Outlet />
      </section>
    </div>
  );
}

function MessageDemo() {
  const [lang, setLang] = useState(0);
  const [channel, setChannel] = useState("whatsapp");
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    const id = setInterval(() => setLang((i) => (i + 1) % LANGS.length), 3200);
    return () => clearInterval(id);
  }, [paused]);

  const current = LANGS[lang];
  const ch = CHANNELS.find((c) => c.id === channel);

  return (
    <div
      className="demo"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
    >
      <div className="demo-tabs" role="tablist" aria-label="Channel">
        {CHANNELS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            role="tab"
            aria-selected={channel === id}
            className={`demo-tab ${channel === id ? "is-active" : ""}`}
            onClick={() => setChannel(id)}
          >
            <Icon size={15} /> {label}
          </button>
        ))}
      </div>

      <div className={`demo-screen demo-${channel}`}>
        <div className="demo-sender">
          <span className="demo-avatar">
            <Megaphone size={14} />
          </span>
          <div>
            <strong>{ch.sender}</strong>
            <small>
              {channel === "email" ? "to: you@example.com" : "just now"}
            </small>
          </div>
        </div>
        <p key={`${lang}-${channel}`} className="demo-bubble" lang="und">
          {current.text}
        </p>
      </div>

      <div className="demo-chips" role="group" aria-label="Language">
        {LANGS.map((l, i) => (
          <button
            key={l.name}
            className={`chip ${i === lang ? "is-active" : ""}`}
            onClick={() => {
              setLang(i);
              setPaused(true);
            }}
            aria-pressed={i === lang}
            title={l.name}
          >
            {l.native}
          </button>
        ))}
      </div>
      <p className="demo-note">
        Sample campaign. Hover to pause, tap a language to switch.
      </p>
    </div>
  );
}

function Hero() {
  return (
    <section className="hero">
      <div className="container hero-inner">
        <div className="hero-copy">
          <h1>One message. Every language your community speaks.</h1>
          <p>
            Write an announcement once. JanConnect translates it, adapts the
            tone for each audience and sends it by SMS, WhatsApp, email or push.
            Then it shows you who understood it.
          </p>
          <div className="hero-actions">
            <Link to="/register" className="btn btn-primary btn-lg">
              Start a campaign <ArrowRight size={18} />
            </Link>
            <Link to="/login" className="btn btn-outline btn-lg">
              Log in
            </Link>
          </div>
          <ul className="hero-points">
            <li>
              <Check size={16} /> 8+ Indian languages
            </li>
            <li>
              <Check size={16} /> Consent-based audiences
            </li>
            <li>
              <Check size={16} /> Delivery and feedback tracking
            </li>
          </ul>
        </div>

        <div className="hero-visual">
          <span className="sun" aria-hidden="true" />
          <span className="arc" aria-hidden="true" />
          <MessageDemo />
        </div>
      </div>
    </section>
  );
}

function Audiences() {
  return (
    <section className="audiences">
      <div className="container audiences-inner">
        <span>Built for</span>
        <ul>
          <li>Government departments</li>
          <li>Schools and colleges</li>
          <li>Health agencies</li>
          <li>NGOs</li>
          <li>Large organisations</li>
        </ul>
      </div>
    </section>
  );
}

function Features() {
  const bars = [38, 52, 46, 70, 64, 88, 76];
  return (
    <section className="section" id="features">
      <div className="container">
        <div className="section-head">
          <h2>Everything a campaign needs, in one place</h2>
          <p>
            From the first draft to the final report, each step of reaching
            people is covered.
          </p>
        </div>

        <div className="bento">
          <article className="tile tile-ink tile-wide" id="languages">
            <div className="tile-icon">
              <Languages size={22} />
            </div>
            <h3>Multilingual by default</h3>
            <p>
              Translate into major Indian languages and keep one consistent
              message everywhere.
            </p>
            <div className="script-cloud" aria-hidden="true">
              {LANGS.slice(1).map((l) => (
                <span key={l.name}>{l.native}</span>
              ))}
            </div>
          </article>

          <article className="tile tile-gold">
            <div className="tile-icon">
              <Sparkles size={22} />
            </div>
            <h3>AI-written content</h3>
            <p>
              Describe your goal. Get a draft, a suggested tone and a compliance
              check before anything is sent.
            </p>
          </article>

          <article className="tile tile-teal">
            <div className="tile-icon">
              <Radio size={22} />
            </div>
            <h3>Every channel</h3>
            <p>
              Email, SMS, WhatsApp, push notifications and web broadcast from
              one campaign.
            </p>
            <div className="pill-row">
              <span>Email</span>
              <span>SMS</span>
              <span>WhatsApp</span>
              <span>Push</span>
              <span>Web</span>
            </div>
          </article>

          <article className="tile tile-paper tile-wide">
            <div className="tile-icon">
              <BarChart3 size={22} />
            </div>
            <h3>Analytics you can act on</h3>
            <p>
              Opens, clicks, replies and sentiment, broken down by language and
              audience group.
            </p>
            <div className="bars" aria-hidden="true">
              {bars.map((h, i) => (
                <span key={i} style={{ height: `${h}%` }} />
              ))}
            </div>
          </article>
        </div>
      </div>
    </section>
  );
}

function HowItWorks() {
  const [active, setActive] = useState(0);
  return (
    <section className="section section-dark" id="how-it-works">
      <div className="container how">
        <div className="section-head how-head">
          <h2>From idea to impact in five steps</h2>
          <p>
            Follow the same flow every time. Select a step to see what happens.
          </p>
          <Link to="/register" className="btn btn-primary">
            Try it yourself
          </Link>
        </div>

        <ol className="steps">
          {STEPS.map((s, i) => (
            <li
              key={s.title}
              className={`step ${i === active ? "is-open" : ""} ${i < active ? "is-done" : ""}`}
            >
              <button onClick={() => setActive(i)} aria-expanded={i === active}>
                <span className="step-num">
                  {i < active ? <Check size={16} /> : i + 1}
                </span>
                <span className="step-title">{s.title}</span>
              </button>
              <div className="step-body">
                <p>{s.body}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

function CallToAction() {
  return (
    <section className="cta">
      <div className="container cta-inner">
        <div>
          <h2>Your next announcement should reach everyone.</h2>
          <p>Create an account and plan your first multilingual campaign.</p>
        </div>
        <div className="cta-actions">
          <Link to="/register" className="btn btn-dark btn-lg">
            Create account
          </Link>
          <Link to="/login" className="btn btn-outline-dark btn-lg">
            Log in
          </Link>
        </div>
      </div>
    </section>
  );
}

function Landing() {
  return (
    <>
      <Hero />
      <Audiences />
      <Features />
      <HowItWorks />
      <CallToAction />
    </>
  );
}

function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<div className="route-loading" role="status">Loading page…</div>}>
        <Routes>
          <Route element={<PublicLayout />}>
            <Route path="/" element={<Landing />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/feedback" element={<PublicFeedback />} />
            <Route path="/announcements" element={<Announcements />} />
          </Route>
          <Route element={<ProtectedRoute />}>
            <Route path="/dashboard" element={<AppLayout />}>
              <Route index element={<Dashboard />} />
              <Route path="analytics" element={<AnalyticsDashboard />} />
              <Route path="delivery" element={<DeliveryTracking />} />
              <Route path="scheduled" element={<ScheduledCampaigns />} />
              <Route path="feedback" element={<FeedbackMonitoring />} />
              <Route path="audience" element={<AudienceManagement />} />
              <Route path="segments" element={<SegmentManagement />} />
              <Route path="campaigns" element={<CampaignManagement />} />
              <Route path="campaigns/:id/launch" element={<CampaignLaunch />} />
              <Route path="content-studio" element={<ContentStudio />} />
              <Route path="templates" element={<TemplateLibrary />} />
              <Route element={<AdminRoute />}>
                <Route path="channels" element={<ChannelSettings />} />
                <Route path="compliance-rules" element={<ComplianceRules />} />
                <Route path="users" element={<UserManagement />} />
              </Route>
              <Route path="*" element={<Dashboard />} />
            </Route>
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}

export default App;