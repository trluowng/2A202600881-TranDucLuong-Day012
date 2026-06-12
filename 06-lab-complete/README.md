# An - Production Symptom Triage Assistant

Đây là bản production hóa của project nhóm Day 06 tại `Batch02-Day06-AI-Product-Hackathon`.

Sản phẩm giữ nguyên:

- React conversational UI và thiết kế "Apothecary Calm".
- Rule-based triage fallback với red-flag detection.
- Gemini agent, system prompt, tool declarations và tool loop từ Day 06.
- Các luồng Happy, Low-confidence, Emergency và Correction.

> An chỉ hỗ trợ phân loại mức độ khẩn cấp, không chẩn đoán bệnh và không thay thế bác sĩ. Trường hợp đau ngực, khó thở, bất tỉnh hoặc dấu hiệu nguy hiểm cần gọi 115.

## Production architecture

```text
Browser
   |
 Nginx :8000
   |
 FastAPI replicas
   |-- React static UI
   |-- Gemini triage + tools
   |-- API key authentication
   |-- JSON logs / health / readiness
   |
 Redis
   |-- conversation history
   |-- profile state
   |-- sliding-window rate limit
   `-- monthly cost usage
```

## Run with Docker

```powershell
Copy-Item .env.example .env
# Điền AGENT_API_KEY và GEMINI_API_KEY trong .env
docker compose up --build --scale agent=3
```

Mở <http://localhost:8000>, chọn **Kết nối AI API**, rồi nhập `AGENT_API_KEY` trong `.env`.

Nếu không nhập key hoặc Gemini lỗi, giao diện tự dùng rule-based engine để luồng demo không bị gián đoạn.

## API test

```powershell
$url = "http://localhost:8000"
$key = "your-agent-api-key"
$headers = @{ "X-API-Key" = $key }
$body = @{
  session_id = "student-demo"
  message = "Tôi đau ngực và khó thở"
} | ConvertTo-Json

Invoke-RestMethod "$url/api/triage" `
  -Method Post `
  -Headers $headers `
  -ContentType "application/json; charset=utf-8" `
  -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

Operations:

- `GET /health`
- `GET /ready`
- `POST /api/triage`
- `GET /api/session/{session_id}`
- `DELETE /api/session/{session_id}`
- `GET /api/usage/{session_id}`

## Tests

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
python check_production_ready.py
```

## Deploy

- Railway: deploy từ thư mục này, thêm Redis service và environment variables.
- Render: repository root có `render.yaml` tạo web service + Key Value Redis.
- Ghi public URL thật vào `../DEPLOYMENT.md` sau khi deploy.
