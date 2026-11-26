# PHASE 6 NATIVE DEPLOYMENT GUIDE
## Host-Native Production Deployment Manual (Zero Docker)
### Athlete Management Platform

This document describes how to deploy, manage, and maintain the Athlete Management Platform directly on bare metal or virtual machine hosts running Linux (Ubuntu/Debian/RHEL) or Windows Server without any container engine.

---

## 1. Prerequisites and Host Requirements

### System Requirements
- **Operating System:** Linux (Ubuntu 22.04 LTS+, Debian 12+, RHEL 9+) or Windows Server 2022+ / Windows 11.
- **Python:** Python 3.11.x with `pip` and `venv`.
- **Node.js:** Node.js 20.x or 22.x LTS with `npm`.
- **Database:** PostgreSQL 16+ or 18 natively installed and running.
- **Reverse Proxy:** Nginx 1.22+ or Caddy 2.x for TLS termination and static SPA serving.

---

## 2. Directory Layout & Setup

Recommended installation directory on Linux: `/opt/athlete-management`  
On Windows: `D:\AthleteManagement` or `C:\Services\AthleteManagement`

```
/opt/athlete-management/
├── backend/
│   ├── .venv/                      # Isolated virtual environment
│   ├── .env                        # Production configuration
│   ├── app/
│   ├── ml/artifacts/               # champion_model_v2.joblib
│   └── requirements.txt
├── dist/                           # Built frontend static distribution
├── scripts/
│   ├── verify_native_environment.py
│   ├── run_production_backend.py
│   ├── migrate.py
│   └── health_check.py
└── deploy/native/
    ├── systemd/
    ├── windows/
    └── nginx/
```

### Step 1: Clone and Prepare Virtual Environment
```bash
cd /opt/athlete-management
python3.11 -m venv backend/.venv
source backend/.venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -r backend/requirements.txt
```

### Step 2: Configure Environment Variables
Copy the template and supply real production secrets:
```bash
cp backend/.env.example backend/.env
chmod 600 backend/.env
```
Ensure the following parameters are populated:
```ini
ENVIRONMENT=production
DEBUG=False
SECRET_KEY=generate_at_least_32_random_bytes_hex_or_base64
DATABASE_URL=postgresql://athlete_prod_user:SecurePassword@127.0.0.1:5432/athlete_mgmt
CORS_ORIGINS=["https://athlete.yourdomain.com"]
ALLOWED_HOSTS=["athlete.yourdomain.com", "127.0.0.1"]
LOG_FORMAT=json
LOG_LEVEL=INFO
METRICS_ENABLED=True
METRICS_HTTP_AUTH_TOKEN=generate_secure_random_scrape_token
METRICS_ALLOWED_IPS=["127.0.0.1", "10.0.0.15"]
```

### Step 3: Execute Pre-Flight and Migrations
Always verify and migrate out-of-process before starting the web server:
```bash
# Verify environment health
backend/.venv/bin/python scripts/verify_native_environment.py

# Run Alembic migrations
backend/.venv/bin/python scripts/migrate.py --upgrade
```

### Step 4: Build Frontend Assets
```bash
npm ci
npm run build
# Built files land in /opt/athlete-management/dist
```

---

## 3. Linux Deployment (systemd & Nginx)

### 3.1. Install Systemd Backend Service
Copy the provided unit template to `/etc/systemd/system/`:
```bash
sudo cp deploy/native/systemd/athlete-backend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable athlete-backend
sudo systemctl start athlete-backend
sudo systemctl status athlete-backend
```

### 3.2. Configure Nginx Reverse Proxy
Copy the Nginx configuration template:
```bash
sudo cp deploy/native/nginx/athlete-management.conf /etc/nginx/sites-available/athlete.conf
sudo ln -s /etc/nginx/sites-available/athlete.conf /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 3.3. SSL/TLS Certificate Setup (Let's Encrypt)
```bash
sudo certbot --nginx -d athlete.yourdomain.com
```

---

## 4. Windows Host Deployment (PowerShell & Native Services)

For Windows Server environments, process supervision can be managed using either NSSM or native Scheduled Tasks.

### 4.1. Pre-Flight Verification
Open an administrative PowerShell prompt:
```powershell
Set-Location "D:\AthleteManagement"
& "backend\.venv\Scripts\python.exe" scripts\verify_native_environment.py
```

### 4.2. Database Migration Check
```powershell
.\scripts\migrate.ps1 -Action upgrade
```

### 4.3. Installing Service
Use the provided service management script:
```powershell
# Installs service as Windows Service via NSSM or Task Scheduler
.\deploy\native\windows\athlete-backend-service.ps1 -Action install

# Start the service
.\deploy\native\windows\athlete-backend-service.ps1 -Action start

# Verify status
.\deploy\native\windows\athlete-backend-service.ps1 -Action status
```

---

## 5. Health Probing and Maintenance

### Probing Backend Health
```bash
# Check liveness and readiness
python scripts/health_check.py --base-url http://127.0.0.1:8000

# Probe with metrics verification
python scripts/health_check.py --base-url http://127.0.0.1:8000 --check-metrics --metrics-token <METRICS_HTTP_AUTH_TOKEN>
```

### Restarting Services Gracefully
On Linux:
```bash
sudo systemctl restart athlete-backend
```
On Windows:
```powershell
.\deploy\native\windows\athlete-backend-service.ps1 -Action restart
```

### Log Inspection
On Linux (Journald JSON output):
```bash
sudo journalctl -u athlete-backend -f -o cat
```
On Windows:
Inspect standard event logs or configured log redirection directory.
