function registerSocketHandlers(io) {
  io.on('connection', (socket) => {
    socket.emit('incident-feed', {
      id: 'INFO-0001',
      message: 'Connected to NovaSRE live incident feed',
      severity: 'info'
    });

    socket.on('subscribe', (channel) => {
      if (channel === 'incidents') {
        socket.join('incidents');
      }
    });
  });
}

module.exports = { registerSocketHandlers };
