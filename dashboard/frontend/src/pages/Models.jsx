import { BarChart, Bar, CartesianGrid, Tooltip, XAxis, YAxis, ResponsiveContainer } from 'recharts';

const modelCards = [
  { name: 'Isolation Forest', accuracy: 87, status: 'Active', color: 'text-emerald-300' },
  { name: 'LSTM', accuracy: 84, status: 'Active', color: 'text-emerald-300' }
];

const chartData = [
  { name: 'Isolation Forest', accuracy: 87 },
  { name: 'LSTM', accuracy: 84 }
];

function Models() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Model Performance</h1>
        <p className="text-sm text-gray-400">Monitoring the anomaly detection models behind NovaSRE</p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {modelCards.map((model) => (
          <div key={model.name} className="rounded-xl border border-gray-700 bg-gray-800 p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-white">{model.name}</h2>
              <span className={`rounded-full bg-emerald-600/20 px-2.5 py-1 text-sm ${model.color}`}>{model.status}</span>
            </div>
            <p className="mt-4 text-3xl font-semibold text-white">{model.accuracy}%</p>
            <p className="mt-2 text-sm text-gray-400">Accuracy</p>
          </div>
        ))}
        <div className="rounded-xl border border-gray-700 bg-gray-800 p-4">
          <h2 className="text-lg font-semibold text-white">Drift Status</h2>
          <p className="mt-4 text-3xl font-semibold text-emerald-300">Stable</p>
          <p className="mt-2 text-sm text-gray-400">Last checked: 2026-07-16 08:00 UTC</p>
        </div>
      </div>

      <div className="rounded-xl border border-gray-700 bg-gray-800 p-4">
        <p className="text-sm text-gray-400">TODO Phase 2: fetch from http://ml-api-service/metrics</p>
        <div className="mt-4 h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid stroke="#374151" strokeDasharray="3 3" />
              <XAxis dataKey="name" stroke="#9ca3af" />
              <YAxis stroke="#9ca3af" />
              <Tooltip />
              <Bar dataKey="accuracy" fill="#38bdf8" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}

export default Models;
