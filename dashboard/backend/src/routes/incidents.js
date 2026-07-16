const express = require('express');
const mongoose = require('mongoose');
const router = express.Router();

const Incident = require('../models/Incident');
const { getIncidentIO } = require('../sockets/incidentSocket');

const fallbackIncidents = [];

async function listIncidents() {
  if (mongoose.connection.readyState === 1) {
    return Incident.find().sort({ detected_at: -1 }).limit(50);
  }

  return [...fallbackIncidents]
    .sort((a, b) => new Date(b.detected_at) - new Date(a.detected_at))
    .slice(0, 50);
}

async function findIncidentById(id) {
  if (mongoose.connection.readyState === 1) {
    return Incident.findById(id);
  }

  return fallbackIncidents.find((item) => item._id === id);
}

async function createIncident(payload) {
  const incidentPayload = {
    service: payload.service,
    anomaly_type: payload.anomaly_type,
    root_cause: payload.root_cause,
    action_taken: payload.action_taken,
    status: payload.status || 'detected',
    mttr_seconds: payload.mttr_seconds || 0,
    confidence: payload.confidence || 0,
    severity: payload.severity || 'medium',
    detected_at: payload.detected_at ? new Date(payload.detected_at) : new Date(),
    resolved_at: payload.resolved_at ? new Date(payload.resolved_at) : undefined
  };

  if (mongoose.connection.readyState === 1) {
    return Incident.create(incidentPayload);
  }

  const incident = {
    _id: `${Date.now()}`,
    ...incidentPayload
  };
  fallbackIncidents.unshift(incident);
  return incident;
}

router.get('/', async (req, res) => {
  try {
    const incidents = await listIncidents();
    res.json(incidents);
  } catch (error) {
    res.status(500).json({ message: 'Failed to fetch incidents', error: error.message });
  }
});

router.get('/:id', async (req, res) => {
  try {
    const incident = await findIncidentById(req.params.id);
    if (!incident) {
      return res.status(404).json({ message: 'Incident not found' });
    }
    return res.json(incident);
  } catch (error) {
    return res.status(500).json({ message: 'Failed to fetch incident', error: error.message });
  }
});

router.post('/', async (req, res) => {
  try {
    const incident = await createIncident(req.body);
    const io = getIncidentIO();
    if (io) {
      io.emit('new_incident', incident);
    }
    return res.status(201).json(incident);
  } catch (error) {
    return res.status(400).json({ message: 'Failed to create incident', error: error.message });
  }
});

router.patch('/:id', async (req, res) => {
  try {
    const incident = await findIncidentById(req.params.id);
    if (!incident) {
      return res.status(404).json({ message: 'Incident not found' });
    }

    const nextStatus = req.body.status;
    const allowedTransitions = {
      detected: ['diagnosing', 'resolved'],
      diagnosing: ['resolved'],
      resolved: [],
      escalated: []
    };

    if (!nextStatus || !allowedTransitions[incident.status]?.includes(nextStatus)) {
      return res.status(400).json({ message: 'Invalid incident status transition' });
    }

    incident.status = nextStatus;
    if (nextStatus === 'resolved') {
      incident.resolved_at = incident.resolved_at || new Date();
    }

    if (mongoose.connection.readyState === 1) {
      const updatedIncident = await incident.save();
      const io = getIncidentIO();
      if (io) {
        io.emit('incident_updated', updatedIncident);
      }
      return res.json(updatedIncident);
    }

    const io = getIncidentIO();
    if (io) {
      io.emit('incident_updated', incident);
    }
    return res.json(incident);
  } catch (error) {
    return res.status(500).json({ message: 'Failed to update incident', error: error.message });
  }
});

router.get('/stats/summary', async (req, res) => {
  try {
    const incidents = await listIncidents();
    const total = incidents.length;
    const resolved = incidents.filter((incident) => incident.status === 'resolved').length;
    const escalated = incidents.filter((incident) => incident.status === 'escalated').length;
    const avgMttr = incidents.filter((incident) => incident.status === 'resolved' && typeof incident.mttr_seconds === 'number')
      .reduce((sum, incident) => sum + incident.mttr_seconds, 0) / (resolved || 1);

    res.json({
      total,
      resolved,
      escalated,
      avg_mttr_seconds: Math.round(avgMttr),
      auto_resolved_percent: total ? Number(((resolved / total) * 100).toFixed(1)) : 0
    });
  } catch (error) {
    res.status(500).json({ message: 'Failed to calculate incident summary', error: error.message });
  }
});

module.exports = router;
