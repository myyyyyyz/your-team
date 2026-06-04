"""Collect system metrics during stress testing."""
import sys
import json
import time
import argparse
import subprocess
import platform


def get_cpu_usage() -> float | None:
    """Get current CPU usage percentage (system-wide)."""
    system = platform.system()
    try:
        if system == "Linux":
            result = subprocess.run(
                ["top", "-bn1"],
                capture_output=True, text=True, timeout=5
            )
            for line in result.stdout.split("\n"):
                if "Cpu(s)" in line:
                    parts = line.split(",")
                    for p in parts:
                        if "id" in p:
                            idle = float(p.strip().split("%")[0].strip())
                            return round(100 - idle, 1)
        elif system == "Darwin":
            result = subprocess.run(
                ["top", "-l1", "-n0"],
                capture_output=True, text=True, timeout=5
            )
            for line in result.stdout.split("\n"):
                if "CPU usage" in line:
                    parts = line.split(",")
                    user = float(parts[0].split(":")[1].strip().replace("%", ""))
                    sys_cpu = float(parts[1].strip().replace("%", ""))
                    return round(user + sys_cpu, 1)
    except Exception:
        pass
    return None


def get_memory_usage() -> dict | None:
    """Get current memory usage."""
    system = platform.system()
    try:
        if system == "Linux":
            result = subprocess.run(
                ["free", "-m"],
                capture_output=True, text=True, timeout=5
            )
            for line in result.stdout.split("\n"):
                if "Mem:" in line:
                    parts = line.split()
                    total = int(parts[1])
                    used = int(parts[2])
                    return {"total_mb": total, "used_mb": used, "usage_pct": round(used / total * 100, 1)}
        elif system == "Darwin":
            result = subprocess.run(
                ["vm_stat"],
                capture_output=True, text=True, timeout=5
            )
            # Parse vm_stat output for page counts
            metrics: dict[str, int] = {}
            for line in result.stdout.split("\n"):
                line = line.strip()
                if ":" in line and not line.startswith("Mach"):
                    key, _, val = line.rstrip(".").partition(":")
                    key = key.strip().strip('"')
                    try:
                        metrics[key] = int(val.strip())
                    except ValueError:
                        continue

            page_size = metrics.get("page size of", 4096)
            active = metrics.get("Pages active", 0)
            wired = metrics.get("Pages wired down", 0)
            compressed = metrics.get("Pages stored in compressor", 0)
            used_pages = active + wired + compressed
            used_mb = (used_pages * page_size) // (1024 * 1024)

            # Get total physical memory via sysctl
            try:
                hw = subprocess.run(
                    ["sysctl", "-n", "hw.memsize"],
                    capture_output=True, text=True, timeout=5
                )
                total_mb = int(hw.stdout.strip()) // (1024 * 1024)
            except Exception:
                total_mb = 0

            return {
                "total_mb": total_mb,
                "used_mb": used_mb,
                "usage_pct": round(used_mb / total_mb * 100, 1) if total_mb > 0 else None,
            }
    except Exception:
        pass
    return None


def collect_snapshot() -> dict:
    """Take a single metrics snapshot."""
    return {
        "timestamp": time.time(),
        "cpu_pct": get_cpu_usage(),
        "memory": get_memory_usage(),
    }


def monitor(duration_seconds: int, interval: int = 5) -> list[dict]:
    """Collect metrics at regular intervals for a given duration."""
    snapshots: list[dict] = []
    deadline = time.monotonic() + duration_seconds

    while time.monotonic() < deadline:
        snapshots.append(collect_snapshot())
        time.sleep(interval)

    return snapshots


def analyze(snapshots: list[dict]) -> dict:
    """Analyze collected snapshots for trends."""
    if not snapshots:
        return {"error": "no data"}

    cpu_values = [s["cpu_pct"] for s in snapshots if s["cpu_pct"] is not None]
    mem_values = [s["memory"].get("usage_pct") for s in snapshots
                  if s["memory"] and "usage_pct" in s["memory"]]

    def safe_stats(values: list[float]) -> dict:
        if not values:
            return {"min": None, "max": None, "avg": None}
        return {
            "min": round(min(values), 1),
            "max": round(max(values), 1),
            "avg": round(sum(values) / len(values), 1),
        }

    # Detect memory leak: compare first and last 3 data points
    mem_trend = "stable"
    if len(mem_values) >= 6:
        first_avg = sum(mem_values[:3]) / 3
        last_avg = sum(mem_values[-3:]) / 3
        if last_avg > first_avg * 1.1:
            mem_trend = "increasing (possible leak)"
        elif last_avg < first_avg * 0.9:
            mem_trend = "decreasing"

    return {
        "snapshot_count": len(snapshots),
        "duration_seconds": snapshots[-1]["timestamp"] - snapshots[0]["timestamp"] if len(snapshots) > 1 else 0,
        "cpu": safe_stats(cpu_values),
        "memory": safe_stats(mem_values),
        "memory_trend": mem_trend,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="System metrics collector")
    parser.add_argument("--duration", type=int, default=60, help="Collection duration in seconds")
    parser.add_argument("--interval", type=int, default=5, help="Sampling interval in seconds")
    parser.add_argument("--output", type=str, default=None, help="Output JSON file path")
    args = parser.parse_args()

    # Input validation
    if args.duration <= 0:
        print("Error: --duration must be > 0", file=sys.stderr)
        sys.exit(1)
    if args.interval <= 0:
        print("Error: --interval must be > 0", file=sys.stderr)
        sys.exit(1)

    print(f"Collecting metrics for {args.duration}s, interval={args.interval}s ...", file=sys.stderr)

    snapshots = monitor(args.duration, args.interval)
    analysis = analyze(snapshots)

    result = {
        "snapshots": snapshots,
        "analysis": analysis,
    }

    output = json.dumps(result, ensure_ascii=False, indent=2)
    print(output)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output)

    # Report findings
    if analysis["memory_trend"] != "stable":
        print(f"\n[WARN] Memory trend: {analysis['memory_trend']}", file=sys.stderr)
    if analysis["cpu"].get("max", 0) and analysis["cpu"]["max"] > 90:
        print(f"\n[WARN] CPU peaked at {analysis['cpu']['max']}%", file=sys.stderr)
