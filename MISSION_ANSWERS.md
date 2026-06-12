# Day 12 Lab - Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found

File `01-localhost-vs-production/develop/app.py` có các vấn đề sau:

1. Hardcode `OPENAI_API_KEY` trong source code.
2. Hardcode database URL, username và password.
3. Ghi API key ra log.
4. Config như `DEBUG`, `MAX_TOKENS` và port không đọc từ environment variables.
5. Dùng `print()` thay cho structured logging.
6. Không có `/health` và `/ready` endpoint.
7. Bind vào `localhost`, nên container hoặc máy khác không truy cập được.
8. Bật `reload=True` trong cấu hình có thể được mang lên production.
9. Không có input validation và error handling rõ ràng.
10. Không có graceful shutdown/lifecycle cleanup.

### Exercise 1.2: Basic version

Lệnh chạy:

```bash
cd 01-localhost-vs-production/develop
pip install -r requirements.txt
python app.py
```

Ứng dụng có thể trả lời `/ask`, nhưng chưa production-ready vì secret, config, health check, logging và lifecycle đều chưa an toàn.

### Exercise 1.3: Comparison table

| Feature | Develop | Production | Why important? |
|---|---|---|---|
| Config | Hardcode | Environment variables | Dùng cùng một image cho dev/staging/prod và không commit secret |
| Network | `localhost:8000` | `0.0.0.0:${PORT}` | Cloud/container có thể route traffic vào process |
| Health check | Không có | `/health`, `/ready` | Platform biết khi nào restart hoặc ngừng route traffic |
| Logging | `print()` và log secret | Structured JSON, không log secret | Log dễ tìm kiếm, parse và đưa vào hệ thống monitoring |
| Shutdown | Dừng đột ngột | FastAPI lifespan/graceful shutdown | Hoàn thành request và đóng connection trước khi thoát |
| Debug | Luôn bật reload | Điều khiển bằng `DEBUG` | Tránh overhead và hành vi debug trên production |
| Validation | Gần như không có | Kiểm tra body và config | Trả lỗi rõ ràng, fail fast khi cấu hình sai |

### Checkpoint 1

- Secret phải được inject bằng environment variable hoặc secret manager.
- Liveness cho biết process còn sống; readiness cho biết instance có nhận traffic được không.
- Graceful shutdown xử lý `SIGTERM`, ngừng nhận việc mới và cleanup trước khi thoát.

## Part 2: Docker

### Exercise 2.1: Dockerfile questions

1. Base image của bản basic là `python:3.11`.
2. Working directory là `/app`.
3. Copy `requirements.txt` trước để Docker cache layer cài dependency; sửa source code không buộc cài lại package.
4. `CMD` cung cấp command/arguments mặc định và dễ override. `ENTRYPOINT` xác định executable chính; arguments từ `docker run` thường được nối vào entrypoint.

### Exercise 2.2: Build and run

```bash
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker run --rm -p 8000:8000 my-agent:develop
docker images my-agent:develop
```

Docker CLI không có trong môi trường thực hiện hiện tại, nên chưa thể ghi image ID và kích thước đo thực tế. Tài liệu lab dự kiến bản full `python:3.11` khoảng 800 MB.

### Exercise 2.3: Multi-stage build

- Stage `builder`: cài compiler/build dependencies và Python packages.
- Stage `runtime`: bắt đầu từ image slim sạch, chỉ copy packages và source cần để chạy.
- Build tools và cache không đi vào final image, nên image nhỏ và giảm attack surface.

Lệnh đo bắt buộc khi có Docker:

```bash
docker build -f 02-docker/production/Dockerfile -t my-agent:production .
docker images my-agent:develop my-agent:production
```

Tài liệu mẫu dự kiến production khoảng 160 MB, giảm khoảng 80% so với bản basic; đây là số tham khảo, không phải kết quả đo trên máy hiện tại.

### Exercise 2.4: Docker Compose architecture

```text
Client :80/:443
      |
    Nginx
      |
    Agent :8000
     /   \
Redis   Qdrant
:6379   :6333
```

- Nginx reverse proxy/load-balance request đến agent.
- Agent dùng Redis cho cache/session/rate limit và Qdrant cho vector data.
- Các service giao tiếp qua Docker network nội bộ; chỉ Nginx publish port ra host.
- Compose build context đã được sửa để trỏ về project root.

## Part 3: Cloud Deployment

### Exercise 3.1: Railway

Project deploy hoàn chỉnh nằm trong `06-lab-complete`, có `railway.toml`, Dockerfile và health check.

```bash
cd 06-lab-complete
railway login
railway init
railway add --database redis
railway variables set ENVIRONMENT=production
railway variables set AGENT_API_KEY=<random-secret>
railway up
railway domain
```

Public URL chưa được tạo vì môi trường hiện tại không có Railway account/token. URL phải được cập nhật vào `DEPLOYMENT.md` sau khi deploy.

### Exercise 3.2: Railway vs Render config

| Railway | Render |
|---|---|
| TOML | YAML |
| Cấu hình build/deploy của một service | Blueprint mô tả service và environment variables |
| Biến môi trường thường đặt bằng CLI/dashboard | `envVars` hỗ trợ value, generated secret hoặc `sync: false` |
| Railway inject `PORT` và domain | Render inject `PORT`, health check theo Blueprint |

`06-lab-complete/render.yaml` yêu cầu `REDIS_URL` từ managed Redis và tự sinh `AGENT_API_KEY`.

### Exercise 3.3: Cloud Run CI/CD

Pipeline `cloudbuild.yaml` thực hiện theo thứ tự:

1. Cài dependency và chạy test.
2. Build Docker image gắn tag commit SHA và `latest`.
3. Push image lên container registry.
4. Deploy image lên Cloud Run.

`service.yaml` mô tả autoscaling, concurrency, CPU/RAM, secret từ Secret Manager và health probes.

## Part 4: API Security

### Exercise 4.1: API key

- `APIKeyHeader` đọc header `X-API-Key`.
- Thiếu hoặc sai key trả `401 Unauthorized`.
- Rotate key bằng cách đổi secret trong cloud/dashboard rồi restart hoặc rolling deploy; không sửa source code.
- Part 6 dùng `secrets.compare_digest` để tránh so sánh chuỗi thông thường.

### Exercise 4.2: JWT flow

1. Client gửi username/password đến `/auth/token`.
2. Server xác thực và ký JWT HS256 gồm `sub`, `role`, `iat`, `exp`.
3. Client gửi `Authorization: Bearer <token>`.
4. Server verify signature và expiry, sau đó lấy identity/role từ claims.

Token hết hạn trả 401; token sai chữ ký trả 403 trong ví dụ production.

### Exercise 4.3: Rate limiting

- Ví dụ Part 4 dùng sliding window bằng deque trong memory.
- User thường: 10 request/60 giây; admin: 100 request/60 giây.
- Admin không bỏ hoàn toàn limit mà dùng limiter quota cao hơn.
- Part 6 nâng cấp thành Redis sorted set + optimistic transaction, nên quota dùng chung giữa nhiều replicas.
- Khi vượt quota API trả 429 cùng `Retry-After` và `X-RateLimit-*` headers.

### Exercise 4.4: Cost guard

Implementation cuối nằm tại `06-lab-complete/app/cost_guard.py`:

- Key theo client, user và tháng: `budget:<client>:<user>:YYYY-MM`.
- Redis hash lưu cost, request count, input/output tokens.
- `WATCH/MULTI/EXEC` bảo đảm hai replicas không cùng vượt budget.
- Budget mặc định là 10 USD/tháng/user.
- Key tự hết hạn sau khi sang tháng mới.
- Request vượt budget trả HTTP 402.

## Part 5: Scaling and Reliability

### Exercise 5.1: Health and readiness

- `/health` luôn là liveness nhẹ, trả version, uptime và instance ID.
- `/ready` ping Redis; Redis lỗi thì trả 503 để load balancer dừng route traffic.

### Exercise 5.2: Graceful shutdown

- Uvicorn bắt `SIGTERM` và ngừng nhận connection mới.
- FastAPI lifespan chuyển readiness về false, log `graceful_shutdown`, đóng Redis client và log `shutdown_complete`.
- `timeout_graceful_shutdown=30` cho request đang chạy tối đa 30 giây để hoàn tất.

### Exercise 5.3: Stateless design

Không lưu conversation, rate window hoặc spending trong process memory. Part 6 lưu:

- History trong Redis list.
- Rate-limit timestamps trong Redis sorted set.
- Monthly usage trong Redis hash.

Vì vậy request tiếp theo có thể đến replica khác mà vẫn đọc được cùng state.

### Exercise 5.4: Load balancing

```bash
cd 06-lab-complete
docker compose up --build --scale agent=3
```

Nginx route đến DNS service `agent:8000`. Response/header chứa instance ID để quan sát request được phân phối giữa replicas.

### Exercise 5.5: Stateless test

Kịch bản kiểm tra:

1. Gửi câu đầu với `user_id=student-01`.
2. Gửi `What did I just say?` và xác nhận agent nhắc lại câu trước.
3. Dừng một agent container.
4. Gửi tiếp với cùng `user_id`; history vẫn tồn tại từ Redis.
5. Test tự động tương ứng nằm tại `06-lab-complete/tests/test_app.py`.

Docker chưa có trên máy hiện tại nên chưa chạy được kịch bản kill replica thực tế.

## Part 6: Final Project

Source hoàn chỉnh nằm trong `06-lab-complete` và gồm:

- `app/main.py`: API, lifecycle, health/readiness, structured logging.
- `app/auth.py`: API key authentication.
- `app/rate_limiter.py`: Redis sliding-window limiter.
- `app/cost_guard.py`: monthly budget guard.
- `app/storage.py`: Redis conversation history.
- `Dockerfile`: multi-stage và non-root.
- `docker-compose.yml`: scalable agent, Redis, Nginx.
- `railway.toml` và `render.yaml`: cloud deployment config.
- `tests/test_app.py`: auth, validation, history, rate limit và cost guard tests.

Public deployment evidence được quản lý trong `DEPLOYMENT.md`.
