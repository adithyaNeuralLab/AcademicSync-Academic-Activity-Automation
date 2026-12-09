import React, { useEffect, useState } from "react";

const TABS = [
  { id: "overview", label: "Overview & Compliance" },
  { id: "attendance", label: "Attendance & Risk Analytics" },
  { id: "obe", label: "CO-PO & Syllabus Progress" },
  { id: "workload", label: "Workload & Timetable" },
  { id: "workflows", label: "Accreditation, DMS & AI" }
];

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function statusBadge(status) {
  if (["eligible", "optimal", "approved", "verified", "low"].includes(status)) return "badge badge-ok";
  if (["warning", "condonation_eligible", "underloaded", "medium", "submitted"].includes(status)) return "badge badge-warn";
  return "badge badge-danger";
}

export default function App() {
  const [tab, setTab] = useState("overview");
  const [data, setData] = useState(null);
  const [events, setEvents] = useState([]);
  const [lastSeq, setLastSeq] = useState(0);
  const [aiInput, setAiInput] = useState("All faculty must submit CS301 IA marks by 2026-09-25 and complete CO mapping.");
  const [aiMode, setAiMode] = useState("circular");
  const [aiOutput, setAiOutput] = useState(null);
  const [reportText, setReportText] = useState("");
  const [error, setError] = useState("");

  async function refreshDashboard() {
    try {
      const res = await fetch("/api/dashboard");
      const json = await res.json();
      setData(json);
      setError("");
    } catch (err) {
      setError(String(err));
    }
  }

  async function pollEvents(seq) {
    try {
      const res = await fetch(`/api/events/stream?since=${seq}`);
      const json = await res.json();
      if (json.events && json.events.length > 0) {
        setEvents((prev) => [...prev, ...json.events].slice(-20));
        setLastSeq(json.events[json.events.length - 1].event_seq);
      }
    } catch {
      // Ignore transient poll errors
    }
  }

  useEffect(() => {
    refreshDashboard();
    pollEvents(0);
  }, []);

  useEffect(() => {
    const timer = setInterval(() => pollEvents(lastSeq), 5000);
    return () => clearInterval(timer);
  }, [lastSeq]);

  async function handleApproveDoc(docId, approve) {
    await fetch("/api/dms/approve", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-User-Id": "USR-HOD" },
      body: JSON.stringify({ doc_id: docId, approve })
    });
    refreshDashboard();
  }

  async function handlePolicySwitch(policyId) {
    await fetch("/api/policy/activate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ policy_id: policyId })
    });
    refreshDashboard();
  }

  async function handleAiAnalyze() {
    const res = await fetch("/api/ai/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: aiInput, mode: aiMode })
    });
    setAiOutput(await res.json());
  }

  async function loadOfficialReport(templateId) {
    const res = await fetch(`/api/reports/${templateId}`);
    const json = await res.json();
    setReportText(json.markdown || JSON.stringify(json, null, 2));
  }

  if (!data) {
    return (
      <div className="main">
        <div className="card">
          <h2>Loading AcademicSync Dashboard...</h2>
          {error && <p>{error}</p>}
        </div>
      </div>
    );
  }

  const ov = data.overview;
  const inst = ov.institution;

  return (
    <div>
      <header className="topbar">
        <div>
          <h1>AcademicSync – Academic Activity Automation</h1>
          <div className="subtitle">
            {inst.name} | {inst.department} | {inst.academic_year} ({inst.semester})
          </div>
        </div>
        <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
          <span className="badge badge-ok">Policy: {ov.active_policy}</span>
          <button className="btn btn-secondary" onClick={() => handlePolicySwitch(ov.active_policy === "VTU-2022" ? "AICTE-OBE" : "VTU-2022")}>
            Switch Policy
          </button>
          <button className="btn" onClick={refreshDashboard}>Refresh</button>
        </div>
      </header>

      <nav className="tabs">
        {TABS.map((t) => (
          <button key={t.id} className={`tab-btn ${tab === t.id ? "active" : ""}`} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>

      <main className="main">
        {tab === "overview" && (
          <>
            <div className="kpi-grid">
              <div className="card"><div className="kpi-label">Courses</div><div className="kpi-value">{ov.courses}</div></div>
              <div className="card"><div className="kpi-label">Students</div><div className="kpi-value">{ov.students}</div></div>
              <div className="card"><div className="kpi-label">Compliance Score</div><div className="kpi-value">{data.compliance.compliance_score}%</div></div>
              <div className="card"><div className="kpi-label">NBA Readiness</div><div className="kpi-value">{data.accreditation.NBA.score_percentage}%</div></div>
              <div className="card"><div className="kpi-label">NAAC Readiness</div><div className="kpi-value">{data.accreditation.NAAC.score_percentage}%</div></div>
              <div className="card"><div className="kpi-label">Placement %</div><div className="kpi-value">{data.placement_stats.placement_percentage}%</div></div>
            </div>

            <div className="grid-2">
              <div className="card">
                <h3>Department & Programme Units</h3>
                <table>
                  <thead><tr><th>Department</th><th>Programme</th><th>Intake</th><th>HOD</th></tr></thead>
                  <tbody>
                    {data.department_comparisons.map((d) => (
                      <tr key={d.department}>
                        <td>{d.department}</td><td>{d.programme}</td><td>{d.intake}</td><td>{d.hod_name}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="card">
                <h3>Compliance Findings ({data.compliance.total_findings})</h3>
                <table>
                  <thead><tr><th>Severity</th><th>Category</th><th>Target</th><th>Message</th></tr></thead>
                  <tbody>
                    {data.compliance.findings.map((f, idx) => (
                      <tr key={idx}>
                        <td><span className={statusBadge(f.severity === "low" ? "low" : f.severity === "medium" ? "medium" : "high")}>{f.severity}</span></td>
                        <td>{f.category}</td><td>{f.target}</td><td>{f.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="card">
              <h3>Real-Time Activity & Event Stream</h3>
              <table>
                <thead><tr><th>Time</th><th>Category</th><th>Activity</th><th>Details</th></tr></thead>
                <tbody>
                  {[...data.activity_log].reverse().slice(0, 8).map((a) => (
                    <tr key={a.entry_id}>
                      <td>{a.timestamp.slice(0, 19)}</td><td>{a.category}</td><td>{a.title}</td><td>{a.details}</td>
                    </tr>
                  ))}
                  {events.slice(-4).map((e) => (
                    <tr key={`rt-${e.event_seq}`}>
                      <td>{e.created_at}</td><td>{e.category}</td><td>{e.title}</td><td>{e.details}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {tab === "attendance" && (
          <div className="grid-2">
            <div className="card">
              <h3>Attendance Heatmap</h3>
              {data.attendance_heatmap.map((course) => (
                <div key={course.course_code} style={{ marginBottom: "1rem" }}>
                  <strong>{course.course_code}</strong> (Avg: {course.average_attendance_pct}%, Required: {course.required_pct}%)
                  <table style={{ marginTop: "0.5rem" }}>
                    <thead><tr><th>Student</th><th>Attended</th><th>%</th><th>Standing</th></tr></thead>
                    <tbody>
                      {course.students.map((s) => (
                        <tr key={s.student_id}>
                          <td>{s.student_id}</td>
                          <td>{s.attended_sessions}/{s.total_sessions}</td>
                          <td>{s.attendance_pct}%</td>
                          <td><span className={statusBadge(s.standing)}>{s.standing}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </div>

            <div className="card">
              <h3>Predictive At-Risk Student Indicators</h3>
              <table>
                <thead><tr><th>Student</th><th>Risk Score</th><th>Level</th><th>Recommended Action</th></tr></thead>
                <tbody>
                  {data.predictive_analytics.at_risk_students.map((r) => (
                    <tr key={r.student_id}>
                      <td>{r.student_id}</td>
                      <td>{r.risk_score}</td>
                      <td><span className={statusBadge(r.risk_level)}>{r.risk_level}</span></td>
                      <td>{r.recommended_action}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "obe" && (
          <div className="grid-2">
            <div className="card">
              <h3>Syllabus Completion Charts</h3>
              {data.syllabus_completion.map((c) => (
                <div key={c.course_code} style={{ marginBottom: "1rem" }}>
                  <div style={{ display: "flex", justifyContent: "space-between" }}>
                    <strong>{c.course_code}</strong>
                    <span>{c.completed_topics}/{c.total_topics} topics ({c.completion_percentage}%)</span>
                  </div>
                  <div className="bar-track" style={{ marginTop: "0.35rem" }}>
                    <div className="bar-fill" style={{ width: `${c.completion_percentage}%` }} />
                  </div>
                </div>
              ))}
            </div>

            <div className="card">
              <h3>CO–PO Attainment Matrix</h3>
              {data.co_po_attainment.map((att) => (
                <div key={att.course_code}>
                  <strong>{att.course_code}</strong> (Avg CO Attainment: {att.average_co_attainment} / 3.0)
                  <table style={{ marginTop: "0.5rem" }}>
                    <thead><tr><th>CO</th><th>Bloom</th><th>Direct %</th><th>Final Level</th></tr></thead>
                    <tbody>
                      {att.co_attainment.map((co) => (
                        <tr key={co.co_code}>
                          <td>{co.co_code}</td><td>{co.bloom_level}</td><td>{co.direct_attainment_pct}%</td><td>{co.final_attainment_level}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === "workload" && (
          <div className="grid-2">
            <div className="card">
              <h3>Faculty Workload Distribution</h3>
              <table>
                <thead><tr><th>Faculty</th><th>Teaching</th><th>Duties</th><th>Total Hrs/Wk</th><th>Utilization</th><th>Status</th></tr></thead>
                <tbody>
                  {data.workload_distribution.faculty_reports.map((f) => (
                    <tr key={f.faculty_id}>
                      <td>{f.name}</td><td>{f.teaching_weekly_hours}</td><td>{f.duty_weekly_hours}</td>
                      <td>{f.total_weekly_hours}</td><td>{f.utilization_pct}%</td>
                      <td><span className={statusBadge(f.status)}>{f.status}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="card">
              <h3>Generated Weekly Timetable</h3>
              <table>
                <thead><tr><th>Day</th><th>Period</th><th>Course</th><th>Faculty</th><th>Room</th></tr></thead>
                <tbody>
                  {data.timetable_slots.map((sl) => (
                    <tr key={sl.slot_id}>
                      <td>{WEEKDAYS[sl.weekday]}</td><td>P{sl.period} ({sl.start_time})</td>
                      <td>{sl.course_code} ({sl.session_type})</td><td>{sl.faculty_id}</td><td>{sl.room_id}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "workflows" && (
          <div className="grid-2">
            <div className="card">
              <h3>Collaborative DMS Approval Workflow</h3>
              <table>
                <thead><tr><th>Doc ID</th><th>Title</th><th>Status</th><th>Action</th></tr></thead>
                <tbody>
                  {data.documents.map((d) => (
                    <tr key={d.doc_id}>
                      <td>{d.doc_id}</td><td>{d.title}</td>
                      <td><span className={statusBadge(d.approval_status)}>{d.approval_status}</span></td>
                      <td>
                        <button className="btn" onClick={() => handleApproveDoc(d.doc_id, true)}>Approve & Sign</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <h3 style={{ marginTop: "1.25rem" }}>Official Audit & Accreditation Reports</h3>
              <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
                {["AICTE", "NBA", "NAAC", "VTU", "IQAC"].map((t) => (
                  <button key={t} className="btn btn-secondary" onClick={() => loadOfficialReport(t)}>{t}</button>
                ))}
              </div>
              {reportText && <pre style={{ background: "#f8fafc", padding: "0.75rem", borderRadius: "6px", overflowX: "auto", maxHeight: "220px" }}>{reportText}</pre>}
            </div>

            <div className="card">
              <h3>AI Academic Assistant</h3>
              <select value={aiMode} onChange={(e) => setAiMode(e.target.value)} style={{ marginBottom: "0.5rem" }}>
                <option value="circular">Summarize Circular & Extract Actions</option>
                <option value="bloom">Recommend Bloom's Taxonomy Level</option>
                <option value="lesson_plan">Generate Draft Lesson Plan</option>
              </select>
              <textarea rows={4} value={aiInput} onChange={(e) => setAiInput(e.target.value)} />
              <button className="btn" style={{ marginTop: "0.5rem" }} onClick={handleAiAnalyze}>Run AI Assistant</button>
              {aiOutput && (
                <pre style={{ background: "#f8fafc", padding: "0.75rem", marginTop: "0.75rem", borderRadius: "6px", overflowX: "auto" }}>
                  {JSON.stringify(aiOutput, null, 2)}
                </pre>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
