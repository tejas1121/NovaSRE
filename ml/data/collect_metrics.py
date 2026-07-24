import os
import random
import json
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from pathlib import Path

try:
    from prometheus_api_client import PrometheusConnect
except ImportError:
    PrometheusConnect = None


def collect_metrics(prometheus_url: str = "http://localhost:9090", days: int = 30):
    """
    Collect metrics from Prometheus or generate synthetic data if Prometheus is unreachable.
    
    Args:
        prometheus_url: URL of Prometheus HTTP API
        days: Number of days of historical data to collect
    
    Returns:
        DataFrame with columns: timestamp, pod, metric_type, value, is_anomaly
    """
    
    output_dir = Path(__file__).parent / "sample_data"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"metrics_{timestamp}.csv"
    
    # Try to connect to Prometheus
    if PrometheusConnect is not None:
        try:
            prom = PrometheusConnect(url=prometheus_url, disable_ssl=True)
            # Test connection
            prom.query("up")
            print(f"Connected to Prometheus at {prometheus_url}")
            df = _query_prometheus(prom, days)
            df.to_csv(output_file, index=False)
            print(f"Collected {len(df)} rows of metric data from Prometheus")
            return df
        except Exception as e:
            print(f"Prometheus unreachable ({e}). Generating synthetic data instead...")
    
    # Generate synthetic data
    df = _generate_synthetic_data(days)
    df.to_csv(output_file, index=False)
    print(f"Collected {len(df)} rows of metric data (synthetic)")
    return df


def _query_prometheus(prom, days: int) -> pd.DataFrame:
    """Query metrics from Prometheus."""
    rows = []
    now = datetime.now()
    start_time = int((now - timedelta(days=days)).timestamp())
    end_time = int(now.timestamp())
    
    # Query container CPU usage
    try:
        result = prom.custom_query_range(
            query='container_cpu_usage_seconds_total',
            start_time=start_time,
            end_time=end_time,
            step="1h"
        )
        for series in result:
            pod = series.get('metric', {}).get('pod', 'unknown')
            for timestamp, value in series.get('values', []):
                rows.append({
                    'timestamp': datetime.fromtimestamp(int(timestamp)),
                    'pod': pod,
                    'metric_type': 'cpu_usage',
                    'value': float(value),
                    'is_anomaly': 0
                })
    except Exception as e:
        print(f"Failed to query CPU metrics: {e}")
    
    # Query container memory
    try:
        result = prom.custom_query_range(
            query='container_memory_working_set_bytes',
            start_time=start_time,
            end_time=end_time,
            step="1h"
        )
        for series in result:
            pod = series.get('metric', {}).get('pod', 'unknown')
            for timestamp, value in series.get('values', []):
                rows.append({
                    'timestamp': datetime.fromtimestamp(int(timestamp)),
                    'pod': pod,
                    'metric_type': 'memory_usage',
                    'value': float(value),
                    'is_anomaly': 0
                })
    except Exception as e:
        print(f"Failed to query memory metrics: {e}")
    
    # Query HTTP request duration
    try:
        result = prom.custom_query_range(
            query='http_request_duration_seconds_sum',
            start_time=start_time,
            end_time=end_time,
            step="1h"
        )
        for series in result:
            service = series.get('metric', {}).get('handler', 'unknown')
            for timestamp, value in series.get('values', []):
                rows.append({
                    'timestamp': datetime.fromtimestamp(int(timestamp)),
                    'service': service,
                    'metric_type': 'request_duration_ms',
                    'value': float(value) * 1000,
                    'is_anomaly': 0
                })
    except Exception as e:
        print(f"Failed to query request duration metrics: {e}")
    
    if not rows:
        raise Exception("No metrics retrieved from Prometheus")
    
    return pd.DataFrame(rows)


def _generate_synthetic_data(days: int = 30) -> pd.DataFrame:
    """Generate realistic synthetic metric data."""
    rows = []
    now = datetime.now()
    services = ['user-service', 'order-service', 'product-service']
    pods = ['user-service-0', 'user-service-1', 'order-service-0', 'order-service-1', 'product-service-0', 'product-service-1']
    
    # Generate hourly data points
    for day_offset in range(days):
        base_time = now - timedelta(days=days - day_offset - 1)
        for hour in range(24):
            timestamp = base_time.replace(hour=hour, minute=0, second=0, microsecond=0)
            
            # Inject some anomaly points (5% chance)
            is_anomaly = 1 if random.random() < 0.05 else 0
            
            for service in services:
                # HTTP request count (requests per hour)
                if is_anomaly:
                    req_count = random.randint(5000, 15000)  # Spike in requests
                else:
                    req_count = random.randint(1000, 3000)  # Normal request volume
                
                rows.append({
                    'timestamp': timestamp,
                    'service': service,
                    'metric_type': 'http_requests_total',
                    'value': req_count,
                    'is_anomaly': is_anomaly
                })
                
                # Error rate (%)
                if is_anomaly:
                    error_rate = random.uniform(5.0, 15.0)  # High error rate
                else:
                    error_rate = random.uniform(0.1, 1.0)  # Normal error rate
                
                rows.append({
                    'timestamp': timestamp,
                    'service': service,
                    'metric_type': 'error_rate_percent',
                    'value': error_rate,
                    'is_anomaly': is_anomaly
                })
                
                # HTTP request latency (ms)
                if is_anomaly:
                    latency = random.gauss(2000, 500)  # High latency spike
                else:
                    if random.random() < 0.1:
                        latency = random.gauss(200, 50)  # Normal with small variance
                    else:
                        latency = random.gauss(80, 20)  # Most requests are fast
                
                latency = max(10, latency)  # Minimum 10ms
                rows.append({
                    'timestamp': timestamp,
                    'service': service,
                    'metric_type': 'request_latency_ms',
                    'value': latency,
                    'is_anomaly': is_anomaly
                })
            
            # Per-pod CPU and memory metrics
            for pod in pods:
                # CPU usage (percentage 0-100)
                if is_anomaly:
                    cpu_pct = random.uniform(80, 95)  # High CPU
                else:
                    if random.random() < 0.1:
                        cpu_pct = random.uniform(60, 75)  # Occasional medium load
                    else:
                        cpu_pct = random.uniform(20, 50)  # Normal light-to-medium
                
                rows.append({
                    'timestamp': timestamp,
                    'pod': pod,
                    'metric_type': 'cpu_usage_percent',
                    'value': cpu_pct,
                    'is_anomaly': is_anomaly
                })
                
                # Memory usage (percentage 0-100)
                if is_anomaly:
                    mem_pct = random.uniform(85, 95)  # High memory
                else:
                    if random.random() < 0.1:
                        mem_pct = random.uniform(70, 80)  # Occasional higher memory
                    else:
                        mem_pct = random.uniform(30, 60)  # Normal memory usage
                
                rows.append({
                    'timestamp': timestamp,
                    'pod': pod,
                    'metric_type': 'memory_usage_percent',
                    'value': mem_pct,
                    'is_anomaly': is_anomaly
                })
    
    df = pd.DataFrame(rows)
    return df


if __name__ == "__main__":
    prometheus_url = os.getenv("PROMETHEUS_URL", "http://localhost:9090")
    df = collect_metrics(prometheus_url=prometheus_url, days=30)
    print(f"\nDataset shape: {df.shape}")
    print(f"Timestamp range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    print(f"Anomaly ratio: {(df['is_anomaly'].sum() / len(df) * 100):.2f}%")
    print(f"Metrics types: {df['metric_type'].unique().tolist()}")
    print(f"\nFirst few rows:\n{df.head()}")
