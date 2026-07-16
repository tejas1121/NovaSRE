const severityColors = {
  low: 'bg-emerald-600/20 text-emerald-300',
  medium: 'bg-amber-600/20 text-amber-300',
  high: 'bg-rose-600/20 text-rose-300'
};

const statusColors = {
  detected: 'bg-red-600/20 text-red-300',
  diagnosing: 'bg-amber-600/20 text-amber-300',
  resolved: 'bg-emerald-600/20 text-emerald-300',
  escalated: 'bg-violet-600/20 text-violet-300'
};

function formatTimestamp(value) {
  if (!value) return 'just now';
  const then = new Date(value);
  const now = new Date();
  const diffSeconds = Math.max(1, Math.floor((now - then) / 1000));

  if (diffSeconds < 60) return `${diffSeconds}s ago`;
  if (diffSeconds < 3600) return `${Math.floor(diffSeconds / 60)}m ago`;
  if (diffSeconds < 86400) return `${Math.floor(diffSeconds / 3600)}h ago`;
  return `${Math.floor(diffSeconds / 86400)}d ago`;
}

function formatMttr(seconds) {
  if (!seconds || Number.isNaN(seconds)) return '0s';
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}m ${secs}s`;
}

function IncidentCard({ incident, expanded = false }) {
  return (
    <div className="rounded-xl border border-gray-700 bg-gray-800 p-4 shadow-lg shadow-black/20">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-white">{incident.service}</p>
          <div className="mt-1 flex flex-wrap gap-2">
            <span className="rounded-full bg-blue-600/20 px-2.5 py-1 text-xs font-medium text-blue-300">
              {incident.anomaly_type}
            </span>
            <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${statusColors[incident.status] || statusColors.detected}`}>
              {incident.status}
            </span>
            <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${severityColors[incident.severity] || severityColors.medium}`}>
              {incident.severity}
            </span>
          </div>
        </div>
        <span className="text-xs text-gray-400">{formatTimestamp(incident.detected_at)}</span>
      </div>

      <p className="mt-3 text-sm text-gray-300">
        {expanded ? incident.root_cause : `${incident.root_cause?.slice(0, 100) || 'No root cause provided'}${incident.root_cause?.length > 100 ? '...' : ''}`}
      </p>

      <div className="mt-4 grid grid-cols-2 gap-3 text-sm text-gray-400 sm:grid-cols-4">
        <div>
          <p className="text-xs uppercase tracking-wide text-gray-500">Confidence</p>
          <p className="mt-1 font-semibold text-white">{Math.round((incident.confidence || 0) * 100)}%</p>
        </div>
        <div>
          <p className="text-xs uppercase tracking-wide text-gray-500">MTTR</p>
          <p className="mt-1 font-semibold text-white">{formatMttr(incident.mttr_seconds)}</p>
        </div>
        <div>
          <p className="text-xs uppercase tracking-wide text-gray-500">Action</p>
          <p className="mt-1 font-semibold text-white">{incident.action_taken}</p>
        </div>
        <div>
          <p className="text-xs uppercase tracking-wide text-gray-500">Detected</p>
          <p className="mt-1 font-semibold text-white">{new Date(incident.detected_at || Date.now()).toLocaleString()}</p>
        </div>
      </div>

      {expanded && (
        <div className="mt-4 rounded-lg border border-gray-700 bg-gray-900/70 p-3 text-sm text-gray-300">
          <p><span className="font-medium text-white">Root cause:</span> {incident.root_cause}</p>
          <p className="mt-2"><span className="font-medium text-white">Resolved at:</span> {incident.resolved_at ? new Date(incident.resolved_at).toLocaleString() : 'Pending'}</p>
        </div>
      )}
    </div>
  );
}

export default IncidentCard;
