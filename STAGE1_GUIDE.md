# Stage 1: Virtual Machine Deployment (Ubuntu Server + Nginx)

This guide documents the exact, repeatable steps to deploy the **Login Monitor Service** on an Ubuntu Virtual Machine behind an **Nginx Reverse Proxy**, fulfilling all requirements for **Stage 1 (Checkpoint 1)** of CET 322.

---

## 1. System Architecture & Components
* **Operating System:** Ubuntu Server 24.04 LTS (x86_64) on VirtualBox.
* **Component 1 (Web Application & API):** Python Flask app served using production-grade WSGI server (`gunicorn`).
* **Component 2 (Data Store):** SQLite relational database (`logins.db`).
* **Reverse Proxy:** Nginx listening on port 80 forwarding requests to `127.0.0.1:5000`.
* **Firewall:** UFW allowing only SSH (`22/tcp`) and HTTP (`80/tcp`).

---

## 2. VirtualBox Port Forwarding Setup
In VirtualBox (**VM Settings → Network → Adapter 1 (NAT) → Port Forwarding**), add:
* **SSH:** Host Port `2222` → Guest Port `22`
* **HTTP (Nginx):** Host Port `8080` → Guest Port `80`

Or via CLI:
```bash
VBoxManage modifyvm "cloud-vm" --natpf1 "ssh,tcp,,2222,,22"
VBoxManage modifyvm "cloud-vm" --natpf1 "http,tcp,,8080,,80"
```

---

## 3. Automated Deployment (Recommended)
Clone the repository inside the VM and run `deploy_vm.sh` (works for any VM username via `$USER`):
```bash
git clone https://github.com/Nader11-hub/Cloud_project.git
cd Cloud_project
chmod +x deploy_vm.sh
./deploy_vm.sh
```

---

## 4. Manual Step-by-Step Setup

### Step 1: Update Packages & Install Dependencies
```bash
sudo apt-get update -y
sudo apt-get install -y nginx python3 python3-pip python3-venv sqlite3 curl git ufw libpq-dev
```

### Step 2: Copy Application Files
```bash
sudo mkdir -p /var/www/login-monitor
sudo chown -R "$USER":"$USER" /var/www/login-monitor
cp app.py requirements.txt /var/www/login-monitor/
cd /var/www/login-monitor
```

### Step 3: Python Virtual Environment & Requirements
```bash
python3 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt
```

### Step 4: Configure Systemd Service
Create `/etc/systemd/system/login-monitor.service` (replace `<your-vm-user>` with `$USER`):
```ini
[Unit]
Description=Login Monitor Gunicorn Service
After=network.target

[Service]
User=<your-vm-user>
Group=www-data
WorkingDirectory=/var/www/login-monitor
Environment="PATH=/var/www/login-monitor/venv/bin"
Environment="DATA_DIR=/var/www/login-monitor/data"
Environment="TRUST_PROXY=true"
ExecStart=/var/www/login-monitor/venv/bin/gunicorn --workers 2 --bind 127.0.0.1:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```
Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now login-monitor
```

### Step 5: Configure Nginx Reverse Proxy & UFW Firewall
Create `/etc/nginx/sites-available/login-monitor`:
```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```
Enable site, restart Nginx, and enable UFW:
```bash
sudo ln -sf /etc/nginx/sites-available/login-monitor /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo systemctl restart nginx
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw --force enable
```

---

## 5. Verification & Testing

### Test 1: From Host Browser
Open on your host browser:
```
http://localhost:8080
```

### Test 2: CLI Healthcheck
```bash
curl -s http://localhost:8080/healthz
# {"db":"sqlite","service":"login-monitor","status":"healthy"}
```
