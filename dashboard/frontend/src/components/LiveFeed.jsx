import { useEffect, useMemo, useState } from 'react';
import { io } from 'socket.io-client';
import api from '../api/axios';
import IncidentCard from './IncidentCard';

const socketUrl = import.meta.env.VITE_SOCKET_URL || 'http://localhost:5001';

function LiveFeed() {
  const [incidents, setIncidents] = useState([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const socket = io(socketUrl, { transports: ['websocket'] });

    socket.on('connect', () => setConnected(true));
    socket.on('disconnect', () => setConnected(false));
    socket.on('new_incident', (incident) => {
      setIncidents((current) => [incident, ...current].slice(0, 20));
    });

    api.get('/incidents')
      .then((response) => setIncidents(response.data.slice(0, 20)))
      .catch((error) => console.error('Failed to load incidents:', error));

    return () => socket.disconnect();
  }, []);

  const displayedIncidents = useMemo(() => incidents.slice(0, 20), [incidents]);

  return (
    <div className="rounded-xl border border-gray-700 bg-gray-900/70 p-4">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">Live Incident Feed</h2>
          <p className="text-sm text-gray-400">Incoming incident alerts from the autonomous agent</p>
        </div>
        <div className="flex items-center gap-2 rounded-full bg-gray-800 px-3 py-1 text-sm text-gray-300">
          <span className={`h-2.5 w-2.5 rounded-full ${connected ? 'bg-emerald-500 animate-pulse' : 'bg-rose-500'}`} />
          <span>{connected ? 'Live' : 'Offline'}</span>
        </div>
      </div>

      <div className="space-y-3">
        {displayedIncidents.length === 0 ? (
          <p className="rounded-lg border border-dashed border-gray-700 p-4 text-sm text-gray-400">No incidents yet. The agent will publish updates as they occur.</p>
        ) : (
          displayedIncidents.map((incident) => <IncidentCard key={incident._id || incident.id} incident={incident} />)
        )}
      </div>
    </div>
  );
}

export default LiveFeed;
