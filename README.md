# Mini OpenClaw (Lightweight)

Dự án **AI Agent nhẹ** chạy được trên máy khoảng **8GB RAM**: chat LLM, agent chọn tool (weather demo, giá crypto), API **FastAPI**, giao diện **HTML tĩnh**. Có thể dùng **Ollama (local / Docker)** hoặc **OpenAI (cloud)**.

---

## Mục lục

1. [Yêu cầu](#yêu-cầu)
2. [Cấu trúc dự án](#cấu-trúc-dự-án)
3. [Setup nhanh](#setup-nhanh)
4. [Chạy bằng Python (local)](#chạy-bằng-python-local)
5. [Chạy bằng Docker Compose](#chạy-bằng-docker-compose)
6. [Biến môi trường (`.env`)](#biến-môi-trường-env)
7. [API & gỡ lỗi](#api--gỡ-lỗi)
8. [Frontend](#frontend)
9. [Script `start.sh` / `down.sh`](#script-startsh--downsh)
10. [Xử lý sự cố thường gặp](#xử-lý-sự-cố-thường-gặp)

---

## Yêu cầu

| Thành phần | Local (Python) | Docker Compose |
|------------|----------------|----------------|
| Python | 3.10+ (khuyên 3.11) | Không bắt buộc trên host |
| Docker & Compose | — | Docker Engine + Compose plugin |
| RAM | ~8GB (Ollama CPU chậm hơn GPU) | Tương tự |
| Ollama / OpenAI | Một trong hai | Ollama trong container hoặc OpenAI qua API key |

---

## Cấu trúc dự án

```text
OpenClaw-on-Docker/
├── backend/
│   ├── __init__.py      # package backend
│   ├── main.py          # FastAPI: /health, /chat, /debug/*
│   ├── agent.py         # LLM provider, tool routing, retry key (OpenAI)
│   ├── tools.py         # weather (demo), crypto (CoinGecko)
│   └── Dockerfile       # image backend
├── frontend/
│   └── index.html       # chat UI (fetch POST /chat)
├── requirements.txt
├── .env.example         # mẫu biến môi trường (copy → .env)
├── docker-compose.yml   # backend + ollama + network app
├── start.sh             # docker compose up -d --build (co quyen thuc thi)
├── down.sh              # docker compose down (tuy chon -v)
└── README.md
```

---

## Setup nhanh

```bash
git clone <repo-url> OpenClaw-on-Docker
cd OpenClaw-on-Docker
cp .env.example .env
# Chỉnh .env theo mục [Biến môi trường](#biến-môi-trường-env)
```

Chọn **một** trong hai: [Python local](#chạy-bằng-python-local) hoặc [Docker Compose](#chạy-bằng-docker-compose).

---

## Chạy bằng Python (local)

### 1. Cài dependency

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Ollama trên máy (khuyên nếu không dùng OpenAI)

- Cài [Ollama](https://ollama.com/download), chạy service, rồi:

```bash
ollama pull llama3.2               # hoặc mistral, qwen2.5, ...
```

Trong `.env`:

```env
LLM_PROVIDER=ollama
LLM_MODEL=llama3.2
OLLAMA_BASE_URL=http://127.0.0.1:11434/v1
```

### 3. OpenAI (tùy chọn)

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
# Tùy chọn nhiều key (thử lần lượt):
# OPENAI_API_KEYS=sk-a,sk-b
```

### 4. Chạy API

Từ **thư mục gốc** repo:

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Hoặc từ thư mục `backend/`:

```bash
cd backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 5. Mở UI

Mở file `frontend/index.html` trong trình duyệt (hoặc phục vụ bằng static server tùy ý). API mặc định: `http://localhost:8000`.

---

## Chạy bằng Docker Compose

Stack: **backend** (FastAPI) + **ollama** (image `ollama/ollama`), cùng mạng Docker `app`.

### 1. Chuẩn bị `.env`

Tối thiểu (Ollama + model):

```env
LLM_PROVIDER=ollama
LLM_MODEL=mistral
```

Nếu cổng **11434 trên host đã bị chiếm** (Ollama cài sẵn trên máy):

```env
OLLAMA_HOST_PORT=11435
```

> **Quan trọng:** Trong Compose, backend **luôn** gọi Ollama nội bộ tại `http://ollama:11434/v1` (đã ghi trong `docker-compose.yml`). Giá trị `OLLAMA_BASE_URL=http://127.0.0.1:...` trong `.env` chỉ dùng khi bạn chạy **uvicorn trên host**, không áp vào container backend.

### 2. Khởi động

```bash
docker compose up -d --build
```

Hoặc dùng script (từ thư mục gốc repo, đã `chmod +x`):

```bash
./start.sh
```

### 3. Tải model vào container Ollama (lần đầu / đổi model)

```bash
docker exec -it ollama ollama pull mistral
# hoặc: ollama pull llama3.2
```

### 4. Kiểm tra

```bash
docker compose ps
curl -s http://localhost:8000/health
curl -s http://localhost:8000/debug/llm
curl -s http://localhost:8000/debug/ollama-tcp
```

- Ollama từ **trình duyệt/curl trên host**: `http://localhost:11434` hoặc `http://localhost:11435` nếu dùng `OLLAMA_HOST_PORT=11435`.

### 5. Dừng / xóa container (giữ volume model)

```bash
docker compose down
# Xóa luôn volume model (cẩn thận):
# docker compose down -v
```

Hoặc:

```bash
./down.sh
./down.sh -v    # kem xoa volume
```

### OpenAI trong Docker

Trong `.env`:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

`docker-compose.yml` đã truyền `OPENAI_API_KEY` / `OPENAI_API_KEYS` vào backend.

---

## Script `start.sh` / `down.sh`

| File | Việc làm |
|------|-----------|
| `./start.sh` | `cd` về thư mục repo → `docker compose up -d --build` → in `docker compose ps` và gợi ý `ollama pull`. Cảnh báo nếu thiếu `.env`. |
| `./down.sh` | `docker compose down` (mọi tham số truyền tiếp, ví dụ `./down.sh -v`). |

Lần đầu nếu chưa có quyền thực thi:

```bash
chmod +x start.sh down.sh
```

---

## Biến môi trường (`.env`)

| Biến | Mô tả | Ghi chú |
|------|--------|---------|
| `LLM_PROVIDER` | `ollama` hoặc `openai` | Mặc định code: `ollama` |
| `LLM_MODEL` | Tên model (vd `mistral`, `llama3.2`, `gpt-4o-mini`) | Khớp model đã pull (Ollama) hoặc model OpenAI |
| `OLLAMA_BASE_URL` | Base URL API tương thích OpenAI của Ollama | **Host uvicorn:** `http://127.0.0.1:11434/v1`. **Compose:** không cần cho backend trong container |
| `OLLAMA_HTTP_TIMEOUT` | Timeout giây (float) | Mặc định `180` (CPU chậm) |
| `OLLAMA_HOST_PORT` | Cổng **host** map vào Ollama container | Mặc định `11434`; đổi `11435` nếu trùng cổng |
| `OPENAI_API_KEY` | Key OpenAI | Khi `LLM_PROVIDER=openai` |
| `OPENAI_API_KEYS` | Nhiều key, cách nhau dấu phẩy | Thử lần lượt khi lỗi tạm thời |

File `.env` không nên commit (đã có trong `.gitignore`). Xem mẫu: `.env.example`.

---

## API & gỡ lỗi

| Method | Path | Mô tả |
|--------|------|--------|
| GET | `/health` | `{ "status": "ok" }` |
| GET | `/docs` | Swagger UI (FastAPI) |
| GET | `/debug/llm` | Provider, model, URL Ollama đang dùng, `running_in_docker`, `hints` |
| GET | `/debug/ollama-tcp` | Kiểm tra TCP tới host:port Ollama từ process backend |
| POST | `/chat` | Body JSON: `{ "message": "..." }` → `{ "response": "..." }` |

Ví dụ:

```bash
curl -s http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Xin chao"}'
```

---

## Frontend

- File `frontend/index.html` gọi `http://localhost:8000/chat` (CORS đã bật trên backend).
- Có thể mở trực tiếp file HTML hoặc host qua `python -m http.server` trong `frontend/` (nhớ API vẫn ở cổng 8000).

---

## Xử lý sự cố thường gặp

### `address already in use` cổng 11434

Cổng host bị Ollama native hoặc process khác chiếm → thêm `OLLAMA_HOST_PORT=11435` trong `.env`, rồi `docker compose up -d --force-recreate`.

### `Connection error` / không kết nối Ollama

1. `docker ps` — container `ollama` phải **Up**.  
2. `curl http://localhost:8000/debug/ollama-tcp` — cần `"ok": true`.  
3. **Không** chạy đồng thời uvicorn trên host và Docker cùng map **8000** — chỉ để một nguồn phục vụ API.  
4. Máy có `HTTP_PROXY`: Compose đã set `NO_PROXY` cho `ollama` trên service backend; nếu vẫn lỗi, kiểm tra proxy hệ thống.

### `ModuleNotFoundError: No module named 'agent'`

Chạy từ **thư mục gốc** repo: `uvicorn backend.main:app ...` (không dùng `backend.main` từ sai cwd).

### OpenAI `401` / `insufficient_quota`

Key sai hoặc hết quota / chưa billing: https://platform.openai.com/account/billing — hoặc chuyển `LLM_PROVIDER=ollama`.

### Trong Docker nhưng `/debug/llm` vẫn `127.0.0.1` cho Ollama

Có thể request đang vào **uvicorn trên host**. Tắt uvicorn local, chỉ dùng `docker compose up`, rồi kiểm tra lại.

---

## Công nghệ

- **FastAPI**, **Uvicorn**, **OpenAI Python SDK** (dùng chung cho OpenAI API và Ollama OpenAI-compatible endpoint), **httpx**, **requests**, **python-dotenv**.

---

## License

Theo repository / tác giả dự án.
