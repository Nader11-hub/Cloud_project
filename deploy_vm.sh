#!/usr/bin/env bash
set -e

APP_USER="${SUDO_USER:-$USER}"
APP_DIR="/var/www/login-monitor"
ENV_FILE="/etc/login-monitor.env"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== [1/6] Updating packages and installing Nginx, Python3, Git, UFW ==="
sudo apt-get update -y
sudo apt-get install -y nginx python3 python3-pip python3-venv sqlite3 curl git ufw libpq-dev openssl

echo "=== [2/6] Creating application directory and copying source files ==="
sudo mkdir -p "$APP_DIR"
sudo chown -R "$APP_USER":"$APP_USER" "$APP_DIR"

if [ -f "$SCRIPT_DIR/app.py" ] && [ -f "$SCRIPT_DIR/requirements.txt" ]; then
    cp "$SCRIPT_DIR/app.py" "$APP_DIR/app.py"
    cp "$SCRIPT_DIR/requirements.txt" "$APP_DIR/requirements.txt"
else
    echo "Local app.py not found; cloning repository..."
    git clone https://github.com/Nader11-hub/Cloud_project.git /tmp/cloud_project_src
    cp /tmp/cloud_project_src/app.py "$APP_DIR/app.py"
    cp /tmp/cloud_project_src/requirements.txt "$APP_DIR/requirements.txt"
    rm -rf /tmp/cloud_project_src
fi

echo "=== [3/6] Setting up Python virtual environment from requirements.txt ==="
cd "$APP_DIR"
python3 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r "$APP_DIR/requirements.txt"

echo "=== [4/6] Creating Environment File & Systemd Service ==="
if [ ! -f "$ENV_FILE" ]; then
    GENERATED_KEY="$(openssl rand -hex 32)"
    sudo tee "$ENV_FILE" > /dev/null << EOF
SECRET_KEY=$GENERATED_KEY
ADMIN_USER=${ADMIN_USER:-admin}
ADMIN_PASS=${ADMIN_PASS:-cloud}
ANALYST_USER=${ANALYST_USER:-analyst}
ANALYST_PASS=${ANALYST_PASS:-view123}
TRUST_PROXY=true
DATA_DIR=$APP_DIR/data
EOF
    sudo chown "$APP_USER":www-data "$ENV_FILE"
    sudo chmod 640 "$ENV_FILE"
fi

sudo tee /etc/systemd/system/login-monitor.service > /dev/null << EOF
[Unit]
Description=Login Monitor Gunicorn Service
After=network.target

[Service]
User=$APP_USER
Group=www-data
WorkingDirectory=$APP_DIR
Environment="PATH=$APP_DIR/venv/bin"
EnvironmentFile=$ENV_FILE
ExecStart=$APP_DIR/venv/bin/gunicorn --workers 2 --bind 127.0.0.1:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
EOF

echo "=== [5/6] Configuring Nginx Reverse Proxy ==="
sudo tee /etc/nginx/sites-available/login-monitor > /dev/null << 'EOF'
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
EOF

sudo ln -sf /etc/nginx/sites-available/login-monitor /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

sudo systemctl daemon-reload
sudo systemctl enable login-monitor
sudo systemctl restart login-monitor
sudo systemctl restart nginx

echo "=== [6/6] Configuring UFW Firewall (ports 22 & 80 only) ==="
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw --force enable

echo "=== Deployment Completed Successfully! ==="
