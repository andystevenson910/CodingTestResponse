import { useEffect, useState } from "react";
import axios from "axios";

const API = "http://localhost:8000";

export default function App() {
  const [contracts, setContracts] = useState([]);
  const [form, setForm] = useState({ title: "", counterparty: "", status: "draft", start_date: "", end_date: "", notes: "" });
  const [statusFilter, setStatusFilter] = useState("");
  const [q, setQ] = useState("");

  const [expandedId, setExpandedId] = useState(null);
  const [expandedNotesId, setExpandedNotesId] = useState(null);
  const [loadingSummary, setLoadingSummary] = useState(false);

  const load = async () => {
    const params = {};
    if (statusFilter) params.status = statusFilter;
    if (q) params.q = q;
    const res = await axios.get(`${API}/contracts`, { params });
    setContracts(res.data);
  };

  useEffect(() => { load(); }, [statusFilter, q]);

  const submit = async (e) => {
    e.preventDefault();
    
    // Validate required fields
    if (!form.title || !form.counterparty) {
      alert("Error: Title and Counterparty are required");
      return;
    }
    
    // Validate dates
    if (form.start_date && form.end_date) {
      if (new Date(form.end_date) <= new Date(form.start_date)) {
        alert("Error: End date must be after start date");
        return;
      }
    }
    
    try {
      await axios.post(`${API}/contracts`, form);
      setForm({ title: "", counterparty: "", status: "draft", start_date: "", end_date: "", notes: "" });
      load();
    } catch (error) {
      alert("Error: " + (error.response?.data?.detail || "Failed to create contract"));
    }
  };

  const setStatus = async (id, status) => {
    await axios.patch(`${API}/contracts/${id}`, { status });
    load();
  };

  const toggleExpand = async (id) => {
    // If already expanded, just collapse it
    if (expandedId === id) {
      setExpandedId(null);
      return;
    }
    // Expand it
    setExpandedId(id);
    
    // Check if this contract has a summary
    const contract = contracts.find(c => c.id === id);
    if (!contract.summary) {
      // Auto-generate if no summary exists
      setLoadingSummary(true);
      try {
        await axios.post(`${API}/contracts/${id}/summarize`);
        await load();
      } catch (error) {
        alert("Failed to generate summary: " + (error.response?.data?.detail || error.message));
      } finally {
        setLoadingSummary(false);
      }
    }
  };

  const toggleNotes = (id) => {
    if (expandedNotesId === id) {
      setExpandedNotesId(null);
      return;
    }
    setExpandedNotesId(id); 
  };
    

  return (
    <div style={{ maxWidth: 900, margin: "2rem auto", fontFamily: "system-ui" }}>
      <h1>Contract Mini-Manager</h1>

      <section style={{ margin: "1rem 0", padding: "1rem", border: "1px solid #ddd", borderRadius: 8 }}>
        <h2>Create Contract</h2>
        <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "grid", gap: 8, gridTemplateColumns: "1fr 1fr 1fr" }}>
            <input placeholder="Title" value={form.title}
                   onChange={(e) => setForm({ ...form, title: e.target.value })} />
            <input placeholder="Counterparty" value={form.counterparty}
                   onChange={(e) => setForm({ ...form, counterparty: e.target.value })} />
            <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
              <option value="draft">draft</option>
              <option value="active">active</option>
              <option value="expired">expired</option>
            </select>
            <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
              <label style={{ fontSize: "12px", color: "#666" }}>Start Date</label>
              <input type="date" value={form.start_date}
                     onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
              <label style={{ fontSize: "12px", color: "#666" }}>End Date</label>
              <input type="date" value={form.end_date}
                     onChange={(e) => setForm({ ...form, end_date: e.target.value })} />
            </div>
            <input placeholder="Notes" value={form.notes}
                   onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </div>
          <button type="submit" style={{ 
            backgroundColor: "#28a745", 
            color: "white", 
            border: "none", 
            padding: "10px", 
            borderRadius: 4,
            cursor: "pointer",
            fontSize: "16px"
          }}>Add Contract</button>
        </form>
      </section>

      <section style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 12 }}>
        <strong>Filter:</strong>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All</option>
          <option value="draft">draft</option>
          <option value="active">active</option>
          <option value="expired">expired</option>
        </select>
        <input placeholder="Search title or counterparty…" value={q} onChange={(e) => setQ(e.target.value)} style={{ flex: 1 }} />
      </section>

      <table width="100%" cellPadding="8" style={{ borderCollapse: "collapse" }}>
        <thead>
          <tr style={{ background: "#f8f8f8" }}>
            <th align="left">Title</th>
            <th align="left">Counterparty</th>
            <th align="left">Status</th>
            <th align="left">Start Date</th>
            <th align="left">End Date</th>
            <th align="left">Actions</th>
          </tr>
        </thead>
        <tbody>
          {contracts.map(c => (
            <>
              <tr key={c.id} style={{ borderTop: "1px solid #eee" }}>
                <td>{c.title}</td>
                <td>{c.counterparty}</td>
                <td>{c.status}</td>
                <td>{c.start_date || "-"}</td>
                <td>{c.end_date || "-"}</td>
                <td>
                  <button onClick={() => setStatus(c.id, "active")} style={{ marginRight: 4 }}>Set Active</button>
                  <button onClick={() => setStatus(c.id, "expired")} style={{ marginRight: 4 }}>Set Expired</button>
                  <button 
                    onClick={() => toggleNotes(c.id)}
                    style={{ 
                      backgroundColor: expandedNotesId === c.id ? "#17a2b8" : "#6c757d",
                      color: "white",
                      border: "none",
                      padding: "4px 8px",
                      borderRadius: 4,
                      cursor: "pointer",
                      marginRight: 4
                    }}
                  >
                    {expandedNotesId === c.id ? "▲" : "▼"} Notes
                  </button>
                  <button 
                    onClick={() => toggleExpand(c.id)}
                    style={{ 
                      backgroundColor: expandedId === c.id ? "#ffc107" : "#007bff",
                      color: "white",
                      border: "none",
                      padding: "4px 8px",
                      borderRadius: 4,
                      cursor: "pointer"
                    }}
                  >
                    {expandedId === c.id ? "▲" : "▼"} Summary
                  </button>
                </td>
              </tr>
              {expandedNotesId === c.id && (
                <tr key={`${c.id}-notes`} style={{ backgroundColor: "#f0f8ff" }}>
                  <td colSpan="6" style={{ padding: "1rem", borderTop: "1px solid #ddd" }}>
                    <strong style={{ fontSize: "14px", color: "#333" }}>Notes:</strong>
                    {c.notes ? (
                      <p style={{ margin: "0.5rem 0", padding: "0.75rem", backgroundColor: "white", border: "1px solid #e0e0e0", borderRadius: 4, whiteSpace: "pre-wrap" }}>
                        {c.notes}
                      </p>
                    ) : (
                      <p style={{ color: "#666", fontSize: "14px", marginTop: "0.5rem" }}>
                        No notes available.
                      </p>
                    )}
                  </td>
                </tr>
              )}
              {expandedId === c.id && (
                <tr key={`${c.id}-summary`} style={{ backgroundColor: "#f9f9f9" }}>
                  <td colSpan="6" style={{ padding: "1rem", borderTop: "1px solid #ddd" }}>
                    <strong style={{ fontSize: "14px", color: "#333" }}>AI Summary:</strong>
                    {loadingSummary ? (
                      <p style={{ color: "#666", fontSize: "14px", marginTop: "0.5rem" }}>
                        ⏳ Generating summary...
                      </p>
                    ) : c.summary ? (
                      <p style={{ margin: "0.5rem 0", padding: "0.75rem", backgroundColor: "white", border: "1px solid #e0e0e0", borderRadius: 4 }}>
                        {c.summary}
                      </p>
                    ) : (
                      <p style={{ color: "#666", fontSize: "14px", marginTop: "0.5rem" }}>
                        No summary available.
                      </p>
                    )}
                  </td>
                </tr>
              )}
            </>
          ))}
          {contracts.length === 0 && (
            <tr><td colSpan="6" style={{ color: "#666" }}>No contracts found.</td></tr>
          )}
        </tbody>
      </table>
      <div style={{ marginTop: "1.5rem", textAlign: "right" }}>
        <button
          onClick={() => window.location.href = `${API}/contracts/export`}
          style={{
            backgroundColor: "#28a745",
            color: "white",
            border: "none",
            padding: "10px 18px",
            fontSize: "16px",
            borderRadius: "6px",
            cursor: "pointer"
          }}
        >
        Download All (.csv)
        </button>
      </div>
    </div>
  );
}