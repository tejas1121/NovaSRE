import React, { useEffect, useState } from 'react';
import { LineChart, Line, CartesianGrid, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';

const API_BASE = 'http://localhost:5000/api';

function App() {
  const [incidents, setIncidents] = useState([]);
  const [metrics, setMetrics] = useState(null);

  useEffect(() => {
    fetch(`${API_BASE}/incidents`)
      .then((res) => res.json())
      .then((data) => setIncidents(data));

    fetch(`${API_BASE}/metrics`)
      .then((res) => res.json())
      .then((data) => setMetrics(data));
  }, []);

  const chartData = metrics
    ? [
        { name: 'T1', cpu: metrics.cpu[0], memory: metrics.memory[0], latency: metrics.latency[0] },
        { name: 'T2', cpu: metrics.cpu[1], memory: metrics.memory[1], latency: metrics.latency[1] },
        { name: 'T3', cpu: metrics.cpu[2], memory: metrics.memory[2], latency: metrics.latency[2] },
        { name: 'T4', cpu: metrics.cpu[3], memory: metrics.memory[3], latency: metrics.latency[3] },
        { name: 'T5', cpu: metrics.cpu[4], memory: metrics.memory[4], latency: metrics.latency[4] }
      ]
    : [];

  return (
    <div style={{ fontFamily: 'Arial, sans-serif', padding: 24, background: '#f5f7fb', minHeight: '100vh' }}>
      <h1 style={{ marginBottom: 8 }}>NovaSRE Dashboard</h1>
      <p style={{ marginTop: 0, color: '#556' }}>Autonomous cloud observability and self-healing platform</p>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 16, marginBottom: 24 }}>
        <div style={{ background: 'white', padding: 16, borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.05)' }}>
          <strong>Open incidents</strong>
          <div style={{ fontSize: 28, marginTop: 8 }}>{incidents.filter((i) => i.status === 'open').length}</div>
        </div>
        <div style={{ background: 'white', padding: 16, borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.05)' }}>
          <strong>Model anomaly score</strong>
          <div style={{ fontSize: 28, marginTop: 8 }}>{metrics ? metrics.anomalyScore : '—'}</div>
        </div>
        <div style={{ background: 'white', padding: 16, borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.05)' }}>
          <strong>Live feed</strong>
          <div style={{ fontSize: 28, marginTop: 8 }}>Active</div>
        </div>
      </div>

      <div style={{ background: 'white', padding: 16, borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.05)', marginBottom: 24 }}>
        <h3>Telemetry trend</h3>
        <ResponsiveContainer width="100%" height={250}>
          <LineChart data={chartData}>
            <CartesianGrid stroke="#eee" />
            <XAxis dataKey="name" />
            <YAxis />
            <Tooltip />
            <Line type="monotone" dataKey="cpu" stroke="#4f46e5" />
            <Line type="monotone" dataKey="memory" stroke="#0f766e" />
            <Line type="monotone" dataKey="latency" stroke="#dc2626" />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div style={{ background: 'white', padding: 16, borderRadius: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.05)' }}>
        <h3>Recent incidents</h3>
        <ul>
          {incidents.map((incident) => (
            <li key={incident.id} style={{ marginBottom: 10 }}>
              <strong>{incident.title}</strong> — {incident.severity} ({incident.status})
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

export default App;
