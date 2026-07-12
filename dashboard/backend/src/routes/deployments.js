const express = require('express');
const router = express.Router();

const deployments = [
  { id: 'deploy-003', service: 'product-service', revision: 'a81d4f2', status: 'Healthy', synced: true },
  { id: 'deploy-002', service: 'order-service', revision: 'b9c2211', status: 'Healthy', synced: true },
  { id: 'deploy-001', service: 'user-service', revision: '4d1af08', status: 'Progressing', synced: false }
];

router.get('/', (req, res) => {
  res.json(deployments);
});

module.exports = router;
