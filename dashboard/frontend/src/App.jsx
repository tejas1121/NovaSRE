import { NavLink, Route, Routes } from 'react-router-dom';
import Dashboard from './pages/Dashboard';
import Incidents from './pages/Incidents';
import Models from './pages/Models';
import Deployments from './pages/Deployments';
import GrafanaEmbed from './components/GrafanaEmbed';

const navItems = [
  { to: '/', label: 'Dashboard', icon: '🏠' },
  { to: '/incidents', label: 'Incidents', icon: '🚨' },
  { to: '/models', label: 'Models', icon: '🤖' },
  { to: '/deployments', label: 'Deployments', icon: '🚀' }
];

function App() {
  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      <div className="flex min-h-screen flex-col lg:flex-row">
        <aside className="w-full bg-gray-900 p-6 lg:w-72 lg:min-h-screen">
          <div className="mb-8">
            <h1 className="text-2xl font-semibold text-white">NovaSRE</h1>
            <p className="mt-1 text-sm text-gray-400">Autonomous observability</p>
          </div>

          <nav className="space-y-2">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) => `flex items-center gap-3 rounded-lg px-4 py-3 text-sm font-medium transition ${isActive ? 'bg-blue-600 text-white' : 'text-gray-300 hover:bg-gray-800 hover:text-white'}`}
              >
                <span>{item.icon}</span>
                <span>{item.label}</span>
              </NavLink>
            ))}
          </nav>

          <div className="mt-8 rounded-xl border border-gray-700 bg-gray-800 p-4">
            <p className="text-sm text-gray-400">Observability layer</p>
            <p className="mt-2 text-lg font-semibold text-white">Realtime agent insights</p>
          </div>
        </aside>

        <main className="flex-1 bg-gray-950 p-6">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/incidents" element={<Incidents />} />
            <Route path="/models" element={<Models />} />
            <Route path="/deployments" element={<Deployments />} />
          </Routes>

          <div className="mt-8">
            <GrafanaEmbed />
          </div>
        </main>
      </div>
    </div>
  );
}

export default App;
