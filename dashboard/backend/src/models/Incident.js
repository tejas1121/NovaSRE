const mongoose = require('mongoose');

const incidentSchema = new mongoose.Schema({
  service: {
    type: String,
    required: true
  },
  anomaly_type: {
    type: String,
    required: true
  },
  root_cause: {
    type: String,
    required: true
  },
  action_taken: {
    type: String,
    required: true
  },
  status: {
    type: String,
    enum: ['detected', 'diagnosing', 'resolved', 'escalated'],
    default: 'detected'
  },
  mttr_seconds: {
    type: Number,
    default: 0
  },
  confidence: {
    type: Number,
    default: 0
  },
  severity: {
    type: String,
    enum: ['low', 'medium', 'high'],
    default: 'medium'
  },
  detected_at: {
    type: Date,
    default: Date.now
  },
  resolved_at: {
    type: Date
  }
}, {
  timestamps: true
});

module.exports = mongoose.model('Incident', incidentSchema);
