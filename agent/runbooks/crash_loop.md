# CrashLoopBackOff — Pod Repeatedly Crashing

## What it is
The pod starts, crashes immediately, Kubernetes restarts it,
it crashes again. Kubernetes exponentially backs off restarts.

## Symptoms
- Pod status: CrashLoopBackOff
- Restart count rapidly increasing
- Pod never reaches Running state

## Root Causes (most common first)
1. Application startup error (missing env var, bad config)
2. Failed database connection on startup
3. Port already in use
4. Bad Docker image (broken code deployed)
5. Insufficient permissions

## Auto-Fix: DO NOT AUTO-FIX
CrashLoop almost always requires human investigation.
Auto-restarting will not help — it will crash again.

## Required Actions
1. Get pod logs immediately: kubectl logs <pod> --previous
2. Check events: kubectl describe pod <pod>
3. Look for: "Error", "Exception", "Connection refused"
4. If bad deployment: rollback to previous version
5. Fix root cause before restarting

## ESCALATE TO HUMAN — Do not auto-fix
