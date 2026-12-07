# Stage 2: Container Deployment & Volume Persistence Guide

This guide documents the execution, verification, and persistence testing for **Stage 2 (Containers)** of CET 322.

---

## 1. Two-Container Architecture in Stage 2
* **Container 1 (`login-monitor-app`):** `python:3.12-slim` running as non-root `appuser` with Gunicorn WSGI (2 workers) on port `5000` (mapped to host `5050`).
* **Container 2 (`login-monitor-db`):** `postgres:16-alpine` database listening on port `5432` inside `cloud_project_network`.
* **Communication:** `login-monitor-app` connects to `login-monitor-db` via Docker DNS (`postgresql://loginmon:cloudsec@db:5432/loginmon`).
* **Volume:** `cloud_project_pg_volume` mounted at `/var/lib/postgresql/data` so audit logs survive container crashes or restarts.

---

## 2. Execution Commands

### Step 1: Create Local `.env` from Template
```bash
cp .env.example .env
# Edit .env with your desired SECRET_KEY, ADMIN_PASS, ANALYST_PASS, and POSTGRES_PASSWORD
```

### Step 2: Build & Start Both Containers
```bash
docker compose up -d --build
```
Check both containers are running and healthy:
```bash
docker compose ps
```
The application will be live at:
👉 `http://localhost:5050`

---

## 3. Demonstration & TA Verification Steps (Checkpoint 1)

### Checkpoint Requirement 1: Two Containers Run & Communicate
* Verify `/readyz` confirms live PostgreSQL connectivity:
  ```bash
  curl -s http://localhost:5050/readyz
  # {"db":"postgres","service":"login-monitor","status":"ready"}
  ```
* Open `http://localhost:5050` in Firefox/Chrome and sign in with `admin`.

### Checkpoint Requirement 2: Data Survives Restart (Persistence Test)
1. **Insert a test login into the running stack:**
   *(Use `-c` and `-b` cookies so the CSRF token is validated, or test via browser.)*
2. **Restart both containers (or tear down and bring back up):**
   ```bash
   docker compose restart
   ```
3. **Query PostgreSQL directly inside the DB container (or sign in and call `/api/logs`):**
   ```bash
   docker exec login-monitor-db psql -U loginmon -d loginmon -c "SELECT id, username, ip_address, status FROM login_logs ORDER BY id DESC LIMIT 5;"
   ```
   *Expected outcome:* The logs inserted prior to the restart are immediately returned from `cloud_project_pg_volume`.

### Recovery Command (If You Block Your Own IP During Demo)
```bash
docker exec login-monitor-db psql -U loginmon -d loginmon -c "DELETE FROM blocked_ips; UPDATE login_logs SET cleared=1 WHERE status='FAILED';"
```

---

## 4. Stopping the Stack
```bash
docker compose down
```
*(Data persists in `cloud_project_pg_volume` unless `-v` is explicitly passed).*
