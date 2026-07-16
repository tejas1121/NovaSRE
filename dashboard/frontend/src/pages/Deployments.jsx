import { useEffect, useState } from 'react';
import api from '../api/axios';

function Deployments() {
  const [deployments, setDeployments] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    api.get('/deployments')
      .then((response) => setDeployments(response.data))
      .catch((err) => {
        console.error('Failed to load deployments:', err);
        setError('Unable to load deployments right now.');
      });
  }, []);

  const handleRollback = async (deploymentId) => {
    const confirmed = window.confirm('Are you sure you want to rollback this deployment?');
    if (!confirmed) return;

    try {
      await api.post(`/deployments/${deploymentId}/rollback`);
      setDeployments((current) => current.map((deployment) => (deployment._id === deploymentId ? { ...deployment, rollback: true, status: 'failed' } : deployment)));
      window.alert('Rollback requested successfully.');
    } catch (err) {
      console.error('Rollback failed:', err);
      window.alert('Rollback failed. Please try again.');
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold text-white">Deployments</h1>
        <p className="text-sm text-gray-400">ArgoCD release history and rollback controls</p>
      </div>

      {error ? <p className="text-sm text-rose-300">{error}</p> : null}

      {deployments.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-700 bg-gray-800 p-6 text-sm text-gray-400">
          No deployments yet — will populate when ArgoCD is connected
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-gray-700 bg-gray-800">
          <table className="min-w-full divide-y divide-gray-700 text-left text-sm text-gray-300">
            <thead className="bg-gray-900/70">
              <tr>
                <th className="px-4 py-3 font-medium text-white">Service</th>
                <th className="px-4 py-3 font-medium text-white">Version</th>
                <th className="px-4 py-3 font-medium text-white">Deployed By</th>
                <th className="px-4 py-3 font-medium text-white">Status</th>
                <th className="px-4 py-3 font-medium text-white">Time</th>
                <th className="px-4 py-3 font-medium text-white">Rollback</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-700">
              {deployments.map((deployment) => (
                <tr key={deployment._id || deployment.id}>
                  <td className="px-4 py-3">{deployment.service}</td>
                  <td className="px-4 py-3">{deployment.version}</td>
                  <td className="px-4 py-3">{deployment.deployed_by}</td>
                  <td className="px-4 py-3">
                    <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${deployment.status === 'failed' ? 'bg-rose-600/20 text-rose-300' : 'bg-emerald-600/20 text-emerald-300'}`}>
                      {deployment.status}
                    </span>
                  </td>
                  <td className="px-4 py-3">{new Date(deployment.deployed_at || Date.now()).toLocaleString()}</td>
                  <td className="px-4 py-3">
                    <button
                      type="button"
                      onClick={() => handleRollback(deployment._id || deployment.id)}
                      className="rounded-lg bg-amber-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-amber-500"
                    >
                      Rollback
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default Deployments;
