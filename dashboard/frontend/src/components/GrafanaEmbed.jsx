function GrafanaEmbed() {
  return (
    <div className="rounded-xl border border-gray-700 bg-gray-800 p-6 text-center text-gray-400">
      <p className="text-lg font-semibold text-white">Grafana metrics will appear here once Prometheus is connected in Phase 2</p>
      <p className="mt-2 text-sm">The panel will be wired with an iframe such as:</p>
      <code className="mt-3 block rounded bg-gray-900 p-3 text-xs text-gray-300">
        // &lt;iframe src="http://grafana-service/d/kubernetes/kubernetes-cluster" width="100%" height="400px" /&gt;
      </code>
    </div>
  );
}

export default GrafanaEmbed;
