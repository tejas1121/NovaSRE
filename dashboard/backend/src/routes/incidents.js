const express = require('express');
const router = express.Router();

const incidents = [
  {
    id: 'INC-1001',
    severity: 'high',
    title: 'Memory pressure detected on order-service',
    summary: 'Prometheus detected sustained memory growth in the order-service pod.',
    status: 'open',
    source: 'Isolation Forest'
  },
  {
    id: 'INC-1000',
    severity: 'medium',
    title: 'Latency spike in product-service',
    summary: 'LSTM forecast indicated a short-term latency anomaly.',
    status: 'mitigated',
    source: 'LSTM'
  }
];

router.get('/', (req, res) => {
  res.json(incidents);
});

router.get('/:id', (req, res) => {
  const incident = incidents.find((item) => item.id === req.params.id);
  if (!incident) {
    return res.status(404).json({ message: 'Incident not found' });
  }
  return res.json(incident);
});

router.post('/', (req, res) => {
  const newIncident = {
    id: `INC-${Date.now()}`,
    ...req.body,
    status: req.body.status || 'open'
  };
  incidents.unshift(newIncident);
  res.status(201).json(newIncident);
});

module.exports = router;
