# NovaSRE Microservices

This directory contains three Flask-based microservices for NovaSRE:
- `user-service`
- `order-service`
- `product-service`

Each service exposes a health endpoint, REST API routes, OpenTelemetry tracing, and Prometheus metrics.

## Run locally with Docker Compose

From the `services/` directory:

```bash
docker-compose up --build
```

This command builds and starts all three services on:
- http://localhost:5001 for `user-service`
- http://localhost:5002 for `order-service`
- http://localhost:5003 for `product-service`

## Test locally

With the services running, execute:

```bash
bash test_services.sh
```

## Build and push to ECR

Replace `<AWS_ACCOUNT_ID>` with your AWS account ID.

```bash
aws ecr get-login-password --region ap-south-1 | docker login --username AWS --password-stdin <AWS_ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com

docker build -t novasre/user-service ./user-service
docker tag novasre/user-service:latest <AWS_ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/novasre/user-service:latest
docker push <AWS_ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/novasre/user-service:latest

docker build -t novasre/order-service ./order-service
docker tag novasre/order-service:latest <AWS_ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/novasre/order-service:latest
docker push <AWS_ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/novasre/order-service:latest

docker build -t novasre/product-service ./product-service
docker tag novasre/product-service:latest <AWS_ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/novasre/product-service:latest
docker push <AWS_ACCOUNT_ID>.dkr.ecr.ap-south-1.amazonaws.com/novasre/product-service:latest
```

## Metrics endpoints

- `user-service`:    http://localhost:5001/metrics
- `order-service`:   http://localhost:5002/metrics
- `product-service`: http://localhost:5003/metrics

## Simulate endpoints

Each service offers simulation endpoints for testing resilience and observability:

- `/simulate/error` - randomly returns a 500 error 20% of the time.
- `/simulate/slow` - sleeps for 2-5 seconds before returning.
- `/simulate/memory` - allocates a large in-memory list (user-service and product-service).
- `/simulate/cascade` - order-service only; calls `user-service` `/simulate/error` to demonstrate cascading failure.
