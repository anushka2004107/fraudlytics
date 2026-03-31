import { useMemo, useState } from "react";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
const PRODUCT_NAME = "Fraudlytics";

const initialLogin = { email: "", password: "" };
const initialRegister = { name: "", email: "", password: "" };

function App() {
  const [token, setToken] = useState("");
  const [user, setUser] = useState(null);
  const [activeView, setActiveView] = useState("current");
  const [loginForm, setLoginForm] = useState(initialLogin);
  const [registerForm, setRegisterForm] = useState(initialRegister);
  const [authMode, setAuthMode] = useState("login");
  const [authMessage, setAuthMessage] = useState("");
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadSummary, setUploadSummary] = useState(null);
  const [history, setHistory] = useState([]);
  const [cases, setCases] = useState([]);
  const [selectedCase, setSelectedCase] = useState(null);
  const [selectedRowModal, setSelectedRowModal] = useState(null);
  const [caseForm, setCaseForm] = useState({ status: "New", analyst_note: "" });
  const [selectedExplanation, setSelectedExplanation] = useState(null);
  const [explanationLoading, setExplanationLoading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [downloadLoading, setDownloadLoading] = useState(false);

  const headers = useMemo(() => {
    if (!token) {
      return {};
    }
    return { Authorization: `Bearer ${token}` };
  }, [token]);

  async function handleRegister(event) {
    event.preventDefault();
    setLoading(true);
    setAuthMessage("");
    try {
      const response = await fetch(`${API_BASE_URL}/api/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(registerForm),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Registration failed.");
      }
      setToken(data.access_token);
      setUser(data.user);
      setAuthMessage("Account created successfully.");
      setRegisterForm(initialRegister);
      await loadHistory(data.access_token);
      await loadCases(data.access_token);
    } catch (error) {
      setAuthMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleLogin(event) {
    event.preventDefault();
    setLoading(true);
    setAuthMessage("");
    try {
      const response = await fetch(`${API_BASE_URL}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(loginForm),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Login failed.");
      }
      setToken(data.access_token);
      setUser(data.user);
      setAuthMessage("Logged in successfully.");
      setLoginForm(initialLogin);
      await loadHistory(data.access_token);
      await loadCases(data.access_token);
    } catch (error) {
      setAuthMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadHistory(overrideToken = token) {
    if (!overrideToken) {
      return;
    }
    const response = await fetch(`${API_BASE_URL}/api/history`, {
      headers: { Authorization: `Bearer ${overrideToken}` },
    });
    const data = await response.json();
    if (response.ok) {
      setHistory(data);
    }
  }

  async function loadCases(overrideToken = token) {
    if (!overrideToken) {
      return;
    }
    const response = await fetch(`${API_BASE_URL}/api/history/cases`, {
      headers: { Authorization: `Bearer ${overrideToken}` },
    });
    const data = await response.json();
    if (response.ok) {
      setCases(data);
    }
  }

  async function handleUpload(event) {
    event.preventDefault();
    if (!uploadFile || !token) {
      return;
    }

    setLoading(true);
    setAuthMessage("");
    try {
      const formData = new FormData();
      formData.append("file", uploadFile);

      const response = await fetch(`${API_BASE_URL}/api/predict/upload`, {
        method: "POST",
        headers,
        body: formData,
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Upload failed.");
      }
      setUploadSummary(data);
      setSelectedExplanation(null);
      setAuthMessage(
        "Upload scored successfully. Use Explain on any preview row to see why it was ranked as suspicious."
      );
      await loadHistory();
      await loadCases();
    } catch (error) {
      setAuthMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleDownload() {
    if (!uploadSummary?.download_url || !token) {
      return;
    }

    setDownloadLoading(true);
    setAuthMessage("");
    try {
      const response = await fetch(`${API_BASE_URL}${uploadSummary.download_url}`, {
        headers,
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Download failed.");
      }

      const blob = await response.blob();
      const objectUrl = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = `${uploadSummary.file_name.replace(/\.csv$/i, "") || "scored_results"}_scored.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(objectUrl);
    } catch (error) {
      setAuthMessage(error.message);
    } finally {
      setDownloadLoading(false);
    }
  }

  function logout() {
    setToken("");
    setUser(null);
    setActiveView("current");
    setUploadSummary(null);
    setHistory([]);
    setCases([]);
    setSelectedCase(null);
    setSelectedExplanation(null);
    setAuthMessage("");
  }

  async function loadExplanation(rowIndex) {
    if (!uploadSummary?.upload_id) {
      return;
    }
    setExplanationLoading(true);
    setAuthMessage("");
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/predict/explain/${uploadSummary.upload_id}/${rowIndex}`,
        { headers },
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Could not load explanation.");
      }
      setSelectedExplanation(data);
    } catch (error) {
      setAuthMessage(error.message);
    } finally {
      setExplanationLoading(false);
    }
  }

  function openCase(caseItem) {
    setSelectedCase(caseItem);
    setCaseForm({
      status: caseItem.status,
      analyst_note: caseItem.analyst_note || "",
    });
  }

  function openRowModal(row) {
    setSelectedRowModal(row);
  }

  async function saveCaseReview() {
    if (!selectedCase) {
      return;
    }
    setLoading(true);
    setAuthMessage("");
    try {
      const response = await fetch(`${API_BASE_URL}/api/history/cases/${selectedCase.id}`, {
        method: "PATCH",
        headers: {
          ...headers,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(caseForm),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Could not save case review.");
      }
      setSelectedCase(data);
      setCaseForm({
        status: data.status,
        analyst_note: data.analyst_note || "",
      });
      await loadCases();
      setActiveView("alerts");
      setAuthMessage("Case review saved.");
    } catch (error) {
      setAuthMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  const openCurrentView = () => setActiveView("current");
  const openAlertsView = async () => {
    setActiveView("alerts");
    await loadCases();
  };
  const openHistoryView = async () => {
    setActiveView("history");
    await loadHistory();
  };

  return (
    <div className="app-shell">
      <section className="hero">
        <div className="brand-row">
          <div className="brand-mark" aria-hidden="true">
            <span className="brand-mark-core">F</span>
          </div>
          <div className="brand-copy">
            <p className="brand-name">{PRODUCT_NAME}</p>
            <p className="brand-tagline">Hybrid fraud analytics workspace</p>
          </div>
        </div>
        <div>
          <p className="eyebrow">Fraud Detection as a Service</p>
          <h1>Multi-user fraud analytics for upload, review, and case intelligence</h1>
          <p className="hero-copy">
            Sign in, upload transaction datasets, detect suspicious rows, compare fraud rates across runs,
            and download the scored output from the backend.
          </p>
        </div>
        <div className="hero-pills">
          <span>Secure login</span>
          <span>Upload and analyze</span>
          <span>Case review</span>
          <span>Explainable decisions</span>
        </div>
      </section>

      {!user ? (
        <section className="auth-shell">
          <div className="auth-hero panel">
            <p className="eyebrow">Fraud operations workspace</p>
            <h2>Investigate risk with {PRODUCT_NAME}</h2>
            <p className="hero-copy">
              Upload transaction files, score fraud exposure with hybrid rules plus machine learning,
              review suspicious cases, and track decisions in one analyst-friendly workspace.
            </p>

            <div className="auth-feature-list">
              <div className="auth-feature-card">
                <strong>Hybrid risk engine</strong>
                <p>Combine rule signals and model probabilities into practical analyst risk levels.</p>
              </div>
              <div className="auth-feature-card">
                <strong>Case review workflow</strong>
                <p>Move alerts from new to reviewing to resolved with notes and saved history.</p>
              </div>
              <div className="auth-feature-card">
                <strong>Explainable decisions</strong>
                <p>Inspect row-level reasons behind suspicious transactions and flagged alerts.</p>
              </div>
            </div>
          </div>

          <div className="panel auth-card">
            <div className="auth-card-head">
              <p className="section-kicker">Secure access</p>
              <h3>{authMode === "login" ? "Welcome back" : "Create your analyst account"}</h3>
              <p className="muted">
                {authMode === "login"
                  ? "Sign in to continue reviewing uploads, fraud alerts, and analyst history."
                  : "Create an account to start using the fraud analytics workspace."}
              </p>
            </div>

            <div className="toggle-row auth-toggle">
              <button
                className={authMode === "login" ? "toggle active" : "toggle"}
                onClick={() => setAuthMode("login")}
              >
                Login
              </button>
              <button
                className={authMode === "register" ? "toggle active" : "toggle"}
                onClick={() => setAuthMode("register")}
              >
                Sign up
              </button>
            </div>

            {authMode === "login" ? (
              <form className="stack" onSubmit={handleLogin}>
                <label>
                  Email
                  <input
                    type="email"
                    value={loginForm.email}
                    onChange={(event) =>
                      setLoginForm({ ...loginForm, email: event.target.value })
                    }
                    placeholder="name@company.com"
                    required
                  />
                </label>
                <label>
                  Password
                  <input
                    type="password"
                    value={loginForm.password}
                    onChange={(event) =>
                      setLoginForm({ ...loginForm, password: event.target.value })
                    }
                    placeholder="Enter your password"
                    required
                  />
                </label>
                <button className="primary auth-submit" disabled={loading} type="submit">
                  {loading ? "Working..." : "Log in"}
                </button>
              </form>
            ) : (
              <form className="stack" onSubmit={handleRegister}>
                <label>
                  Name
                  <input
                    value={registerForm.name}
                    onChange={(event) =>
                      setRegisterForm({ ...registerForm, name: event.target.value })
                    }
                    placeholder="Your full name"
                    required
                  />
                </label>
                <label>
                  Email
                  <input
                    type="email"
                    value={registerForm.email}
                    onChange={(event) =>
                      setRegisterForm({ ...registerForm, email: event.target.value })
                    }
                    placeholder="name@company.com"
                    required
                  />
                </label>
                <label>
                  Password
                  <input
                    type="password"
                    value={registerForm.password}
                    onChange={(event) =>
                      setRegisterForm({ ...registerForm, password: event.target.value })
                    }
                    placeholder="Create a password"
                    required
                  />
                </label>
                <button className="primary auth-submit" disabled={loading} type="submit">
                  {loading ? "Working..." : "Create account"}
                </button>
              </form>
            )}

            {authMessage ? <p className="message auth-message">{authMessage}</p> : null}
          </div>
        </section>
      ) : (
        <div className="workspace-shell">
          <aside className="sidebar">
            <div className="sidebar-brand">
              <p className="eyebrow">Analyst workspace</p>
              <div className="sidebar-brand-row">
                <div className="brand-mark brand-mark-small" aria-hidden="true">
                  <span className="brand-mark-core">F</span>
                </div>
                <div>
                  <p className="brand-name sidebar-brand-name">{PRODUCT_NAME}</p>
                </div>
              </div>
              <h2>{user.name || user.email}</h2>
              <p className="muted">
                A mini fraud operations console for upload scoring, case review, and history tracking.
              </p>
            </div>

            <nav className="sidebar-nav">
              <button
                className={activeView === "current" ? "sidebar-link active" : "sidebar-link"}
                onClick={openCurrentView}
                type="button"
              >
                Current upload
              </button>
              <button
                className={activeView === "alerts" ? "sidebar-link active" : "sidebar-link"}
                onClick={openAlertsView}
                type="button"
              >
                Alert queue
              </button>
              <button
                className={activeView === "history" ? "sidebar-link active" : "sidebar-link"}
                onClick={openHistoryView}
                type="button"
              >
                History
              </button>
            </nav>

            <div className="sidebar-stats">
              <div className="sidebar-stat">
                <span>Saved uploads</span>
                <strong>{history.length}</strong>
              </div>
              <div className="sidebar-stat">
                <span>Open cases</span>
                <strong>{cases.filter((item) => item.status === "New" || item.status === "Reviewing").length}</strong>
              </div>
            </div>

            <button className="ghost sidebar-logout" onClick={logout}>
              Log out
            </button>
          </aside>

          <main className="workspace-content">
          <section className="dashboard-header">
            <div>
              <p className="eyebrow">Signed in</p>
              <h2>{user.name || user.email}</h2>
              <p className="hero-copy">
                {activeView === "current"
                  ? "Focus on the file you are working on right now: upload it, inspect the summary, and review the most suspicious rows."
                  : activeView === "alerts"
                    ? "Review flagged cases, update statuses, and leave analyst notes without the upload view getting in the way."
                    : "Open your saved upload history only when you want to compare trends across files."}
              </p>
            </div>
          </section>

          {activeView === "current" ? (
            <>
              {uploadSummary ? (
                <section className="panel current-file-banner">
                  <div>
                    <p className="section-kicker">Current file</p>
                    <h3>{uploadSummary.file_name}</h3>
                    <p className="muted">
                      This workspace is now focused on the file you just uploaded, so you can review its fraud exposure without the history and case queue crowding the page.
                    </p>
                  </div>
                  <div className="current-file-meta">
                    <div className="current-file-chip">
                      <span>Rows</span>
                      <strong>{uploadSummary.rows_count}</strong>
                    </div>
                    <div className="current-file-chip">
                      <span>Exposure</span>
                      <strong>{uploadSummary.predicted_fraud_rate.toFixed(2)}%</strong>
                    </div>
                    <div className="current-file-chip">
                      <span>Avg. hybrid risk</span>
                      <strong>{(uploadSummary.avg_probability * 100).toFixed(2)}%</strong>
                    </div>
                  </div>
                </section>
              ) : null}

              <section className="dashboard-grid">
                <div className="panel upload-panel">
                  <div className="panel-head">
                    <div>
                      <p className="section-kicker">Intake</p>
                      <h3>Upload CSV for fraud scoring</h3>
                    </div>
                  </div>
                  <form className="stack" onSubmit={handleUpload}>
                    <label className="file-field">
                      <span>Select a CSV file</span>
                      <input
                        type="file"
                        accept=".csv"
                        onChange={(event) => setUploadFile(event.target.files?.[0] || null)}
                        required
                      />
                    </label>
                    <button className="primary" disabled={loading || !uploadFile} type="submit">
                      {loading ? "Uploading..." : "Upload and score"}
                    </button>
                  </form>

                  {authMessage ? <p className="message">{authMessage}</p> : null}
                </div>

                <div className="panel summary-panel">
                  <div className="panel-head">
                    <div>
                      <p className="section-kicker">Current file</p>
                      <h3>{uploadSummary ? uploadSummary.file_name : "Latest upload summary"}</h3>
                    </div>
                  </div>
                  {uploadSummary ? (
                    <>
                      <div className="summary-grid">
                        <Metric label="Rows" value={uploadSummary.rows_count} />
                        <Metric label="Estimated fraud exposure" value={`${uploadSummary.predicted_fraud_rate.toFixed(2)}%`} />
                        <Metric label="Actual fraud rate" value={uploadSummary.actual_fraud_rate == null ? "N/A" : `${uploadSummary.actual_fraud_rate.toFixed(2)}%`} />
                        <Metric label="Average hybrid risk score" value={`${(uploadSummary.avg_probability * 100).toFixed(2)}%`} />
                        <Metric label="High-risk alerts" value={uploadSummary.high_risk_count} />
                        <Metric label="Medium-risk review rows" value={uploadSummary.watchlist_count} />
                        <button
                          className="download-link"
                          onClick={handleDownload}
                          disabled={downloadLoading}
                          type="button"
                        >
                          {downloadLoading ? "Preparing download..." : "Download scored CSV"}
                        </button>
                      </div>
                      <RiskBreakdownChart summary={uploadSummary} />
                    </>
                  ) : (
                    <p className="muted">No upload summary yet. Score a file to see the current-file dashboard here.</p>
                  )}
                  {uploadSummary ? (
                    <p className="muted">
                      `High-risk alerts` are transactions where the hybrid engine combined model probability and rule signals into a strong final risk score. This page stays focused on the current file only.
                    </p>
                  ) : null}
                </div>
              </section>

              <section className="current-detail-grid">
                <section className="panel">
                  <div className="panel-head">
                    <div>
                      <p className="section-kicker">Queue preview</p>
                      <h3>Top suspicious rows in this upload</h3>
                    </div>
                  </div>
                  {uploadSummary?.preview_rows?.length ? (
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Details</th>
                            <th>Action</th>
                            {Object.keys(uploadSummary.preview_rows[0]).map((key) => (
                              <th key={key}>{key}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {uploadSummary.preview_rows.map((row, index) => (
                            <tr key={index}>
                              <td>
                                <button
                                  className="ghost inline-button"
                                  onClick={() => openRowModal(row)}
                                >
                                  Details
                                </button>
                              </td>
                              <td>
                                <button
                                  className="ghost inline-button"
                                  disabled={explanationLoading}
                                  onClick={() => loadExplanation(row.source_row_index)}
                                >
                                  {explanationLoading ? "Loading..." : "Explain"}
                                </button>
                              </td>
                              {Object.entries(row).map(([key, value], valueIndex) => (
                                <td key={valueIndex}>
                                  {key === "risk_band" ? <RiskBadge value={String(value)} /> : String(value)}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="muted">The preview will show the most suspicious rows from the last uploaded file.</p>
                  )}
                </section>

                <section className="panel intelligence-panel">
                  <div className="panel-head">
                    <div>
                      <p className="section-kicker">Case intelligence</p>
                      <h3>Row-level explanation</h3>
                    </div>
                  </div>
                  {explanationLoading ? (
                    <p className="muted">Loading row explanation...</p>
                  ) : selectedExplanation ? (
                    <>
                      <div className="summary-grid compact-grid">
                        <Metric label="Row index" value={selectedExplanation.source_row_index} />
                        <Metric label="Decision" value={selectedExplanation.prediction} />
                        <Metric label="Final risk score" value={`${(selectedExplanation.probability * 100).toFixed(2)}%`} />
                        <Metric label="ML score" value={`${(selectedExplanation.ml_probability * 100).toFixed(2)}%`} />
                        <Metric label="Rule score" value={`${(selectedExplanation.rule_score * 100).toFixed(2)}%`} />
                        <Metric label="Risk level" value={selectedExplanation.risk_level} />
                      </div>

                      <div className="rule-reason-card">
                        <h4>Rule engine signals</h4>
                        {selectedExplanation.rule_reasons?.length ? (
                          <ul>
                            {selectedExplanation.rule_reasons.map((reason) => (
                              <li key={reason}>{reason}</li>
                            ))}
                          </ul>
                        ) : (
                          <p className="muted">No strong rule triggers for this row.</p>
                        )}
                      </div>

                      <div className="explanation-grid explanation-stack">
                        <div className="panel explanation-card">
                          <h4>Top contributing features</h4>
                          <ExplanationList rows={selectedExplanation.top_features} />
                        </div>
                        <div className="panel explanation-card">
                          <h4>Risk-increasing features</h4>
                          <ExplanationList rows={selectedExplanation.top_positive} />
                        </div>
                        <div className="panel explanation-card">
                          <h4>Risk-reducing features</h4>
                          <ExplanationList rows={selectedExplanation.top_negative} />
                        </div>
                      </div>
                    </>
                  ) : (
                    <p className="muted">Click `Explain` on any preview row to inspect why it ranked as suspicious, even if it was not finally labeled as fraud.</p>
                  )}
                </section>
              </section>
            </>
          ) : null}

          {activeView === "history" ? (
          <section className="panel">
            <div className="history-head">
              <div>
                <p className="section-kicker">Trends</p>
                <h3>Upload history comparison</h3>
              </div>
              <button className="ghost" onClick={() => loadHistory()}>
                Refresh history
              </button>
            </div>

            {history.length ? (
              <>
                <UploadTrendChart history={history} />
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>File</th>
                        <th>Rows</th>
                        <th>Estimated fraud exposure</th>
                        <th>Actual fraud rate</th>
                        <th>Average hybrid risk score</th>
                        <th>Uploaded at</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history.map((item) => (
                        <tr key={item.id}>
                          <td>{item.file_name}</td>
                          <td>{item.rows_count}</td>
                          <td>{item.predicted_fraud_rate.toFixed(2)}%</td>
                          <td>{item.actual_fraud_rate == null ? "N/A" : `${item.actual_fraud_rate.toFixed(2)}%`}</td>
                          <td>{(item.avg_probability * 100).toFixed(2)}%</td>
                          <td>{new Date(item.uploaded_at).toLocaleString()}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <p className="muted">No saved uploads yet. Your comparison history will appear here after the first successful upload.</p>
            )}
          </section>
          ) : null}

          {activeView === "alerts" ? (
          <section className="panel">
            <div className="history-head">
              <div>
                <p className="section-kicker">Operations</p>
                <h3>Alert review queue</h3>
              </div>
              <button className="ghost" onClick={() => loadCases()}>
                Refresh cases
              </button>
            </div>

            {cases.length ? (
              <div className="case-grid">
                <div className="queue-left">
                  <CaseStatusChart cases={cases} />

                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Action</th>
                          <th>File</th>
                          <th>Row</th>
                          <th>Risk level</th>
                          <th>Decision</th>
                          <th>Final score</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {cases.map((caseItem) => (
                          <tr key={caseItem.id}>
                            <td>
                              <button className="ghost inline-button" onClick={() => openCase(caseItem)}>
                                Review
                              </button>
                            </td>
                            <td>{caseItem.file_name}</td>
                            <td>{caseItem.source_row_index}</td>
                            <td><RiskBadge value={caseItem.risk_band} /></td>
                            <td>{caseItem.predicted_label}</td>
                            <td>{(caseItem.final_score * 100).toFixed(2)}%</td>
                            <td><StatusBadge value={caseItem.status} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="case-panel">
                  {selectedCase ? (
                    <>
                      <h4>Case review</h4>
                      <p className="muted">
                        File: {selectedCase.file_name} | Row: {selectedCase.source_row_index}
                      </p>
                      <div className="summary-grid">
                        <Metric label="Risk level" value={selectedCase.risk_band} />
                        <Metric label="Decision" value={selectedCase.predicted_label} />
                        <Metric label="Final score" value={`${(selectedCase.final_score * 100).toFixed(2)}%`} />
                        <Metric label="ML score" value={`${(selectedCase.ml_probability * 100).toFixed(2)}%`} />
                        <Metric label="Rule score" value={`${(selectedCase.rule_score * 100).toFixed(2)}%`} />
                      </div>

                      <div className="stack">
                        <label>
                          Review status
                          <select
                            value={caseForm.status}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, status: event.target.value })
                            }
                          >
                            <option value="New">New</option>
                            <option value="Reviewing">Reviewing</option>
                            <option value="Resolved Fraud">Resolved Fraud</option>
                            <option value="Resolved Safe">Resolved Safe</option>
                          </select>
                        </label>

                        <label>
                          Analyst note
                          <textarea
                            rows="5"
                            value={caseForm.analyst_note}
                            onChange={(event) =>
                              setCaseForm({ ...caseForm, analyst_note: event.target.value })
                            }
                            placeholder="Add review notes, decisions, or escalation comments..."
                          />
                        </label>

                        <button className="primary" disabled={loading} onClick={saveCaseReview} type="button">
                          {loading ? "Saving..." : "Save review"}
                        </button>
                      </div>
                    </>
                  ) : (
                    <p className="muted">Select a case from the queue to review it here.</p>
                  )}
                </div>
              </div>
            ) : (
              <p className="muted">No review cases yet. Upload a file with medium-risk or high-risk rows to populate the queue.</p>
            )}
          </section>
          ) : null}

          {selectedRowModal ? (
            <div className="modal-backdrop" onClick={() => setSelectedRowModal(null)}>
              <div className="modal-card" onClick={(event) => event.stopPropagation()}>
                <div className="modal-head">
                  <div>
                    <p className="section-kicker">Row details</p>
                    <h3>Suspicious transaction snapshot</h3>
                  </div>
                  <button className="ghost inline-button" onClick={() => setSelectedRowModal(null)}>
                    Close
                  </button>
                </div>

                <div className="modal-grid">
                  {Object.entries(selectedRowModal).map(([key, value]) => (
                    <div className="modal-field" key={key}>
                      <span>{key}</span>
                      <strong>{String(value)}</strong>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : null}
          </main>
        </div>
      )}
    </div>
  );
}

function Metric({ label, value }) {
  return (
    <div className="metric-card">
      <p>{label}</p>
      <strong>{value}</strong>
    </div>
  );
}

function ExplanationList({ rows }) {
  return (
    <div className="explanation-list">
      {rows?.map((item, index) => (
        <div className="explanation-item" key={`${item.feature}-${index}`}>
          <div>
            <strong>{item.feature}</strong>
            <p>Value: {String(item.value)}</p>
          </div>
          <span>{Number(item.contribution).toFixed(4)}</span>
        </div>
      ))}
    </div>
  );
}

function RiskBreakdownChart({ summary }) {
  const rows = Number(summary.rows_count || 0);
  const high = Number(summary.high_risk_count || 0);
  const watch = Number(summary.watchlist_count || 0);
  const low = Math.max(rows - high - watch, 0);

  const segments = [
    { label: "Flagged fraud", value: high, className: "segment high" },
    { label: "Watchlist", value: watch, className: "segment watch" },
    { label: "Low risk", value: low, className: "segment low" },
  ].filter((item) => item.value >= 0);

  return (
    <div className="risk-chart-card">
      <div className="risk-chart-head">
        <h4>Risk distribution</h4>
        <span>{rows} total rows</span>
      </div>
      <div className="risk-bar">
        {segments.map((item) => (
          <div
            key={item.label}
            className={item.className}
            style={{ width: rows ? `${(item.value / rows) * 100}%` : "0%" }}
            title={`${item.label}: ${item.value}`}
          />
        ))}
      </div>
      <div className="risk-legend">
        {segments.map((item) => (
          <div className="risk-legend-item" key={item.label}>
            <span className={`risk-dot ${item.className.split(" ")[1]}`} />
            <div>
              <strong>{item.label}</strong>
              <p>
                {item.value} rows ({rows ? ((item.value / rows) * 100).toFixed(2) : "0.00"}%)
              </p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function RiskBadge({ value }) {
  const normalized = String(value).toLowerCase();
  const className = normalized.includes("high")
    ? "badge risk-high"
    : normalized.includes("medium")
      ? "badge risk-medium"
      : "badge risk-low";
  return <span className={className}>{value}</span>;
}

function StatusBadge({ value }) {
  const normalized = String(value).toLowerCase();
  const className = normalized.includes("resolved fraud")
    ? "badge status-fraud"
    : normalized.includes("resolved safe")
      ? "badge status-safe"
      : normalized.includes("review")
        ? "badge status-reviewing"
        : "badge status-new";
  return <span className={className}>{value}</span>;
}

function CaseStatusChart({ cases }) {
  const counts = {
    New: 0,
    Reviewing: 0,
    "Resolved Fraud": 0,
    "Resolved Safe": 0,
  };

  cases.forEach((item) => {
    if (counts[item.status] !== undefined) {
      counts[item.status] += 1;
    }
  });

  const total = Object.values(counts).reduce((sum, value) => sum + value, 0);
  const safeTotal = total || 1;
  const segments = [
    { label: "New", value: counts.New, color: "#60a5fa" },
    { label: "Reviewing", value: counts.Reviewing, color: "#c084fc" },
    { label: "Resolved Fraud", value: counts["Resolved Fraud"], color: "#f97316" },
    { label: "Resolved Safe", value: counts["Resolved Safe"], color: "#14b8a6" },
  ];
  const nonZeroSegments = segments.filter((item) => item.value > 0);
  const dominant = nonZeroSegments.length === 1 ? nonZeroSegments[0] : null;

  const gradient = nonZeroSegments
    .map((item, index, array) => {
      const start = array.slice(0, index).reduce((sum, current) => sum + current.value, 0);
      const end = start + item.value;
      return `${item.color} ${(start / safeTotal) * 100}% ${(end / safeTotal) * 100}%`;
    })
    .join(", ");

  return (
    <div className="status-chart-card">
      <div className="status-chart-ring" style={{ background: `conic-gradient(${gradient || "#334155 0% 100%"})` }}>
        <div className="status-chart-inner">
          <strong>{total}</strong>
          <span>cases</span>
        </div>
      </div>

      <div className="status-chart-legend">
        {dominant ? (
          <div className="chart-callout">
            <strong>100% of current cases are in `{dominant.label}`.</strong>
            <p>Update a few case statuses to reveal a more detailed review-state distribution.</p>
          </div>
        ) : null}
        {segments.map((item) => (
          <div className="status-chart-item" key={item.label}>
            <span className="status-chart-dot" style={{ background: item.color }} />
            <div>
              <strong>{item.label}</strong>
              <p>{item.value}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function UploadTrendChart({ history }) {
  const sorted = [...history]
    .map((item) => ({
      ...item,
      uploadedAtLabel: new Date(item.uploaded_at).toLocaleDateString(),
    }))
    .sort((a, b) => new Date(a.uploaded_at) - new Date(b.uploaded_at));

  const maxValue = Math.max(
    ...sorted.map((item) => item.predicted_fraud_rate),
    ...sorted.map((item) => (item.avg_probability || 0) * 100),
    1,
  );

  return (
    <div className="trend-card">
      <div className="trend-head">
        <div>
          <h4>Upload history trend</h4>
          <p className="muted">Compare estimated fraud exposure with average hybrid risk score across uploads.</p>
        </div>
      </div>

      <div className="trend-chart">
        {sorted.map((item) => (
          <div className="trend-group" key={item.id}>
            <div className="trend-bars">
              <div
                className="trend-bar exposure"
                style={{ height: `${(item.predicted_fraud_rate / maxValue) * 180}px` }}
                title={`Estimated fraud exposure: ${item.predicted_fraud_rate.toFixed(2)}%`}
              />
              <div
                className="trend-bar hybrid"
                style={{ height: `${(((item.avg_probability || 0) * 100) / maxValue) * 180}px` }}
                title={`Average hybrid risk score: ${((item.avg_probability || 0) * 100).toFixed(2)}%`}
              />
            </div>
            <span>{item.uploadedAtLabel}</span>
          </div>
        ))}
      </div>

      <div className="trend-legend">
        <div><span className="trend-dot exposure" /> Estimated fraud exposure</div>
        <div><span className="trend-dot hybrid" /> Average hybrid risk score</div>
      </div>
    </div>
  );
}

export default App;
