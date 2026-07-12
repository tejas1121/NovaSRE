const express = require('express');
const router = express.Router();

router.get('/', (req, res) => {
  res.json({
    cpu: [45, 52, 63, 58, 72],
    memory: [61, 68, 77, 71, 85],
    latency: [120, 180, 240, 195, 260],
    anomalyScore: 0.87
  });
});

module.exports = router;
