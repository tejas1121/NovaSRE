const express = require('express');
const http = require('http');
const cors = require('cors');
const mongoose = require('mongoose');
const dotenv = require('dotenv');
const { Server } = require('socket.io');

dotenv.config();

const incidentsRouter = require('./routes/incidents');
const deploymentsRouter = require('./routes/deployments');
const metricsRouter = require('./routes/metrics');
const { setupIncidentSocket } = require('./sockets/incidentSocket');

const app = express();
const server = http.createServer(app);
const io = new Server(server, {
  cors: {
    origin: ['http://localhost:5173', 'http://127.0.0.1:5173'],
    methods: ['GET', 'POST', 'PATCH', 'PUT', 'DELETE']
  }
});

app.use(cors({
  origin: ['http://localhost:5173', 'http://127.0.0.1:5173'],
  credentials: true
}));
app.use(express.json());

app.get('/health', (req, res) => res.json({ status: 'ok', service: 'novasre-backend' }));
app.use('/api/incidents', incidentsRouter);
app.use('/api/deployments', deploymentsRouter);
app.use('/api/metrics', metricsRouter);

setupIncidentSocket(io);

const port = Number(process.env.PORT || 5000);
const mongoUri = process.env.MONGO_URI || 'mongodb://127.0.0.1:27017/novasre';
let fallbackUsed = false;

mongoose.connect(mongoUri, { serverSelectionTimeoutMS: 5000 })
  .then(() => {
    console.log('MongoDB connected');
  })
  .catch((error) => {
    console.error('MongoDB connection failed:', error.message);
  });

server.on('error', (error) => {
  if (error.code === 'EADDRINUSE' && !fallbackUsed) {
    fallbackUsed = true;
    const fallbackPort = port + 1;
    console.warn(`Port ${port} is busy; trying ${fallbackPort} instead.`);
    server.listen(fallbackPort, () => {
      console.log(`NovaSRE Backend running on port ${fallbackPort}`);
    });
  } else {
    throw error;
  }
});

server.listen(port, () => {
  console.log(`NovaSRE Backend running on port ${port}`);
});

// To test the full flow manually:
// 1. Start backend: cd dashboard/backend && npm run dev
// 2. Start frontend: cd dashboard/frontend && npm run dev
// 3. Open browser: http://localhost:5173
// 4. Open Postman, send POST to http://localhost:5000/api/incidents with the incident JSON above
// 5. Watch the incident appear live on the dashboard without refreshing
