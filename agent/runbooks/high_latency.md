# High Latency — Response Time Above 1000ms

## What it is
Service response times are abnormally slow.
Requests are taking more than 1 second to complete.

## Symptoms
- p99 latency > 1000ms
- Users experiencing slow page loads
- Timeout errors in downstream services

## Root Causes
1. Downstream service slow (database, external API)
2. High CPU causing request queuing
3. Memory pressure causing GC pauses
4. Network issues between pods
5. Inefficient database queries

## Safe Auto-Fix
1. Scale out the service (reduces per-pod load)
2. Check if upstream services are healthy

## Human Required
- If latency is in database queries → query optimization needed
- If all services are slow simultaneously → network issue
- Check Grafana latency breakdown by endpoint

## Investigation Steps
1. Check if CPU is also high (correlated spike)
2. Check database connection pool exhaustion
3. Look for lock contention in logs
