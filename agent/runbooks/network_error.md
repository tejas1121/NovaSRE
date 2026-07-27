# Network Error — High Error Rate / Connection Failures

## What it is
Service is returning 5xx errors or failing to connect
to downstream services.

## Symptoms
- HTTP 500/502/503/504 errors increasing
- "Connection refused" in logs
- Error rate > 5%

## Root Causes
1. Downstream service is down (order-service calling user-service)
2. DNS resolution failure
3. Service port mismatch
4. Network policy blocking traffic
5. Kubernetes service misconfiguration

## Safe Auto-Fix
1. Check if all dependent pods are Running
2. Restart the failing pod (clears any stale connections)

## Human Required
- If multiple services failing → network policy issue
- If DNS failing → CoreDNS issue, needs cluster investigation
- Check Kubernetes service endpoints: kubectl get endpoints

## Investigation Steps
1. Test connectivity: kubectl exec <pod> -- curl <service>:<port>/health
2. Check DNS: kubectl exec <pod> -- nslookup <service>
3. Check endpoints: kubectl get endpoints <service>
