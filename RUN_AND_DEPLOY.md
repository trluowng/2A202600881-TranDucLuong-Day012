# Run and Deploy - An Symptom Triage

## Deliverables

- `Solution.md`: đáp án codelab Part 1-5.
- `06-lab-complete/`: An agent từ Day 06 đã được productionize.
- `DEPLOYMENT.md`: public URL và bằng chứng deployment.

## 1. Environment variables

Trong `06-lab-complete`:

```powershell
Copy-Item .env.example .env
```

Điền hai secret:

```env
AGENT_API_KEY=<tự tạo bằng secrets.token_urlsafe>
GEMINI_API_KEY=<lấy tại Google AI Studio>
```

Tạo `AGENT_API_KEY`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Gemini key: <https://aistudio.google.com/apikey>

Không commit `.env`.

## 2. Run with Docker

Yêu cầu Docker Desktop đang ở trạng thái Engine running.

```powershell
cd "D:\AI Course\Day12\batch02-day12_cloud_infras_and_deployment\06-lab-complete"
docker compose up --build --scale agent=3
```

Mở <http://localhost:8000>.

1. Bấm **Kết nối AI API**.
2. Nhập `AGENT_API_KEY` trong `.env`.
3. Thử `Tôi đau ngực và khó thở` hoặc `Tôi sốt 38.5 độ và đau họng 2 ngày`.

Nếu không nhập key hoặc Gemini lỗi, UI tự fallback rule-based.

## 3. Test API

```powershell
$url = "http://localhost:8000"
$key = "your-agent-api-key"
$headers = @{ "X-API-Key" = $key }
$body = @{
  session_id = "student-demo"
  message = "Tôi bị sốt và đau họng"
} | ConvertTo-Json

Invoke-RestMethod "$url/api/triage" `
  -Method Post `
  -Headers $headers `
  -ContentType "application/json; charset=utf-8" `
  -Body ([Text.Encoding]::UTF8.GetBytes($body))

Invoke-RestMethod "$url/api/session/student-demo" -Headers $headers
Invoke-RestMethod "$url/api/usage/student-demo" -Headers $headers
```

Test health, replicas và logs:

```powershell
Invoke-RestMethod "$url/health"
Invoke-RestMethod "$url/ready"
docker compose ps
docker compose logs agent
```

Rate limit: request thứ 11 trong 60 giây trên cùng `session_id` trả 429.

## 4. Run tests without Docker

```powershell
cd 06-lab-complete
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
python check_production_ready.py

cd frontend
npm ci
npm run build
```

## 5. Deploy Railway

```powershell
cd 06-lab-complete
railway login --browserless
railway init
railway add --database redis
```

Đặt variables cho web service:

```text
ENVIRONMENT=production
AGENT_API_KEY=<long-random-secret>
GEMINI_API_KEY=<google-ai-studio-key>
TRIAGE_PROVIDER=gemini
TRIAGE_MODEL=gemini-3.1-flash-lite
REDIS_URL=${{Redis.REDIS_URL}}
RATE_LIMIT_PER_MINUTE=10
MONTHLY_BUDGET_USD=10.0
```

Deploy:

```powershell
railway up
railway domain
railway logs
```

Nếu deploy từ GitHub monorepo:

- Root Directory: `/06-lab-complete`
- Config File Path: `/06-lab-complete/railway.toml`

## 6. Deploy Render

1. Push repository cá nhân lên GitHub.
2. Render Dashboard -> New -> Blueprint.
3. Chọn repository; Render đọc `render.yaml` ở root.
4. Nhập `GEMINI_API_KEY` khi Blueprint yêu cầu.
5. Render tự tạo `AGENT_API_KEY`, web service và Redis Key Value.
6. Lấy generated `AGENT_API_KEY` trong Environment để kết nối UI và test API.

## 7. Submission evidence

Sau khi deploy:

1. Ghi public URL thật vào `DEPLOYMENT.md`.
2. Chụp dashboard, `/health`, giao diện An và API response vào `screenshots/`.
3. Test URL từ mạng hoặc thiết bị khác.

## Docker Desktop troubleshooting

Nếu Docker báo virtualization:

- BIOS Dell: Virtualization Support -> Virtualization -> Enabled.
- BIOS Dell: VT for Direct I/O -> Enabled.
- Task Manager -> Performance -> CPU phải hiện `Virtualization: Enabled`.
- Mở Docker Desktop và chờ Engine running trước khi dùng Compose.
