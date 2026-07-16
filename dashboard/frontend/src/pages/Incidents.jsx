import { useEffect, useMemo, useState } from 'react';
import api from '../api/axios';
import IncidentCard from '../components/IncidentCard';

function Incidents() {
  const [incidents, setIncidents] = useState([]);
  const [query, setQuery] = useState('');
  const [sortBy, setSortBy] = useState('newest');
  const [expandedId, setExpandedId] = useState(null);

  useEffect(() => {
    api.get('/incidents')
      .then((response) => setIncidents(response.data))
      .catch((error) => console.error('Failed to load incidents:', error));
  }, []);

  const filteredIncidents = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    const filtered = incidents.filter((incident) => {
      if (!normalizedQuery) return true;
      return `${incident.service} ${incident.anomaly_type}`.toLowerCase().includes(normalizedQuery);
    });

    const sorted = [...filtered].sort((a, b) => {
      if (sortBy === 'oldest') return new Date(a.detected_at) - new Date(b.detected_at);
      if (sortBy === 'severity') {
        const severityRank = { low: 0, medium: 1, high: 2 };
        return severityRank[b.severity] - severityRank[a.severity];
      }
      return new Date(b.detected_at) - new Date(a.detected_at);
    });

    return sorted;
  }, [incidents, query, sortBy]);

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-white">Incident History</h1>
          <p className="text-sm text-gray-400">Review autonomous diagnostics and response outcomes</p>
        </div>
        <div className="text-sm text-gray-400">Showing {filteredIncidents.length} incidents</div>
      </div>

      <div className="flex flex-col gap-3 md:flex-row">
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search by service or anomaly"
          className="flex-1 rounded-lg border border-gray-700 bg-gray-800 px-3 py-2 text-sm text-white outline-none focus:border-blue-500"
        />
        <select
          value={sortBy}
          onChange={(event) => setSortBy(event.target.value)}
          className="rounded-lg border border-gray-700 bg-gray-800 px-3 py-2 text-sm text-white outline-none focus:border-blue-500"
        >
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
          <option value="severity">By severity</option>
        </select>
      </div>

      <div className="space-y-3">
        {filteredIncidents.map((incident) => (
          <button
            key={incident._id || incident.id}
            type="button"
            onClick={() => setExpandedId((current) => (current === (incident._id || incident.id) ? null : (incident._id || incident.id)))}
            className="w-full text-left"
          >
            <IncidentCard incident={incident} expanded={expandedId === (incident._id || incident.id)} />
          </button>
        ))}
      </div>
    </div>
  );
}

export default Incidents;
