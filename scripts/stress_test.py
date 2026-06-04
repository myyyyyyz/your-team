"""Gradient stress test for API endpoints with ramp-up support."""
import sys
import time
import json
import argparse
import random
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed

import urllib.request
import urllib.error


def send_request(url: str, timeout: int) -> dict:
    """Send a single HTTP request and return timing/status."""
    start = time.monotonic()
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {
                "status": resp.status,
                "latency_ms": round((time.monotonic() - start) * 1000, 2),
                "success": resp.status < 500,
            }
    except urllib.error.HTTPError as e:
        return {
            "status": e.code,
            "latency_ms": round((time.monotonic() - start) * 1000, 2),
            "success": False,
            "error": str(e),
        }
    except Exception as e:
        return {
            "status": 0,
            "latency_ms": round((time.monotonic() - start) * 1000, 2),
            "success": False,
            "error": str(e),
        }


def compute_percentiles(sorted_latencies: list[float]) -> dict:
    """Compute latency percentiles."""
    n = len(sorted_latencies)
    if n == 0:
        return {"min": 0, "p50": 0, "p95": 0, "p99": 0, "max": 0}
    return {
        "min_ms": round(sorted_latencies[0], 2),
        "p50_ms": round(sorted_latencies[int(n * 0.5)], 2),
        "p95_ms": round(sorted_latencies[int(n * 0.95)], 2),
        "p99_ms": round(sorted_latencies[int(n * 0.99)], 2),
        "max_ms": round(sorted_latencies[-1], 2),
        "mean_ms": round(statistics.mean(sorted_latencies), 2),
        "stdev_ms": round(statistics.stdev(sorted_latencies), 2) if n > 1 else 0,
    }


def run_single_gradient(url: str, concurrent: int, total: int, timeout: int, ramp_up: int) -> dict:
    """Run one gradient of stress test."""
    latencies: list[float] = []
    successes = 0
    failures = 0
    failure_samples: list[dict] = []

    def worker():
        if ramp_up > 0:
            delay = random.uniform(0, ramp_up / 1000.0)
            if delay > 0:
                time.sleep(delay)
        return send_request(url, timeout)

    with ThreadPoolExecutor(max_workers=concurrent) as executor:
        futures = [executor.submit(worker) for _ in range(total)]
        for future in as_completed(futures):
            result = future.result()
            latencies.append(result["latency_ms"])
            if result["success"]:
                successes += 1
            else:
                failures += 1
                if len(failure_samples) < 5:
                    failure_samples.append(result)

    sorted_lats = sorted(latencies)
    percentiles = compute_percentiles(sorted_lats)

    return {
        "concurrent": concurrent,
        "total_requests": total,
        "ramp_up_seconds": ramp_up,
        "successes": successes,
        "failures": failures,
        "error_rate_pct": round(failures / total * 100, 3) if total else 0,
        "latency": percentiles,
        "failure_samples": failure_samples,
    }


def run_gradient_test(url: str, gradients: list[tuple[int, int]], timeout: int, ramp_up: int) -> list[dict]:
    """Run multiple gradients of stress test.

    gradients: list of (concurrent, total_requests) tuples
    """
    results = []
    for i, (concurrent, total) in enumerate(gradients, 1):
        print(f"\n[Gradient {i}/{len(gradients)}] concurrent={concurrent}, requests={total}", file=sys.stderr)
        result = run_single_gradient(url, concurrent, total, timeout, ramp_up)
        result["gradient"] = i
        results.append(result)
        print(f"  P50={result['latency']['p50_ms']}ms  P95={result['latency']['p95_ms']}ms  "
              f"P99={result['latency']['p99_ms']}ms  errors={result['error_rate_pct']}%", file=sys.stderr)
    return results


def run_durability_test(url: str, concurrent: int, duration_minutes: int, timeout: int) -> dict:
    """Run extended durability test at sustained load."""
    print(f"\n[Durability] concurrent={concurrent}, duration={duration_minutes}min", file=sys.stderr)

    start = time.monotonic()
    deadline = start + duration_minutes * 60
    latencies: list[float] = []
    successes = 0
    failures = 0

    def worker_loop():
        nonlocal successes, failures
        while time.monotonic() < deadline:
            result = send_request(url, timeout)
            latencies.append(result["latency_ms"])
            if result["success"]:
                successes += 1
            else:
                failures += 1

    with ThreadPoolExecutor(max_workers=concurrent) as executor:
        futures = [executor.submit(worker_loop) for _ in range(concurrent)]
        for future in as_completed(futures):
            future.result()

    elapsed = time.monotonic() - start
    sorted_lats = sorted(latencies)
    percentiles = compute_percentiles(sorted_lats)

    return {
        "type": "durability",
        "duration_seconds": round(elapsed, 1),
        "concurrent": concurrent,
        "total_requests": len(latencies),
        "successes": successes,
        "failures": failures,
        "error_rate_pct": round(failures / len(latencies) * 100, 3) if latencies else 0,
        "latency": percentiles,
        "rps": round(len(latencies) / elapsed, 1) if elapsed > 0 else 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gradient stress test tool")
    parser.add_argument("url", help="Target URL")
    parser.add_argument("--concurrent", type=int, default=10, help="Base concurrent workers")
    parser.add_argument("--requests", type=int, default=100, help="Base total requests")
    parser.add_argument("--timeout", type=int, default=30, help="Request timeout seconds")
    parser.add_argument("--ramp-up", type=int, default=0, help="Ramp-up seconds")
    parser.add_argument("--gradients", type=str, default=None,
                        help="Gradient multipliers, e.g. '1,5,10' runs 1x/5x/10x the base concurrent")
    parser.add_argument("--duration", type=int, default=0,
                        help="Durability test duration in minutes (enables sustained load mode)")
    parser.add_argument("--output", type=str, default=None, help="Output JSON file path")
    args = parser.parse_args()

    # Input validation
    if args.concurrent <= 0:
        print("Error: --concurrent must be > 0", file=sys.stderr)
        sys.exit(1)
    if args.requests <= 0:
        print("Error: --requests must be > 0", file=sys.stderr)
        sys.exit(1)
    if args.duration < 0:
        print("Error: --duration must be >= 0", file=sys.stderr)
        sys.exit(1)
    if not args.url.startswith(("http://", "https://")):
        print("Error: URL must start with http:// or https://", file=sys.stderr)
        sys.exit(1)

    results = {}

    # Durability test mode
    if args.duration > 0:
        results["durability"] = run_durability_test(
            args.url, args.concurrent, args.duration, args.timeout
        )

    # Gradient test mode
    if args.gradients:
        multipliers = [int(x) for x in args.gradients.split(",")]
        gradient_params = [(args.concurrent * m, args.requests * m) for m in multipliers]
    else:
        gradient_params = [(args.concurrent, args.requests)]

    results["gradients"] = run_gradient_test(args.url, gradient_params, args.timeout, args.ramp_up)

    output = json.dumps(results, ensure_ascii=False, indent=2)
    print(output)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output)
