# High CPU — CPU Usage Above 80%

## What it is
Container CPU usage is consistently above 80% of its limit.
May cause throttling, slow responses, or cascading failures.

## Symptoms
- CPU usage > 80% sustained for 3+ minutes
- Response latency increasing
- Request timeouts appearing in logs

## Root Causes
1. Traffic spike — more requests than normal
2. Inefficient code / infinite loop
3. CPU limit set too low
4. Background job consuming CPU

## Safe Auto-Fix
1. Scale out: increase replicas to 3 (distributes CPU load)
2. This is always safe — just costs more compute

## Human Required
- If CPU stays high after scaling → CPU limit may need increase
- If caused by a specific endpoint → code optimization needed
- Check Grafana for which endpoint is causing the spike

## Prevention
- Set HPA: scale when CPU > 70%
- Profile hot code paths
- Add caching for expensive operations
