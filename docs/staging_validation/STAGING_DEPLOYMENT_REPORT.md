# Staging Deployment Execution & Native Deployment Setup Plan
## Athlete Management Platform | Staging Acceptance Validation

**Assessment Date:** 2026-11-27T07:24:00Z  
**Release Target:** `v1.0.0-rc1` (Commit `49698ea`)  
**Deployment Execution Status:** **HALTED (STOP CONDITION TRIGGERED — NO STAGING HOST)**  

---

## 1. Deployment Execution Status

As determined in the Staging Readiness Audit (`STAGING_READINESS_REPORT.md`), no dedicated staging server exists. Per Stage 2 and Stage 3 non-negotiable instructions:
> *"If staging infrastructure does not exist, STOP before deployment. Do not assume the development machine is a staging server. Do not deploy to a simulated environment."*

Consequently, automated deployment steps to external servers were safely halted. The following document provides the complete, authoritative native deployment setup plan for when staging infrastructure is allocated.

---

## 2. Target Staging System Architecture (Host-Native, Zero-Docker)

```
                 Internet / Staging Clients (VPN or Allowlisted IP)
                                      │
                                      ▼ [HTTPS :443 / TLS 1.3]
                        ┌───────────────────────────────┐
                        │      Nginx Reverse Proxy      │
                        │  TLS Termination, Rate Limit  │
                        │   Static Asset Cache (/dist)  │
                        └───────────────┬───────────────┘
                                        │
                    ┌───────────────────┴───────────────────┐
                    │ Proxy Pass (http://127.0.0.1:8000)    │ Serve Static Files (/dist)
                    ▼                                       ▼
    ┌───────────────────────────────┐       ┌───────────────────────────────┐
    │     Uvicorn ASGI Daemon       │       │    Vite Production Bundle     │
    │   FastAPI App (Python 3.11)   │       │   React 18 + Tailwind CSS     │
    │  Systemd: athlete-staging.service     │   index.html, JS/CSS Chunks   │
    └───────────────┬───────────────┘       └───────────────────────────────┘
                    │
                    ▼ [Unix Socket / 127.0.0.1:5432]
    ┌───────────────────────────────┐
    │   PostgreSQL 18 DB Instance   │
    │    Database: athlete_mgmt_stg │
    │    User: athlete_staging      │
    └───────────────────────────────┘
```

---

## 3. Host Specifications & Operating System Requirements

### Hardware Sizing (Staging Tier)
- **Compute:** 4 vCPU (x86_64 AMD64 architecture).
- **Memory:** 8 GB RAM (minimum 4 GB committed to OS/FastAPI, 2 GB allocated to PostgreSQL `shared_buffers`).
- **Disk:** 50 GB NVMe SSD with ext4 filesystem.
- **Network:** 1 Gbps NIC, static public IP address.

### Operating System & Core Runtimes
- **Primary Recommendation:** Ubuntu 22.04 LTS or 24.04 LTS (x86_64).
- **Secondary Option:** Windows Server 2022 Datacenter (via NSSM service supervisor).
- **Python Runtime:** Python 3.11.9 (standard CPython, isolated virtualenv).
- **Node.js Runtime (Build phase only):** Node.js v20.x or v22.x LTS, npm v10+.
- **Database Engine:** PostgreSQL 18.0 (native community packages).
- **Web Server:** Nginx 1.24+ with OpenSSL 3.0+ (TLS 1.3 support).

---

## 4. Step-by-Step Staging Setup Procedure

### Step 1: System Provisioning & User Creation
```bash
# Update base system packages
sudo apt update && sudo apt upgrade -y

# Create unprivileged system user for the platform
sudo useradd --system --shell /bin/bash --create-home --home-dir /opt/athlete-management athlete

# Install required build tools and libraries
sudo apt install -y python3.11 python3.11-venv python3.11-dev build-essential libpq-dev nginx curl git openssl
```

### Step 2: PostgreSQL 18 Database Setup & Hardening
```bash
# Add official PostgreSQL repository for PG 18
sudo sh -c 'echo "deb http://apt.postgresql.org/pub/repos/apt $(lsb_release -cs)-pgdg main" > /etc/apt/sources.list.d/pgdg.list'
curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc | sudo gpg --dearmor -o /etc/apt/trusted.gpg.d/postgresql.gpg
sudo apt update && sudo apt install -y postgresql-18

# Switch to postgres user and create staging database & restricted user
sudo -u postgres psql <<EOF
CREATE DATABASE athlete_mgmt_staging;
CREATE USER athlete_staging WITH ENCRYPTED PASSWORD '<GENERATE_SECURE_PASSWORD>';
GRANT ALL PRIVILEGES ON DATABASE athlete_mgmt_staging TO athlete_staging;
ALTER DATABASE athlete_mgmt_staging OWNER TO athlete_staging;
\c athlete_mgmt_staging
GRANT ALL ON SCHEMA public TO athlete_staging;
EOF
```

### Step 3: Application Code & Virtual Environment Setup
```bash
# Switch to athlete application user
sudo -u athlete -i
cd /opt/athlete-management

# Clone release candidate branch
git clone --branch feature/platform-transformation https://github.com/NANDANS26/Athlete-Management.git app
cd app
git checkout 49698ea

# Initialize isolated Python 3.11 virtual environment
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -r backend/requirements.txt
```

### Step 4: Staging Environment Configuration (`.env`)
```bash
# Copy and populate secure staging configuration from template
cp .env.production.example .env

# Generate secure 64-character hex secrets
SECRET_KEY=$(openssl rand -hex 32)
JWT_SECRET=$(openssl rand -hex 32)
METRICS_TOKEN=$(openssl rand -hex 16)

# Edit .env with staging values
cat <<EOF > .env
ENVIRONMENT=staging
DEBUG=False
APP_NAME=Athlete Management Platform (Staging)
SECRET_KEY=${SECRET_KEY}
JWT_SECRET_KEY=${JWT_SECRET}
DATABASE_URL=postgresql://athlete_staging:<PASSWORD>@localhost:5432/athlete_mgmt_staging
CORS_ORIGINS=["https://<STAGING_FQDN>"]
METRICS_ENABLED=True
METRICS_HTTP_AUTH_TOKEN=${METRICS_TOKEN}
METRICS_ALLOWED_IPS=["127.0.0.1","<PROMETHEUS_SCRAPE_IP>"]
EOF
chmod 600 .env
```

### Step 5: Database Migrations
```bash
# Apply full migration suite up to head (e7f8a91b2c3d)
alembic upgrade head

# Verify table count (must equal 53 tables)
python -c "from backend.app.database.session import SessionLocal; from sqlalchemy import text; db=SessionLocal(); print('Tables:', db.execute(text(\"SELECT count(*) FROM information_schema.tables WHERE table_schema='public';\")).scalar()); db.close()"
```

### Step 6: Frontend Compilation
```bash
# Install Node dependencies and compile production assets
npm ci
npm run build

# Verify build output
ls -la dist/
```

### Step 7: Systemd Service Configuration
Create `/etc/systemd/system/athlete-staging.service`:
```ini
[Unit]
Description=Athlete Management Platform Staging API
After=network.target postgresql.service
Requires=postgresql.service

[Service]
Type=simple
User=athlete
Group=athlete
WorkingDirectory=/opt/athlete-management/app
EnvironmentFile=/opt/athlete-management/app/.env
ExecStart=/opt/athlete-management/app/.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 4 --proxy-headers --forwarded-allow-ips='127.0.0.1'
Restart=always
RestartSec=5s
KillMode=mixed
TimeoutStopSec=30s
LimitNOFILE=65535

[Install]
WantedBy=multi-user.target
```

Enable and start the service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable athlete-staging.service
sudo systemctl start athlete-staging.service
sudo systemctl status athlete-staging.service
```

### Step 8: Nginx Reverse Proxy & TLS Configuration

Choose **one** of the two valid TLS provisioning models below:
- **Option A — Publicly Registered DNS Hostname (Let's Encrypt / Public CA):**
  Use a real public DNS hostname (e.g., `staging.example.com`) resolvable via public DNS and issue certificates via Certbot / Let's Encrypt ACME (`/etc/letsencrypt/live/<PUBLIC_STAGING_FQDN>/...`).
- **Option B — Internal-Only Hostname (Private / Enterprise CA):**
  Let's Encrypt **cannot** issue certificates for `.internal` or private-only domains. If using an internal hostname (e.g., `staging.athlete-management.internal`), issue and install certificates signed by an organizational Private Certificate Authority (`/etc/ssl/private-ca/<INTERNAL_FQDN>/...`) and distribute the Private CA root certificate to staging clients.

Create `/etc/nginx/sites-available/athlete-staging`:
```nginx
server {
    listen 80;
    server_name <STAGING_FQDN>;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name <STAGING_FQDN>;

    # Option A (Public FQDN + Let's Encrypt):
    # ssl_certificate /etc/letsencrypt/live/<STAGING_FQDN>/fullchain.pem;
    # ssl_certificate_key /etc/letsencrypt/live/<STAGING_FQDN>/privkey.pem;
    # Option B (Internal FQDN + Private CA):
    ssl_certificate /etc/ssl/private-ca/<STAGING_FQDN>/fullchain.pem;
    ssl_certificate_key /etc/ssl/private-ca/<STAGING_FQDN>/privkey.pem;

    ssl_protocols TLSv1.3 TLSv1.2;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # Security Headers
    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options DENY always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;

    # Static Frontend
    root /opt/athlete-management/app/dist;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    # API Reverse Proxy
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 10s;
        proxy_read_timeout 60s;
    }

    # Protected Metrics (Defense-in-depth: Nginx IP allowlist + App Bearer/X-Metrics-Token + App IP check)
    location /metrics {
        allow 127.0.0.1;
        allow <PROMETHEUS_SCRAPE_IP>;
        deny all;

        proxy_pass http://127.0.0.1:8000/metrics;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass_header Authorization;
        proxy_pass_header X-Metrics-Token;
    }
}
```

Enable site and restart Nginx:
```bash
sudo ln -s /etc/nginx/sites-available/athlete-staging /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

---

## 5. Security & Firewall Rules (UFW)
```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
# Restrict SSH strictly to trusted admin/VPN CIDR (never open 22/tcp globally)
sudo ufw allow from <TRUSTED_ADMIN_CIDR> to any port 22 proto tcp
sudo ufw allow 80/tcp      # HTTP redirect / ACME challenge (if using Option A public DNS)
sudo ufw allow 443/tcp     # HTTPS Staging Traffic
sudo ufw enable
```

---

## 6. Approvals & Actions Required from Project Owner

To execute this native deployment setup:
1. **Host Allocation:** Allocate an Ubuntu 22.04 or 24.04 instance per Section 3.
2. **Access Provisioning:** Provide SSH public key access for deployment engineer.
3. **DNS Assignment:** Map staging domain to the provisioned host public IP.
4. **Secret Approval:** Approve generation and storage of staging secrets.
