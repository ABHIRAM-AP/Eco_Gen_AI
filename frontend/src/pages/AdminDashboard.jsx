import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { analytics } from "../api.js";
import {
  fmtEnergy,
  fmtCarbon,
  fmtNum,
} from "../utils/format.js";

const EMPLOYEES = [
  { id: 2, name: "John Doe", email: "john.doe@ecogen.ai", role: "employee" },
  { id: 3, name: "Jane Smith", email: "jane.smith@ecogen.ai", role: "employee" },
  { id: 4, name: "Mike Jones", email: "mike.jones@ecogen.ai", role: "employee" },
  { id: 5, name: "Sarah Wong", email: "sarah.wong@ecogen.ai", role: "employee" },
  { id: 6, name: "David Lee", email: "david.lee@ecogen.ai", role: "employee" },
];

export default function AdminDashboard() {
  const navigate = useNavigate();
  const [user, setUser] = useState(null);
  const [summary, setSummary] = useState(null);
  const [employeeCards, setEmployeeCards] = useState(
    EMPLOYEES.map((emp) => ({ ...emp, events: null, energy: null, carbon: null }))
  );
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedEmployee, setSelectedEmployee] = useState(null);
  const [err, setErr] = useState(null);
  const [loading, setLoading] = useState(true);

  // Check authentication on mount
  useEffect(() => {
    const token = localStorage.getItem("token");
    const storedUser = localStorage.getItem("user");

    if (!token || !storedUser) {
      navigate("/", { replace: true });
      return;
    }

    const parsedUser = JSON.parse(storedUser);
    setUser(parsedUser);

    if (parsedUser.role !== "admin") {
      navigate("/", { replace: true });
    }
  }, [navigate]);

  const loadData = async () => {
    setLoading(true);
    setErr(null);
    try {
      const [companySummary, ...perEmployee] = await Promise.all([
        analytics.summary().catch(() => null),
        ...EMPLOYEES.map((emp) =>
          analytics.summary({ user_id: emp.id }).catch(() => null)
        ),
      ]);
      setSummary(companySummary);
      setEmployeeCards(
        EMPLOYEES.map((emp, idx) => {
          const s = perEmployee[idx];
          return {
            ...emp,
            events: s?.total_events ?? 0,
            energy: s?.total_energy_kwh ?? 0,
            carbon: s?.total_carbon_gco2eq ?? 0,
            avgCarbon: s?.avg_carbon_gco2eq_per_event ?? null,
            tokens: s?.total_tokens_processed ?? 0,
          };
        })
      );
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleViewEmployee = (emp) => {
    setSelectedEmployee(emp);
  };

  const filteredEmployees = employeeCards.filter(emp =>
    emp.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    emp.email.toLowerCase().includes(searchTerm.toLowerCase())
  );

  if (!user) {
    return <div>Loading...</div>;
  }

  // Employee Detail View
  if (selectedEmployee) {
    return (
      <div>
        <div className="page-header" style={{ alignItems: "center" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
            <button type="button" onClick={() => setSelectedEmployee(null)}>
              ← Back to Company Dashboard
            </button>
            <h1 className="page-title" style={{ fontSize: "1.5rem", margin: 0 }}>
              {selectedEmployee.name} - GPU Dashboard
            </h1>
          </div>
        </div>

        {/* Employee Summary Cards */}
        <section className="kpi-strip cols-4">
          <div className="kpi-cell">
            <div className="kpi-label">Total Events</div>
            <div className="kpi-value">{selectedEmployee.events?.toLocaleString() ?? "—"}</div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">Total Energy</div>
            <div className="kpi-value">
              {fmtEnergy(selectedEmployee.energy)}
              <span className="kpi-unit">kWh</span>
            </div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">Total Carbon</div>
            <div className="kpi-value">
              {fmtCarbon(selectedEmployee.carbon)}
              <span className="kpi-unit">gCO₂e</span>
            </div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">Email</div>
            <div className="kpi-value" style={{ fontSize: "1rem" }}>{selectedEmployee.email}</div>
          </div>
        </section>

        <div className="card">
          <h2 className="card-title">Employee Details</h2>
          <p>Email: {selectedEmployee.email}</p>
          <p>Role: {selectedEmployee.role}</p>
          <p>Total Events: {selectedEmployee.events?.toLocaleString() ?? "—"}</p>
          <p>Energy: {fmtEnergy(selectedEmployee.energy)} kWh</p>
          <p>Carbon: {fmtCarbon(selectedEmployee.carbon)} gCO₂e</p>
          <p>Tokens Processed: {selectedEmployee.tokens?.toLocaleString() ?? "—"}</p>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Company Dashboard</h1>
        </div>
        <button type="button" onClick={loadData} disabled={loading}>
          {loading ? "Refreshing…" : "Refresh"}
        </button>
      </div>

      {/* Search */}
      <div style={{ marginBottom: "1.15rem" }}>
        <input
          type="text"
          className="ctrl"
          placeholder="Search employees..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          style={{ maxWidth: "300px" }}
        />
      </div>

      {err && <div className="error-banner">Error: {err}</div>}

      {/* Company-wide Stats */}
      <section className="kpi-strip cols-4">
        <div className="kpi-cell">
          <div className="kpi-label">Total Events</div>
          <div className="kpi-value">
            {summary ? summary.total_events?.toLocaleString() : "—"}
          </div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Total Energy</div>
          <div className="kpi-value">
            {summary ? fmtEnergy(summary.total_energy_kwh) : "—"}
            <span className="kpi-unit">kWh</span>
          </div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Total Carbon</div>
          <div className="kpi-value">
            {summary ? fmtCarbon(summary.total_carbon_gco2eq) : "—"}
            <span className="kpi-unit">gCO₂e</span>
          </div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Avg Carbon/Event</div>
          <div className="kpi-value">
            {summary?.avg_carbon_gco2eq_per_event != null
              ? fmtNum(summary.avg_carbon_gco2eq_per_event, 2)
              : "—"}
            <span className="kpi-unit">gCO₂e</span>
          </div>
        </div>
      </section>

      {/* Employee Grid */}
      <section className="card" style={{ marginTop: 0 }}>
        <div className="card-head">
          <div>
            <h2 className="card-title">Team Members</h2>
            <p className="card-subtitle">
              {filteredEmployees.length} employees in company
            </p>
          </div>
        </div>

        <div style={{
          display: "grid",
          gridTemplateColumns: filteredEmployees.length > 2 ? "repeat(auto-fill, minmax(280px, 1fr))" : "repeat(auto-fit, minmax(280px, 1fr))",
          gap: "1rem",
          marginTop: "0.5rem"
        }}>
          {filteredEmployees.length > 0 ? (
            filteredEmployees.map((emp) => (
              <div
                key={emp.id}
                className="card"
                style={{
                  cursor: "pointer",
                  transition: "all 0.2s ease",
                  borderLeft: "3px solid var(--accent)",
                  marginBottom: 0,
                }}
                onClick={() => handleViewEmployee(emp)}
                onMouseEnter={(e) => {
                  e.currentTarget.style.transform = "translateY(-2px)";
                  e.currentTarget.style.boxShadow = "0 4px 12px rgba(0,0,0,0.08)";
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.transform = "translateY(0)";
                  e.currentTarget.style.boxShadow = "none";
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.75rem" }}>
                  <div style={{ fontSize: "1.1rem", fontWeight: "600", color: "var(--ink)" }}>
                    {emp.name}
                  </div>
                  <span className="badge ok" style={{ fontSize: "0.7rem" }}>
                    {emp.role}
                  </span>
                </div>
                <div style={{ fontSize: "0.82rem", color: "var(--ink-2)", marginBottom: "0.5rem" }}>
                  {emp.email}
                </div>
                <div className="kpi-strip" style={{ gridTemplateColumns: "1fr 1fr", gap: "0", marginBottom: 0, paddingBottom: 0, border: "none", background: "transparent" }}>
                  <div>
                    <div style={{ fontSize: "0.7rem", color: "var(--muted)" }}>Events</div>
                    <div style={{ fontSize: "1rem", fontWeight: "500" }}>
                      {emp.events != null ? emp.events.toLocaleString() : loading ? "…" : "0"}
                    </div>
                  </div>
                  <div>
                    <div style={{ fontSize: "0.7rem", color: "var(--muted)" }}>Energy</div>
                    <div style={{ fontSize: "1rem", fontWeight: "500", color: "var(--status-ok)" }}>
                      {emp.energy != null ? `${fmtEnergy(emp.energy)} kWh` : loading ? "…" : "—"}
                    </div>
                  </div>
                </div>
                <div style={{ fontSize: "0.75rem", color: "var(--ink-2)", marginTop: "0.5rem" }}>
                  Carbon: {emp.carbon != null ? `${fmtCarbon(emp.carbon)} gCO₂e` : loading ? "…" : "—"}
                </div>
              </div>
            ))
          ) : (
            <div className="state" style={{ gridColumn: "1 / -1", textAlign: "center" }}>
              <div className="title">{loading ? "Loading employees…" : "No employees found"}</div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}