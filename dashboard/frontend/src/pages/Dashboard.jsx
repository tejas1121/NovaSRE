import { useEffect, useMemo, useState } from 'react';
import api from '../api/axios';
import LiveFeed from '../components/LiveFeed';

function Dashboard() {
  const [summary, setSummary] = useState({ total: 0, resolved: 0, escalated: 0, avg_mttr_seconds: 0, auto_resolved_percent: 0 });
  const [activeAlerts, setActiveAlerts] = useState(0);

  useEffect(() => {
    const loadSummary = async () => {
      try {
        const [statsResponse, incidentsResponse] = await Promise.all([
          api.get('/incidents/stats/summary'),
          api.get('/incidents')
        ]);
        const incidents = incidentsResponse.data || [];
        const active = incidents.filter((incident) => incident.status === 'detected' || incident.status === 'diagnosing').length;
        setSummary(statsResponse.data);
        setActiveAlerts(active);
      } catch (error) {
        console.error('Failed to load dashboard summary:', error);
      }
    };

    loadSummary();
  }, []);

  const statCards = useMemo(() => [
    { label: 'Total Incidents', value: summary.total },
    { label: 'Auto-Resolved %', value: `${summary.auto_resolved_percent}%` },
    { label: 'Avg MTTR', value: `${Math.floor(summary.avg_mttr_seconds / 60)}m ${summary.avg_mttr_seconds % 60}s` },
    { label: 'Active Alerts', value: activeAlerts }
  ], [summary, activeAlerts]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold text-white">NovaSRE — Live Incident Feed</h1>
        <p className="mt-1 text-sm text-gray-400">Autonomous cloud observability and self-healing platform</p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {statCards.map((card) => (
          <div key={card.label} className="rounded-xl border border-gray-700 bg-gray-800 p-4 shadow-lg shadow-black/20">
            <p className="text-sm text-gray-400">{card.label}</p>
            <p className="mt-3 text-3xl font-semibold text-white">{card.value}</p>
          </div>
        ))}
      </div>

      <LiveFeed />
    </div>
  );
}

export default Dashboard;
