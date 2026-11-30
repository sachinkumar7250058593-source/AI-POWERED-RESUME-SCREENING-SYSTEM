import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight, Award, BarChart3, BriefcaseBusiness,
  Check, ChevronDown, CircleHelp, Clock3, FileCheck2, FileText, Fingerprint,
  Lightbulb, LoaderCircle, LockKeyhole, LogOut, Mail, Menu, Plus, Radar, Settings2,
  Sparkles, Target, Trash2, Upload, UserRound, X,
} from "lucide-react";

const API_URL = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "" : "http://127.0.0.1:8000");
const MAX_FILE_SIZE = 5 * 1024 * 1024;
const AnalysisChart = lazy(() => import("./AnalysisChart.jsx"));
async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`, { credentials: "include", ...options });
  } catch (error) {
    if (error instanceof TypeError) {
      const target = API_URL || "the same-origin /api route";
      throw new Error(
        `Could not connect to the ResumeAI API at ${target}. Check that the backend is running and the local Vite API proxy is configured.`,
        { cause: error },
      );
    }
    throw error;
  }
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail || message;
    } catch { /* use the HTTP status when the server has no JSON error body */ }
    if (response.status === 401 && !path.startsWith("/api/auth/")) {
      window.dispatchEvent(new Event("resumeai:unauthorized"));
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return response.status === 204 ? null : response;
}

function Logo({ light = false }) {
  return <span className={`brand ${light ? "brand-light" : ""}`}><span className="brand-mark"><Sparkles size={16} strokeWidth={2.2} /></span>resume<span className="brand-ai">ai</span></span>;
}

function Landing({ onStart, onLogin }) {
  return (
    <main className="landing">
      <header className="landing-nav wrap">
        <a href="#" className="brand-link" aria-label="ResumeAI home"><Logo /></a>
        <nav className="landing-links" aria-label="Main navigation">
          <a href="#features">Features</a><a href="#how-it-works">How it works</a><a href="#privacy">Privacy</a>
        </nav>
        <div className="landing-auth-actions"><button className="button button-outline nav-login" onClick={onLogin}>Log in</button><button className="button button-dark nav-cta" onClick={onStart}>Sign up <ArrowRight size={16} /></button></div>
      </header>
      <section className="hero wrap">
        <div className="hero-copy">
          <span className="eyebrow"><span className="eyebrow-dot" /> A clearer next step for your career</span>
          <h1>Make your resume<br /> interview-ready <span>with AI.</span></h1>
          <p>Get a thoughtful, explainable read on how your experience aligns with the role — and practical ways to make your story stronger.</p>
          <div className="hero-actions"><button className="button button-primary button-lg" onClick={onStart}>Analyze my resume <ArrowRight size={17} /></button><a className="text-link" href="#how-it-works">See how it works <ArrowDown size={15} /></a></div>
          <div className="hero-proof"><span className="proof-icon"><LockKeyhole size={15} /></span><span>Your resume stays on your device. No external AI APIs.</span></div>
        </div>
        <div className="hero-visual" aria-label="Illustration of the analysis interface, not a resume result">
          <div className="visual-glow" />
          <div className="preview-card">
            <div className="preview-top"><span className="preview-label"><span className="status-pip" /> INTERFACE PREVIEW</span><span className="preview-more">NOT A RESULT</span></div>
            <div className="preview-title">Your role analysis</div>
            <div className="preview-prompt"><Target size={16} /><span>Your match is calculated from the resume and job description you provide.</span></div>
            <div className="preview-divider" />
            <div className="preview-section-title">INSIGHTS ARE BASED ON YOUR CONTENT</div>
            <div className="preview-steps"><span><i>01</i> Matched and missing skills</span><span><i>02</i> Resume sections and keywords</span><span><i>03</i> Evidence-based suggestions</span></div>
            <div className="preview-nudge"><span className="nudge-icon"><LockKeyhole size={15} /></span><div><strong>Private by design</strong><p>Your resume is not sent to an external AI service.</p></div></div>
          </div>
          <div className="float-note"><span className="float-check"><Check size={14} /></span><span><b>No sample scores</b> — your results come from your files</span></div>
          <div className="hero-decoration decoration-one" /><div className="hero-decoration decoration-two" />
        </div>
      </section>
      <section className="trust-row wrap"><span>THOUGHTFUL TOOLS FOR YOUR NEXT MOVE</span><div><span><Fingerprint size={16} /> Private by design</span><span><Target size={16} /> Grounded in your resume</span><span><Sparkles size={16} /> No paid API needed</span></div></section>
      <section className="feature-section" id="features"><div className="wrap">
        <div className="section-heading"><span className="eyebrow">A better kind of career tool</span><h2>More clarity. Less guesswork.</h2><p>Everything you need to understand your resume in the context of a real opportunity.</p></div>
        <div className="feature-grid">
          <Feature icon={<Radar size={19} />} number="01" title="See the whole picture" text="A transparent text-relevance score, skill coverage, and the words connecting your experience to the role." />
          <Feature icon={<Lightbulb size={19} />} number="02" title="Know what to improve" text="Specific, grounded suggestions show where clarity is missing — without making up your achievements." />
          <Feature icon={<LockKeyhole size={19} />} number="03" title="Keep your story yours" text="Analysis runs locally on your machine. Your resume isn't sent to an external AI service." />
        </div>
      </div></section>
      <section className="how-section wrap" id="how-it-works"><div className="how-art"><div className="how-art-card"><span className="how-mini-label">YOUR NEXT OPPORTUNITY</span><div className="how-lines"><i /><i /><i /></div><div className="how-match"><span><Check size={13} /></span> Your skills, in context</div></div><div className="how-art-badge"><Sparkles size={16} /></div></div><div className="how-copy"><span className="eyebrow">Simple by design</span><h2>A little more confident, in three steps.</h2><div className="step-list"><Step n="01" title="Bring your resume" text="Drop in a PDF or DOCX. Your file is processed privately, right here." /><Step n="02" title="Choose the opportunity" text="Paste a job description so your insights are relevant to the role you want." /><Step n="03" title="Make your next move" text="Explore your alignment and take the suggestions that feel true to you." /></div><button className="button button-primary" onClick={onStart}>Get started <ArrowRight size={16} /></button></div></section>
      <section className="privacy-section" id="privacy"><div className="wrap privacy-inner"><span className="privacy-icon"><LockKeyhole size={18} /></span><div><strong>Your story stays yours.</strong><p>ResumeAI analyzes files on your own machine. Resume files are processed in memory and aren't stored in analysis history.</p></div><span className="privacy-pill"><span /> LOCAL &amp; PRIVATE</span></div></section>
      <footer className="landing-footer wrap"><a href="#" className="brand-link"><Logo /></a><span>Thoughtful tools for the next chapter. <span>© 2026 ResumeAI</span></span><a href="#privacy">Made for your next move <ArrowUpRight size={14} /></a></footer>
    </main>
  );
}

function Feature({ icon, number, title, text }) {
  return <article className="feature-card"><div className="feature-card-top"><span className="feature-icon">{icon}</span><span>{number}</span></div><h3>{title}</h3><p>{text}</p></article>;
}
function Step({ n, title, text }) {
  return <div className="step"><span className="step-num">{n}</span><div><h3>{title}</h3><p>{text}</p></div></div>;
}

function AuthForm({ mode, notice, onAuthenticated, onSwitch }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const response = await api(`/api/auth/${mode === "signup" ? "register" : "login"}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(mode === "signup" ? { name, email, password } : { email, password }),
      });
      onAuthenticated(await response.json());
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  }

  return <main className="auth-page">
    <a className="brand-link auth-brand" href="#" aria-label="ResumeAI home"><Logo /></a>
    <section className="auth-card" aria-labelledby="auth-heading">
      <span className="auth-icon"><LockKeyhole size={19} /></span>
      <span className="eyebrow">{mode === "signup" ? "YOUR PRIVATE WORKSPACE" : "WELCOME BACK"}</span>
      <h1 id="auth-heading">{mode === "signup" ? "Create your account" : "Sign in to ResumeAI"}</h1>
      <p className="auth-description">{mode === "signup" ? "Your analysis history and preferences will be saved to your account." : "Access your private resume analyses and saved preferences."}</p>
      {notice && <div className="auth-notice" role="status">{notice}</div>}
      {error && <div className="auth-error" role="alert">{error}</div>}
      <form className="auth-form" onSubmit={submit}>
        {mode === "signup" && <div><label className="field-label" htmlFor="auth-name">Full name</label><input id="auth-name" className="text-input" value={name} onChange={(event) => setName(event.target.value)} autoComplete="name" maxLength={100} required /></div>}
        <div><label className="field-label" htmlFor="auth-email">Email address</label><input id="auth-email" className="text-input" type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="username" maxLength={254} required /></div>
        <div><label className="field-label" htmlFor="auth-password">Password</label><input id="auth-password" className="text-input" type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete={mode === "signup" ? "new-password" : "current-password"} minLength={mode === "signup" ? 12 : 1} maxLength={128} required /><small className="auth-password-hint">{mode === "signup" ? "Use at least 12 characters." : "Your password is never stored in plain text."}</small></div>
        <button className="button button-primary auth-submit" type="submit" disabled={busy}>{busy ? <><LoaderCircle size={16} className="spin" /> Please wait…</> : mode === "signup" ? "Create account" : "Log in"} <ArrowRight size={16} /></button>
      </form>
      <p className="auth-switch">{mode === "signup" ? "Already have an account?" : "New to ResumeAI?"} <button type="button" onClick={onSwitch}>{mode === "signup" ? "Log in" : "Create an account"}</button></p>
      <p className="auth-privacy"><LockKeyhole size={13} /> Your session is protected with a secure, HTTP-only cookie.</p>
    </section>
  </main>;
}

function Dashboard({ user, onExit }) {
  const [page, setPage] = useState("overview");
  const [history, setHistory] = useState([]);
  const [preferences, setPreferences] = useState({ default_job_title: "" });
  const [selected, setSelected] = useState(null);
  const [file, setFile] = useState(null);
  const [jobTitle, setJobTitle] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [matchingMode, setMatchingMode] = useState("tfidf");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);
  const inputRef = useRef(null);

  const loadHistory = useCallback(async () => {
    try {
      const response = await api("/api/history");
      setHistory(await response.json());
    } catch (loadError) { setError(`Could not load local history: ${loadError.message}`); }
  }, []);
  useEffect(() => {
    loadHistory();
    loadPreferences();
  }, [loadHistory]);

  async function loadPreferences() {
    try {
      const response = await api("/api/preferences");
      const saved = await response.json();
      setPreferences(saved);
      setJobTitle((current) => current || saved.default_job_title);
    } catch (loadError) { setError(`Could not load preferences: ${loadError.message}`); }
  }

  async function savePreferences(defaultJobTitle) {
    const response = await api("/api/preferences", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ default_job_title: defaultJobTitle }),
    });
    const saved = await response.json();
    setPreferences(saved);
    setJobTitle((current) => current || saved.default_job_title);
    return saved;
  }

  function chooseFile(candidate) {
    setError("");
    if (!candidate) return;
    const extension = candidate.name.split(".").pop().toLowerCase();
    if (!["pdf", "docx"].includes(extension)) { setError("Choose a PDF or DOCX file."); return; }
    if (candidate.size > MAX_FILE_SIZE) { setError("Your resume must be 5 MB or smaller."); return; }
    if (!candidate.size) { setError("That file is empty. Choose another resume."); return; }
    setFile(candidate);
  }

  async function submitAnalysis(event) {
    event.preventDefault();
    setError("");
    if (!file) { setError("Add your resume to get started."); return; }
    if (jobDescription.trim().length < 50) { setError("Add a job description with at least 50 characters."); return; }
    setBusy(true);
    try {
      const body = new FormData();
      body.append("resume", file);
      body.append("job_description", jobDescription.trim());
      body.append("job_title", jobTitle);
      body.append("matching_mode", matchingMode);
      const response = await api("/api/analyses", { method: "POST", body });
      setSelected(await response.json());
      setPage("result");
      await loadHistory();
    } catch (analysisError) { setError(analysisError.message); }
    finally { setBusy(false); }
  }

  async function openAnalysis(id) {
    setError("");
    try {
      const response = await api(`/api/analyses/${id}`);
      setSelected(await response.json());
      setPage("result");
    } catch (openError) { setError(openError.message); }
  }
  async function deleteAnalysis(id) {
    if (!window.confirm("Delete this saved analysis? This cannot be undone.")) return;
    try {
      await api(`/api/history/${id}`, { method: "DELETE" });
      setHistory((items) => items.filter((item) => item.id !== id));
      if (selected?.id === id) { setSelected(null); setPage("overview"); }
    } catch (deleteError) { setError(deleteError.message); }
  }

  async function logout() {
    try {
      await api("/api/auth/logout", { method: "POST" });
      onExit();
    } catch (logoutError) {
      setError(`Could not sign out: ${logoutError.message}`);
    }
  }

  const activeLabel = page === "history" ? "Analysis history" : page === "preferences" ? "Preferences" : page === "profile" ? "Profile" : page === "result" ? "Your insights" : "Overview";
  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileMenu ? "sidebar-open" : ""}`}>
        <div className="sidebar-brand"><a href="#" className="brand-link" onClick={(event) => { event.preventDefault(); setPage("overview"); }}><Logo /></a><button className="icon-button mobile-close" onClick={() => setMobileMenu(false)} aria-label="Close menu"><X size={18} /></button></div>
        <div className="workspace-caption">WORKSPACE</div>
        <button className={`side-link ${page === "overview" ? "side-active" : ""}`} onClick={() => { setPage("overview"); setMobileMenu(false); }}><BarChart3 size={17} /> Overview</button>
        <button className={`side-link ${page === "history" ? "side-active" : ""}`} onClick={() => { setPage("history"); setMobileMenu(false); }}><Clock3 size={17} /> Analysis history <span className="side-count">{history.length}</span></button>
        <button className={`side-link ${page === "preferences" ? "side-active" : ""}`} onClick={() => { setPage("preferences"); setMobileMenu(false); }}><Settings2 size={17} /> Preferences</button>
        <button className={`side-link ${page === "profile" ? "side-active" : ""}`} onClick={() => { setPage("profile"); setMobileMenu(false); }}><UserRound size={17} /> Profile</button>
        <div className="sidebar-spacer" />
        <div className="privacy-sidebar"><div><LockKeyhole size={15} /><span>Private analysis</span></div><p>Your resume is processed securely on this device.</p></div>
        <div className="sidebar-account"><span className="account-avatar">{user.name.trim().charAt(0).toUpperCase()}</span><div><strong>{user.name}</strong><small>{user.email}</small></div></div>
        <button className="side-footer" onClick={logout}><LogOut size={16} /> Log out</button>
      </aside>
      {mobileMenu && <button className="sidebar-scrim" onClick={() => setMobileMenu(false)} aria-label="Close navigation" />}
      <main className="app-main">
        <header className="app-topbar"><button className="icon-button mobile-menu-btn" onClick={() => setMobileMenu(true)} aria-label="Open menu"><Menu size={19} /></button><div className="breadcrumb"><span>Workspace</span><span className="crumb-slash">/</span><strong>{activeLabel}</strong></div><div className="topbar-right"><span className="local-badge"><span /> Local &amp; private</span><div className="avatar" aria-label={`${user.name} profile`}>{user.name.trim().charAt(0).toUpperCase()}</div></div></header>
        <div className="dashboard-content">
          {error && <div className="alert-error" role="alert"><X size={17} /><span>{error}</span><button aria-label="Dismiss error" onClick={() => setError("")}><X size={15} /></button></div>}
          {page === "overview" && <Overview history={history} setPage={setPage} openAnalysis={openAnalysis} file={file} setFile={setFile} jobTitle={jobTitle} setJobTitle={setJobTitle} jobDescription={jobDescription} setJobDescription={setJobDescription} matchingMode={matchingMode} setMatchingMode={setMatchingMode} busy={busy} submitAnalysis={submitAnalysis} chooseFile={chooseFile} dragging={dragging} setDragging={setDragging} inputRef={inputRef} />}
          {page === "history" && <HistoryPage history={history} openAnalysis={openAnalysis} deleteAnalysis={deleteAnalysis} setPage={setPage} />}
          {page === "preferences" && <PreferencesPage preferences={preferences} onSave={savePreferences} />}
          {page === "profile" && <ProfilePage user={user} />}
          {page === "result" && selected && <Results result={selected} onBack={() => setPage("overview")} onNew={() => { setSelected(null); setFile(null); setJobDescription(""); setJobTitle(preferences.default_job_title); setPage("overview"); }} />}
        </div>
      </main>
    </div>
  );
}

function Overview({ history, setPage, openAnalysis, file, setFile, jobTitle, setJobTitle, jobDescription, setJobDescription, matchingMode, setMatchingMode, busy, submitAnalysis, chooseFile, dragging, setDragging, inputRef }) {
  return <div className="overview-page">
    <div className="page-heading"><div><span className="eyebrow">YOUR CAREER, IN CONTEXT</span><h1>A stronger next move starts here.</h1><p>See how your experience connects to the opportunity you want.</p></div><span className="today-tag"><Sparkles size={15} /> Your personal workspace</span></div>
    <div className="stat-grid"><Stat icon={<FileCheck2 size={17} />} label="Resumes reviewed" value={history.length} detail="Saved on this device" /><Stat icon={<Target size={17} />} label="Latest match" value={history.length ? `${history[0].match_score}%` : "—"} detail={history.length ? history[0].job_title : "Ready when you are"} /><Stat icon={<BriefcaseBusiness size={17} />} label="Roles explored" value={new Set(history.map((item) => item.job_title)).size} detail="Across your analyses" /></div>
    <section className="analysis-panel"><div className="panel-heading"><div className="panel-step"><span>01</span><div><h2>Start with your resume</h2><p>One resume. One role. A clearer picture.</p></div></div><span className="required-note">Takes about a minute</span></div>
      <form className="analysis-form" onSubmit={submitAnalysis}>
        <div className="form-grid">
          <div className="form-column"><label className="field-label">Your resume <span>PDF or DOCX · 5 MB max</span></label>
            <input ref={inputRef} type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" className="sr-only" aria-label="Choose a resume file" onChange={(event) => chooseFile(event.target.files?.[0])} />
            {!file ? <button type="button" className={`upload-zone ${dragging ? "upload-dragging" : ""}`} onClick={() => inputRef.current?.click()} onDragOver={(event) => { event.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false); chooseFile(event.dataTransfer.files?.[0]); }}><span className="upload-icon"><Upload size={19} /></span><strong>Drop your resume here</strong><span>or <u>browse files</u></span></button> :
              <div className="file-selected"><span className="file-icon"><FileText size={19} /></span><span className="file-meta"><strong>{file.name}</strong><small>{(file.size / 1024).toFixed(0)} KB · Ready to analyze</small></span><button type="button" className="icon-button remove-file" onClick={() => { setFile(null); if (inputRef.current) inputRef.current.value = ""; }} aria-label="Remove resume"><X size={17} /></button></div>}
            <div className="form-field"><label htmlFor="job-title" className="field-label">Role title <span>Optional</span></label><input id="job-title" className="text-input" value={jobTitle} onChange={(event) => setJobTitle(event.target.value)} placeholder="e.g. Product Designer" maxLength={120} /></div>
          </div>
          <div className="form-column"><label htmlFor="job-description" className="field-label">The opportunity <span>Paste the job description</span></label><textarea id="job-description" className="text-area" value={jobDescription} onChange={(event) => setJobDescription(event.target.value)} placeholder="Paste the role description here — responsibilities, skills, and what they're looking for…" maxLength={30000} minLength={50} required /><div className="textarea-footer"><span>At least 50 characters</span><span>{jobDescription.length.toLocaleString()} / 30,000</span></div><div className="matching-mode-field"><label htmlFor="matching-mode" className="field-label">Matching approach <span>Choose how text is compared</span></label><select id="matching-mode" className="text-input" value={matchingMode} onChange={(event) => setMatchingMode(event.target.value)}><option value="tfidf">TF-IDF (baseline)</option><option value="semantic">Semantic (local model)</option><option value="hybrid">Hybrid (weighted)</option></select><p className="field-hint">Semantic and hybrid modes use a local model when installed; otherwise the analysis clearly falls back to TF-IDF. Scanned PDFs use OCR only when native text is insufficient and Tesseract is available.</p></div></div>
        </div>
        <div className="form-footer"><span><LockKeyhole size={14} /> Your resume is analyzed locally, never shared.</span><button className="button button-primary" type="submit" disabled={busy}>{busy ? <><LoaderCircle size={16} className="spin" /> {file?.name.toLowerCase().endsWith(".pdf") ? "Reading PDF (OCR only if needed)…" : "Analyzing privately…"}</> : <>Analyze this match <ArrowRight size={16} /></>}</button></div>
      </form>
    </section>
    <section className="recent-section"><div className="section-title-row"><div><h2>Recent analyses</h2><p>Your previous role explorations, all in one place.</p></div>{history.length > 0 && <button className="subtle-link" onClick={() => setPage("history")}>View all <ArrowRight size={15} /></button>}</div>
      {history.length ? <div className="recent-list">{history.slice(0, 3).map((item) => <HistoryRow key={item.id} item={item} onOpen={() => openAnalysis(item.id)} />)}</div> : <div className="empty-recent"><span className="empty-icon"><FileText size={20} /></span><div><strong>Your story starts with one role.</strong><p>When you complete your first analysis, it'll be waiting here.</p></div><span className="empty-illustration"><ArrowUpRight size={20} /></span></div>}
    </section>
  </div>;
}

function Stat({ icon, label, value, detail }) {
  return <div className="stat-card"><span className="stat-icon">{icon}</span><div className="stat-label">{label}</div><div className="stat-value">{value}</div><div className="stat-detail">{detail}</div></div>;
}

function HistoryRow({ item, onOpen, onDelete }) {
  return <article className="history-row"><div className="history-doc"><FileText size={17} /></div><div className="history-info"><strong>{item.job_title || "Untitled role"}</strong><span>{item.candidate_name || "Candidate"} <i>·</i> {new Date(item.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}</span></div><div className="history-match"><strong>{item.match_score}%</strong><span>match</span></div><button className="button button-outline button-sm" onClick={onOpen}>View report <ArrowRight size={14} /></button>{onDelete && <button className="icon-button delete-row" aria-label="Delete analysis" onClick={onDelete}><Trash2 size={15} /></button>}</article>;
}

function HistoryPage({ history, openAnalysis, deleteAnalysis, setPage }) {
  return <div className="history-page"><div className="page-heading"><div><span className="eyebrow">YOUR PAST EXPLORATIONS</span><h1>Analysis history</h1><p>Your saved reports are private and stored only on this device.</p></div><button className="button button-primary" onClick={() => setPage("overview")}><Plus size={16} /> New analysis</button></div>
    <div className="history-card">{history.length ? <>{history.map((item) => <HistoryRow key={item.id} item={item} onOpen={() => openAnalysis(item.id)} onDelete={() => deleteAnalysis(item.id)} />)}</> : <div className="history-empty"><Clock3 size={24} /><strong>No saved analyses yet</strong><p>Your previous role explorations will show up here.</p><button className="button button-primary" onClick={() => setPage("overview")}>Start an analysis <ArrowRight size={16} /></button></div>}</div>
    <div className="retention-note"><LockKeyhole size={15} /><span>History includes report insights, detected contact details, and section excerpts. Uploaded resume files are not retained.</span></div>
  </div>;
}

function PreferencesPage({ preferences, onSave }) {
  const [defaultJobTitle, setDefaultJobTitle] = useState(preferences.default_job_title);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => { setDefaultJobTitle(preferences.default_job_title); }, [preferences.default_job_title]);

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setSaved(false);
    setError("");
    try {
      await onSave(defaultJobTitle);
      setSaved(true);
    } catch (saveError) { setError(saveError.message); }
    finally { setSaving(false); }
  }

  return <section className="preferences-page">
    <div className="page-heading"><div><span className="eyebrow">YOUR LOCAL WORKSPACE</span><h1>Preferences</h1><p>Set a default to make your next role analysis a little quicker.</p></div></div>
    <form className="preferences-card" onSubmit={submit}>
      <div className="preferences-icon"><Settings2 size={18} /></div>
      <div className="preferences-copy"><h2>Default role title</h2><p>We'll prefill this optional field when you start a new analysis. You can always change it for a specific role.</p></div>
      <label className="field-label" htmlFor="default-job-title">Role title <span>Optional</span></label>
      <input id="default-job-title" className="text-input" value={defaultJobTitle} onChange={(event) => { setDefaultJobTitle(event.target.value); setSaved(false); }} maxLength={120} placeholder="e.g. Product Designer" />
      {error && <div className="alert-error" role="alert">{error}</div>}
      <div className="preferences-footer">{saved && <span className="preferences-saved"><Check size={14} /> Saved to this device</span>}<button className="button button-primary" type="submit" disabled={saving}>{saving ? <LoaderCircle size={15} className="spin" /> : <Check size={15} />} {saving ? "Saving…" : "Save preference"}</button></div>
    </form>
    <div className="retention-note"><LockKeyhole size={15} /><span>Your preferences are kept in the local SQLite database and are not synced anywhere.</span></div>
  </section>;
}

function ProfilePage({ user }) {
  return <div className="preferences-page">
    <div className="page-heading"><div><span className="eyebrow">ACCOUNT</span><h1>Your profile</h1><p>Account details for your private ResumeAI workspace.</p></div></div>
    <section className="profile-card">
      <span className="profile-avatar">{user.name.trim().charAt(0).toUpperCase()}</span>
      <div className="profile-details"><h2>{user.name}</h2><p><Mail size={14} /> {user.email}</p><span>Resume analyses and preferences are private to this account.</span></div>
    </section>
  </div>;
}

function Results({ result, onBack, onNew }) {
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState("");
  const { candidate, job, skills, keywords, improvements, strengths } = result;
  const chartData = result.section_scores.map((item) => ({ name: item.section, score: item.score }));
  const scoreDetails = result.similarity_scores || {
    requested_mode: "tfidf",
    used_mode: "tfidf",
    tfidf: result.match_score,
    semantic: null,
    hybrid: null,
  };
  const extraction = result.extraction || { method: "native_text", ocr_pages: 0 };

  async function downloadReport() {
    setDownloading(true); setDownloadError("");
    try {
      const response = await api(`/api/analyses/${result.id}/report`);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url; anchor.download = `resumeai-${(job.title || "analysis").replace(/[^a-z0-9]+/gi, "-").toLowerCase()}-report.pdf`;
      document.body.appendChild(anchor); anchor.click(); anchor.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) { setDownloadError(error.message); }
    finally { setDownloading(false); }
  }

  return <div className="results-page"><div className="results-toolbar"><button className="back-link" onClick={onBack}><ArrowLeft size={16} /> Back to overview</button><button className="button button-outline" onClick={downloadReport} disabled={downloading}>{downloading ? <LoaderCircle className="spin" size={15} /> : <FileText size={15} />} {downloading ? "Preparing…" : "Download report"}</button></div>
    {downloadError && <div className="alert-error" role="alert">{downloadError}</div>}
    <div className="result-intro"><span className="eyebrow"><Sparkles size={14} /> YOUR ROLE ALIGNMENT</span><h1>A thoughtful look at your fit.</h1><p>{candidate.name} <i>·</i> {job.title}</p></div>
    <div className="result-grid">
      <section className="result-card score-card"><div><span className="card-kicker">TEXTUAL RELEVANCE</span><h2>Resume-to-role match</h2><p>How closely the language in your resume aligns with this opportunity.</p><span className="mode-pill">{scoreDetails.used_mode === "legacy" ? "Score details not recorded" : `Used: ${scoreDetails.used_mode?.toUpperCase() || "TF-IDF"}${scoreDetails.requested_mode !== scoreDetails.used_mode ? ` · requested ${scoreDetails.requested_mode?.toUpperCase()}` : ""}`}</span></div><div className="score-gauge" style={{ "--score": `${result.match_score}%` }}><div className="score-gauge-inner"><strong>{result.match_score}<small>%</small></strong><span>alignment</span></div></div><div className="score-disclaimer"><CircleHelp size={15} /><span>{result.score_explanation}</span></div>{scoreDetails.fallback_reason && <div className="fallback-note">Semantic model unavailable; this result uses TF-IDF. {scoreDetails.fallback_reason}</div>}</section>
      <section className="result-card comparison-card"><div className="card-heading"><div><span className="card-kicker">SCORE EXPLANATION</span><h2>Matching method comparison</h2></div><Target size={18} className="muted-icon" /></div><ScoreComparison scores={scoreDetails} /><p className="card-subtext">TF-IDF measures weighted word/phrase overlap. Semantic scores compare local sentence embeddings. Hybrid is the configured weighted mean. None is a hiring probability or guaranteed ATS score.</p>{scoreDetails.hybrid_weights && <p className="formula-note">Hybrid weights · TF-IDF {Math.round(scoreDetails.hybrid_weights.tfidf * 100)}% / semantic {Math.round(scoreDetails.hybrid_weights.semantic * 100)}%</p>}</section>
      <section className="result-card skills-card"><div className="card-heading"><div><span className="card-kicker">SKILLS SNAPSHOT</span><h2>Your experience, mapped</h2></div><span className="coverage-chip">{skills.required_skill_count ? `${skills.required_coverage}% required coverage` : "No explicit required skills found"}</span></div>
        {skills.required_skill_count > 0 && <div className="skill-coverage"><div className="coverage-bar" role="progressbar" aria-label="Required skill coverage" aria-valuemin="0" aria-valuemax="100" aria-valuenow={skills.required_coverage}><span style={{ width: `${skills.required_coverage}%` }} /></div><p>{skills.matched_required.length} of {skills.required_skill_count} explicit required skills detected in the resume. This is separate from textual similarity; not detected does not mean the candidate lacks a skill.</p></div>}
        <SkillGroup title="Required skills matched" items={skills.matched_required} tone="green" empty="No required-skill matches detected." />
        <SkillGroup title="Required skills not detected" items={skills.missing_required} tone="amber" empty="Every detected required skill was found in your resume." />
        <SkillGroup title="Preferred skills matched" items={skills.matched_preferred} tone="blue" empty="No preferred-skill matches detected." />
        <SkillGroup title="Preferred skills not detected" items={skills.missing_preferred} tone="blue" empty="Every detected preferred skill was found in your resume." />
        <SkillGroup title="Mentioned · requirement status unclear" items={skills.matched_unspecified} tone="neutral" empty="No status-unclear job skills were found in your resume." />
        <SkillGroup title="Mentioned · not detected (status unclear)" items={skills.missing_unspecified} tone="neutral" empty="No other job skills with unclear status." />
        <SkillGroup title="Additional skills" items={skills.additional} tone="neutral" empty="No additional catalog skills detected." />
        <div className="job-expectations"><strong>Also identified in the description</strong><span>Experience: {job.experience_requirements.length ? job.experience_requirements.join("; ") : "No specific duration found"}</span><span>Education: {job.education_requirements.length ? job.education_requirements.join("; ") : "No education requirement detected"}</span></div>
      </section>
      <section className="result-card chart-card"><div className="card-heading"><div><span className="card-kicker">A CLOSER LOOK</span><h2>Resume breakdown</h2></div><BarChart3 size={18} className="muted-icon" /></div><div className="extraction-status"><FileText size={14} /><span>{extraction.method === "ocr" ? `OCR text extraction · ${extraction.ocr_pages} page(s)` : extraction.method === "mixed" ? `Mixed native and OCR extraction · ${extraction.ocr_pages} page(s) OCR-processed` : extraction.method === "native_text" ? "Native text extraction · OCR was not needed" : "Extraction method was not recorded for this saved analysis"}</span></div><div className="candidate-contact"><span><strong>Candidate</strong>{candidate.name}</span><span><strong>Email</strong>{candidate.email || "Not detected"}</span><span><strong>Phone</strong>{candidate.phone || "Not detected"}</span></div><div className="chart-wrap"><Suspense fallback={<div className="chart-loading">Preparing relevance chart…</div>}><AnalysisChart data={chartData} /></Suspense></div><div className="section-contributions"><h3>Section-level relevance</h3><p>{result.section_contribution_explanation || "These are independent diagnostic comparisons, not additive score components."}</p>{(result.section_contributions || []).length ? result.section_contributions.map((item) => <ScoreBar key={item.section} label={item.section} value={item.tfidf_similarity} />) : <span className="muted-copy">No saved section-level comparisons are available.</span>}</div><div className="breakdown-list">{Object.entries(result.breakdown).map(([name, section]) => <details className="breakdown-entry" key={name}><summary><span className={section.present ? "breakdown-check" : "breakdown-missing"}>{section.present ? <Check size={12} /> : <X size={12} />}</span><span>{name[0].toUpperCase() + name.slice(1)}</span><span>{section.present ? `${section.items.length} lines found` : "Not identified"}</span></summary>{section.items.length > 0 && <ul>{section.items.map((item, index) => <li key={`${name}-${index}`}>{item}</li>)}</ul>}</details>)}</div></section>
      <section className="result-card keywords-card"><div className="card-heading"><div><span className="card-kicker">LANGUAGE THAT CONNECTS</span><h2>Keyword analysis</h2></div><span className="small-count">{keywords.found.length} of {keywords.important.length}</span></div><p className="card-subtext">High-signal terms from the job description, weighted by TF-IDF relevance.</p><SkillGroup title="Matched required keywords" items={keywords.matched_required || skills.matched_required} tone="green" empty="No explicit required skills were detected in both texts." /><SkillGroup title="Missing required keywords" items={keywords.missing_required || skills.missing_required} tone="amber" empty="No required-skill keywords were detected as missing." /><SkillGroup title="Missing preferred keywords" items={keywords.missing_preferred || skills.missing_preferred} tone="blue" empty="No preferred-skill keywords were detected as missing." /><div className="keyword-list">{keywords.important.length ? keywords.important.map((item) => <span className={`keyword-tag ${item.found ? "keyword-found" : "keyword-missing"}`} key={item.term}>{item.found && <Check size={11} />}{item.term}</span>) : <p className="muted-copy">Not enough distinctive terms to display.</p>}</div><div className="keyword-legend"><span><i className="legend-dot green" />Found in resume</span><span><i className="legend-dot gray" />Worth considering</span></div></section>
      <section className="result-card strengths-card"><div className="card-heading"><div><span className="card-kicker">WHAT'S ALREADY WORKING</span><h2>Resume strengths</h2></div><Award size={19} className="muted-icon" /></div>{strengths.map((text, index) => <div className="insight-line" key={text}><span className="insight-check"><Check size={13} /></span><p>{text}</p></div>)}</section>
      <section className="result-card improvements-card"><div className="card-heading"><div><span className="card-kicker">YOUR NEXT EDIT</span><h2>Ways to make it stronger</h2></div><Lightbulb size={19} className="muted-icon" /></div><div className="suggestion-list">{improvements.map((item, index) => <article className="suggestion" key={`${item.title}-${index}`}><span className="suggestion-index">{String(index + 1).padStart(2, "0")}</span><div><h3>{item.title}</h3><p>{item.why}</p><p className="suggestion-action"><strong>Try this:</strong> {item.action}</p>{item.before && <div className="before-example"><strong>Before (from resume):</strong><p>{item.before}</p></div>}{item.draft && <div className="draft-box"><span><Sparkles size={12} /> WORDING DRAFT — VERIFY BEFORE USING</span><p>{item.draft}</p></div>}</div><ChevronDown size={15} className="muted-icon" /></article>)}</div><div className="truth-note"><LockKeyhole size={14} /><span>Recommendations never ask you to claim experience, skills, or results you don't have.</span></div></section>
    </div>
    <div className="report-footer"><div><strong>This is a conversation starter, not a verdict.</strong><p>Your match score reflects textual relevance — not a guaranteed ATS score or hiring prediction.</p></div><button className="button button-primary" onClick={onNew}>Analyze another role <ArrowRight size={15} /></button></div>
  </div>;
}

function ScoreComparison({ scores }) {
  const values = [
    { label: "TF-IDF", value: scores.tfidf },
    { label: "Semantic", value: scores.semantic },
    { label: "Hybrid", value: scores.hybrid },
  ].filter((item) => item.value !== null && item.value !== undefined);
  return <div className="score-comparison" aria-label="TF-IDF and semantic score comparison">{values.length ? values.map((item) => <ScoreBar key={item.label} {...item} />) : <p className="muted-copy">Component scores were not saved for this older analysis.</p>}</div>;
}

function ScoreBar({ label, value }) {
  return <div className="score-bar-row"><span>{label}</span><div className="score-bar-track"><span style={{ width: `${Math.min(100, Math.max(0, value))}%` }} /></div><strong>{value}%</strong></div>;
}

function SkillGroup({ title, items, tone, empty }) {
  return <div className="skill-group"><div className="skill-group-title"><span>{title}</span><span>{items.length}</span></div><div className="skill-tags">{items.length ? items.map((item) => <span className={`skill-tag skill-${tone}`} key={item}>{tone === "green" && <Check size={12} />}{item}</span>) : <span className="empty-skill">{empty}</span>}</div></div>;
}

function App() {
  const [user, setUser] = useState(null);
  const [authStatus, setAuthStatus] = useState("checking");
  const [view, setView] = useState("landing");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    api("/api/auth/me")
      .then(async (response) => {
        if (active) setUser(await response.json());
      })
      .catch((authError) => {
        if (!active) return;
        setUser(null);
        if (authError.status === 401 && !/sign in to access/i.test(authError.message)) {
          setNotice("Your session expired or is no longer valid. Please sign in again.");
          setView("login");
        }
      })
      .finally(() => {
        if (active) setAuthStatus("ready");
      });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    function handleUnauthorized() {
      setUser(null);
      setNotice("Your session expired. Please sign in again.");
      setView("login");
    }
    window.addEventListener("resumeai:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("resumeai:unauthorized", handleUnauthorized);
  }, []);

  function authenticated(account) {
    setUser(account);
    setNotice("");
    setAuthStatus("ready");
  }

  function logout() {
    setUser(null);
    setView("landing");
    setNotice("");
  }

  if (authStatus === "checking") {
    return <main className="auth-loading"><Logo /><span><LoaderCircle size={16} className="spin" /> Checking your session…</span></main>;
  }
  if (user) return <Dashboard user={user} onExit={logout} />;
  if (view === "login" || view === "signup") {
    return <AuthForm mode={view} notice={notice} onAuthenticated={authenticated} onSwitch={() => { setNotice(""); setView(view === "signup" ? "login" : "signup"); }} />;
  }
  return <Landing onStart={() => { setNotice(""); setView("signup"); }} onLogin={() => { setNotice(""); setView("login"); }} />;
}

export default App;
