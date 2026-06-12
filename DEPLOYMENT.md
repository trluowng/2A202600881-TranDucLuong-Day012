# Deployment - An Symptom Triage

## Public URL

```text
PENDING - update after Railway or Render deployment
```

Railway project da duoc tao san:

- Project: `an-symptom-triage-day12-prod`
- Web service: `an-symptom-triage`
- Managed service: `Redis`
- Dashboard: <https://railway.com/project/95a567f4-2d01-4ffe-a95a-535b1564d297>

Public domain se duoc dien vao day ngay sau khi source duoc phep upload va deployment healthy.

## Local production verification - June 12, 2026

- Production readiness checker: `32/32` checks passed.
- API test suite: `5 passed`.
- React/Vite production build: passed.
- Docker image size: approximately `68.4 MB`.
- Docker Compose: Redis healthy, Nginx running, `3/3` agent replicas healthy.
- Load-balancing check reached all three replica instance IDs.
- Graceful shutdown emitted both `graceful_shutdown` and `shutdown_complete` logs.
- `/health`, `/ready`, web UI and authentication failure paths were verified locally.
- Gemini-backed requests require `GEMINI_API_KEY`; without it the UI uses the Day 06 rule-based fallback.

## Product

An là conversational symptom triage assistant từ project nhóm Day 06. Deployment cung cấp:

- React web UI.
- Gemini triage API với tool loop.
- Rule-based fallback và red-flag emergency flow.
- Redis history/profile, rate limiting và monthly cost guard.
- Health/readiness, JSON logging và graceful shutdown.

## Required environment variables

```text
ENVIRONMENT=production
AGENT_API_KEY=<long-random-secret>
GEMINI_API_KEY=<google-ai-studio-key>
TRIAGE_PROVIDER=gemini
TRIAGE_MODEL=gemini-3.1-flash-lite
REDIS_URL=<managed-redis-private-url>
RATE_LIMIT_PER_MINUTE=10
MONTHLY_BUDGET_USD=10.0
```

## Verification

```powershell
$url = "https://your-public-domain"
$key = "your-agent-api-key"
$headers = @{ "X-API-Key" = $key }

Invoke-RestMethod "$url/health"
Invoke-RestMethod "$url/ready"

$body = @{
  session_id = "public-demo"
  message = "Tôi sốt 38.5 độ và đau họng 2 ngày"
} | ConvertTo-Json

Invoke-RestMethod "$url/api/triage" `
  -Method Post `
  -Headers $headers `
  -ContentType "application/json; charset=utf-8" `
  -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

Expected:

- `/health`: HTTP 200.
- `/ready`: HTTP 200 khi Redis sẵn sàng.
- `/api/triage` không có key: HTTP 401.
- Request hợp lệ: HTTP 200 với `events`, `profile`, `_meta`.
- Request thứ 11/60 giây cùng session: HTTP 429.

## Screenshots

- `screenshots/dashboard.png`
- `screenshots/health.png`
- `screenshots/an-ui.png`
- `screenshots/api-test.png`

> Đây là công cụ phân loại triệu chứng, không phải chẩn đoán y khoa. Trường hợp khẩn cấp cần gọi 115.
