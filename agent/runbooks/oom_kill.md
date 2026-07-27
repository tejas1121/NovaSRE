# OOMKill — Out of Memory Killed

## What it is
Kubernetes killed the container because it exceeded its memory limit.
Exit code 137. The kernel OOM killer terminated the process.

## Symptoms
- Pod status shows OOMKilled
- Container exit code: 137
- Memory usage hits 100% of limit right before kill
- "OOMKilling" event in kubectl describe pod

## Root Causes (most common first)
1. Memory leak in application code
2. Memory limit set too low for current workload
3. Sudden traffic spike causing high memory demand
4. Large in-memory data processing (e.g. loading big files)

## Safe Auto-Fix
1. Restart the pod — clears memory leak temporarily
2. Scale up to 2+ replicas — distributes load

## Human Required
- If OOMKill repeats within 10 minutes → increase memory limit in deployment.yaml
- If happens daily → fix memory leak in application code

## Prevention
- Set proper memory requests and limits
- Add /metrics memory monitoring
- Set HPA on memory utilization
