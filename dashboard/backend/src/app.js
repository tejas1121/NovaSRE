const express = require('express');
const http = require('http');
const cors = require('cors');
const { Server } = require('socket.io');

const incidentsRouter = require('./routes/incidents');
const deploymentsRouter = require('./routes/deployments');
const metricsRouter = require('./routes/metrics');
const { registerSocketHandlers } = require('./sockets/incidentSocket');

const app = express();
const server = http.createServer(app);
const io = new Server(server, {
  cors: {
    origin: '*',
    methods: ['GET', 'POST']
  }
});

app.use(cors());
app.use(express.json());

app.get('/health', (req, res) => res.json({ status: 'ok', service: 'novasre-backend' }));
app.use('/api/incidents', incidentsRouter);
app.use('/api/deployments', deploymentsRouter);
app.use('/api/metrics', metricsRouter);

registerSocketHandlers(io);

const port = process.env.PORT || 5000;
server.listen(port, () => {
  console.log(`NovaSRE backend listening on port ${port}`);
});
