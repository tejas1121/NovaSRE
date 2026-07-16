const express = require('express');
const mongoose = require('mongoose');
const router = express.Router();

const Deployment = require('../models/Deployment');
const { getIncidentIO } = require('../sockets/incidentSocket');

const fallbackDeployments = [
  {
    _id: 'deploy-003',
    service: 'product-service',
    version: 'a81d4f2',
    deployed_by: 'ArgoCD',
    status: 'success',
    deployed_at: new Date(),
    git_commit: 'a81d4f2',
    rollback: false
  },
  {
    _id: 'deploy-002',
    service: 'order-service',
    version: 'b9c2211',
    deployed_by: 'ArgoCD',
    status: 'success',
    deployed_at: new Date(Date.now() - 86400000),
    git_commit: 'b9c2211',
    rollback: false
  }
];

async function listDeployments() {
  if (mongoose.connection.readyState === 1) {
    return Deployment.find().sort({ deployed_at: -1 }).limit(20);
  }

  return [...fallbackDeployments]
    .sort((a, b) => new Date(b.deployed_at) - new Date(a.deployed_at))
    .slice(0, 20);
}

router.get('/', async (req, res) => {
  try {
    const deployments = await listDeployments();
    res.json(deployments);
  } catch (error) {
    res.status(500).json({ message: 'Failed to fetch deployments', error: error.message });
  }
});

router.post('/', async (req, res) => {
  try {
    const payload = {
      service: req.body.service,
      version: req.body.version,
      deployed_by: req.body.deployed_by || 'ArgoCD',
      status: req.body.status || 'success',
      deployed_at: req.body.deployed_at ? new Date(req.body.deployed_at) : new Date(),
      git_commit: req.body.git_commit,
      rollback: req.body.rollback || false
    };

    if (mongoose.connection.readyState === 1) {
      const deployment = await Deployment.create(payload);
      return res.status(201).json(deployment);
    }

    const deployment = {
      _id: `deploy-${Date.now()}`,
      ...payload
    };
    fallbackDeployments.unshift(deployment);
    return res.status(201).json(deployment);
  } catch (error) {
    return res.status(400).json({ message: 'Failed to create deployment', error: error.message });
  }
});

router.post('/:id/rollback', async (req, res) => {
  try {
    if (mongoose.connection.readyState === 1) {
      const deployment = await Deployment.findById(req.params.id);
      if (!deployment) {
        return res.status(404).json({ message: 'Deployment not found' });
      }
      deployment.rollback = true;
      deployment.status = 'failed';
      await deployment.save();
      const io = getIncidentIO();
      if (io) {
        io.emit('deployment_rollback', deployment);
      }
      return res.json(deployment);
    }

    const deployment = fallbackDeployments.find((item) => item._id === req.params.id);
    if (!deployment) {
      return res.status(404).json({ message: 'Deployment not found' });
    }
    deployment.rollback = true;
    deployment.status = 'failed';
    const io = getIncidentIO();
    if (io) {
      io.emit('deployment_rollback', deployment);
    }
    return res.json(deployment);
  } catch (error) {
    return res.status(500).json({ message: 'Failed to rollback deployment', error: error.message });
  }
});

module.exports = router;
