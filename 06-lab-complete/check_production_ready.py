"""Static production-readiness checker for the An Day 06 product."""
import sys
from pathlib import Path


BASE = Path(__file__).resolve().parent


def read(path: str) -> str:
    target = BASE / path
    return target.read_text(encoding="utf-8") if target.exists() else ""


def check(name: str, passed: bool) -> bool:
    print(f"  [{'OK' if passed else 'FAIL'}] {name}")
    return passed


def main() -> bool:
    results: list[bool] = []
    print("\nAn Symptom Triage - Production Readiness")
    print("=" * 52)

    required = [
        "frontend/src/App.jsx",
        "frontend/src/lib/triageEngine.js",
        "frontend/package.json",
        "backend/main.py",
        "backend/triage_service.py",
        "backend/artifacts/system_prompt.md",
        "backend/artifacts/tools.yaml",
        "backend/auth.py",
        "backend/rate_limiter.py",
        "backend/cost_guard.py",
        "backend/session_store.py",
        "Dockerfile",
        "docker-compose.yml",
        "nginx.conf",
        ".env.example",
        ".dockerignore",
        "render.yaml",
        "railway.toml",
    ]
    for path in required:
        results.append(check(f"{path} exists", (BASE / path).exists()))

    backend = read("backend/main.py")
    results.extend(
        [
            check("Day 06 Gemini/tool-loop retained", "run_model_tool_loop" in read("backend/triage_service.py")),
            check("API key authentication", "verify_api_key" in backend),
            check("Redis session history", "load_history" in backend and "append_turn" in backend),
            check("Redis rate limiting", "zremrangebyscore" in read("backend/rate_limiter.py")),
            check("Monthly cost guard", "hincrbyfloat" in read("backend/cost_guard.py")),
            check("Health and readiness endpoints", '"/health"' in backend and '"/ready"' in backend),
            check("Structured JSON logging", "JsonFormatter" in backend),
            check("Graceful shutdown", "graceful_shutdown" in backend and "SIGTERM" in backend),
            check("React production build stage", "frontend-builder" in read("Dockerfile")),
            check("Python multi-stage build", "python-builder" in read("Dockerfile") and "AS runtime" in read("Dockerfile")),
            check("Non-root runtime", "USER an" in read("Dockerfile")),
            check("Compose agent + Redis + Nginx", all(item in read("docker-compose.yml") for item in ["agent:", "redis:", "nginx:"])),
            check("No API key embedded in frontend", "VITE_AGENT_API_KEY" not in read("frontend/src/lib/triageEngine.js")),
            check("Browser API key stored per session", "sessionStorage" in read("frontend/src/lib/triageEngine.js")),
        ]
    )

    passed = sum(results)
    total = len(results)
    print("=" * 52)
    print(f"Result: {passed}/{total} ({round(passed / total * 100)}%)")
    return passed == total


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
