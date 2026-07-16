let ioInstance;

function setupIncidentSocket(io) {
  ioInstance = io;

  io.on('connection', (socket) => {
    console.log('Dashboard client connected');

    socket.emit('connection_established', {
      message: 'Connected to NovaSRE live incident feed',
      severity: 'info'
    });

    socket.on('disconnect', () => {
      console.log('Dashboard client disconnected');
    });
  });

  return io;
}

function getIncidentIO() {
  return ioInstance;
}

module.exports = {
  setupIncidentSocket,
  getIncidentIO
};

// Socket events emitted: new_incident, incident_updated, deployment_rollback
