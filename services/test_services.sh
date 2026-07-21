#!/bin/bash
set -e

echo "Testing user-service..."
curl -s http://localhost:5001/health | python3 -m json.tool
curl -s http://localhost:5001/api/users | python3 -m json.tool

echo "Testing order-service..."
curl -s http://localhost:5002/health | python3 -m json.tool
curl -s http://localhost:5002/api/orders | python3 -m json.tool

echo "Testing product-service..."
curl -s http://localhost:5003/health | python3 -m json.tool
curl -s http://localhost:5003/api/products | python3 -m json.tool

echo "Testing metrics endpoints..."
curl -s http://localhost:5001/metrics | head -20
curl -s http://localhost:5002/metrics | head -20
curl -s http://localhost:5003/metrics | head -20

echo "All tests done!"
