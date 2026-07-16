const express = require('express');
const router = express.Router();

router.get('/summary', (req, res) => {
  // Placeholder route for Phase 2, where this will query the Prometheus API directly.
  res.json({
    cpu_avg: 45,
    memory_avg: 62,
    request_rate: 1240,
    error_rate: 0.8
  });
});

module.exports = router;
