"""Compare frontend Network-captured requests against backend route definitions."""
import sys
import json
import argparse
import re
from pathlib import Path


def extract_routes_from_source(source_dir: str) -> set[str]:
    """Scan backend source files for route definitions.

    Supports common patterns:
        Python Flask/FastAPI:
            @app.route("/api/xxx", methods=["GET"])
            @router.get("/api/xxx")
            app.get("/api/xxx")
        Node.js Express:
            app.get("/api/xxx", ...)
            router.get("/api/xxx", ...)
        Go net/http / gin / echo:
            http.HandleFunc("/api/xxx", ...)
            r.GET("/api/xxx", ...)
            e.GET("/api/xxx", ...)
        Java Spring Boot:
            @GetMapping("/api/xxx")
            @RequestMapping("/api/xxx")
    """
    routes: set[str] = set()
    patterns = [
        # Python patterns
        re.compile(r"""@\w+\.(?:route|get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]"""),
        re.compile(r"""app\.(?:get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]"""),
        re.compile(r"""router\.(?:get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]"""),
        # Node.js Express patterns
        re.compile(r"""app\.(?:get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]\s*[,)]"""),
        re.compile(r"""router\.(?:get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]\s*[,)]"""),
        # Go patterns (gin, echo, net/http)
        re.compile(r"""(?:r|e|router|http)\.(?:GET|POST|PUT|DELETE|PATCH|HandleFunc)\s*\(\s*['"]([^'"]+)['"]"""),
        # Java Spring Boot patterns
        re.compile(r"""@(?:Get|Post|Put|Delete|Patch)Mapping\s*\(\s*['"]([^'"]+)['"]"""),
        re.compile(r"""@RequestMapping\s*\(\s*(?:value\s*=\s*)?['"]([^'"]+)['"]"""),
    ]

    file_patterns: list[str]
    if "go" in str(Path(source_dir).name).lower():
        file_patterns = ["*.go"]
    elif "java" in str(Path(source_dir).name).lower():
        file_patterns = ["*.java"]
    elif "node" in str(Path(source_dir).name).lower() or "express" in str(Path(source_dir).name).lower():
        file_patterns = ["*.js", "*.ts", "*.mjs"]
    else:
        file_patterns = ["*.py", "*.js", "*.ts", "*.go", "*.java"]

    for pattern_glob in file_patterns:
        for src_file in Path(source_dir).rglob(pattern_glob):
            try:
                content = src_file.read_text(encoding="utf-8", errors="ignore")
                for pattern in patterns:
                    for match in pattern.finditer(content):
                        routes.add(match.group(1))
            except OSError:
                continue

    return routes


def load_frontend_requests(har_file: str) -> list[dict]:
    """Load requests from a simplified HAR-like JSON file.

    Expected format: [{"url": "/api/xxx", "method": "GET"}, ...]
    """
    with open(har_file, encoding="utf-8") as f:
        return json.load(f)


def compare(fe_requests: list[dict], be_routes: set[str]) -> dict:
    """Find frontend-called endpoints not defined in backend, and vice versa."""
    fe_urls = {r["url"] for r in fe_requests}
    be_urls = be_routes

    # Normalize: strip leading/trailing slashes for comparison
    fe_normalized = {u.strip("/") for u in fe_urls}
    be_normalized = {u.strip("/") for u in be_urls}

    called_but_undefined = fe_normalized - be_normalized
    defined_but_uncalled = be_normalized - fe_normalized

    return {
        "frontend_called": sorted(fe_urls),
        "backend_defined": sorted(be_urls),
        "called_but_not_defined": sorted(called_but_undefined),
        "defined_but_not_called": sorted(defined_but_uncalled),
        "summary": {
            "frontend_endpoints": len(fe_urls),
            "backend_routes": len(be_urls),
            "missing_backend": len(called_but_undefined),
            "unused_routes": len(defined_but_uncalled),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check API coverage: frontend vs backend")
    parser.add_argument("--fe-requests", required=True, help="JSON file with frontend-captured requests")
    parser.add_argument("--be-source", required=True, help="Backend source directory to scan")
    args = parser.parse_args()

    # Input validation
    if not Path(args.fe_requests).exists():
        print(f"Error: --fe-requests file not found: {args.fe_requests}", file=sys.stderr)
        sys.exit(1)
    if not Path(args.be_source).is_dir():
        print(f"Error: --be-source directory not found: {args.be_source}", file=sys.stderr)
        sys.exit(1)

    fe_requests = load_frontend_requests(args.fe_requests)
    be_routes = extract_routes_from_source(args.be_source)

    result = compare(fe_requests, be_routes)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    if result["summary"]["missing_backend"] > 0:
        print(f"\n[WARN] {result['summary']['missing_backend']} endpoints called by frontend but NOT defined in backend",
              file=sys.stderr)
    if result["summary"]["unused_routes"] > 0:
        print(f"\n[INFO] {result['summary']['unused_routes']} backend routes defined but NOT called by frontend",
              file=sys.stderr)
