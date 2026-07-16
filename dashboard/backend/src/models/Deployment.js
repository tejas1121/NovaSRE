const mongoose = require('mongoose');

const deploymentSchema = new mongoose.Schema({
  service: {
    type: String,
    required: true
  },
  version: {
    type: String,
    required: true
  },
  deployed_by: {
    type: String,
    default: 'ArgoCD'
  },
  status: {
    type: String,
    enum: ['success', 'failed', 'in-progress'],
    default: 'success'
  },
  deployed_at: {
    type: Date,
    default: Date.now
  },
  git_commit: {
    type: String
  },
  rollback: {
    type: Boolean,
    default: false
  }
}, {
  timestamps: true
});

module.exports = mongoose.model('Deployment', deploymentSchema);
