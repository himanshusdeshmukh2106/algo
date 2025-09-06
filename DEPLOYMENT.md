# 🚀 Deployment Guide

This guide covers deploying the NIFTY 50 Algorithmic Trading System to production environments.

## 📋 Pre-deployment Checklist

### ✅ System Requirements
- [ ] **Server**: Linux Ubuntu 20.04+ or CentOS 8+ (recommended)
- [ ] **CPU**: Minimum 4 cores, 8+ cores recommended
- [ ] **RAM**: Minimum 8GB, 16GB+ recommended  
- [ ] **Storage**: 100GB+ SSD for database and logs
- [ ] **Network**: Stable internet with low latency to exchanges

### ✅ Dependencies
- [ ] **Python 3.8+** installed
- [ ] **PostgreSQL 12+** installed and configured
- [ ] **Nginx** for reverse proxy (recommended)
- [ ] **Redis** for caching (optional but recommended)
- [ ] **Docker** (if using containerized deployment)

### ✅ Security
- [ ] **Firewall** configured (only necessary ports open)
- [ ] **SSL certificates** for HTTPS
- [ ] **Environment variables** securely configured
- [ ] **Database** access properly restricted
- [ ] **API keys** stored securely

## 🐧 Linux Production Setup

### 1. System Preparation

```bash
# Update system packages
sudo apt update && sudo apt upgrade -y

# Install required packages
sudo apt install -y python3.8 python3.8-venv python3-pip postgresql postgresql-contrib nginx redis-server

# Install build tools for Python packages
sudo apt install -y build-essential python3.8-dev libpq-dev

# Create application user
sudo useradd -m -s /bin/bash trading
sudo usermod -aG sudo trading
```

### 2. PostgreSQL Setup

```bash
# Switch to postgres user
sudo -u postgres psql

# Create database and user
CREATE DATABASE nifty_trading_prod;
CREATE USER trading_user WITH ENCRYPTED PASSWORD 'secure_password_here';
GRANT ALL PRIVILEGES ON DATABASE nifty_trading_prod TO trading_user;
ALTER USER trading_user CREATEDB;
\q

# Configure PostgreSQL for production
sudo nano /etc/postgresql/12/main/postgresql.conf
```

**PostgreSQL Configuration (`postgresql.conf`):**
```ini
# Connection settings
listen_addresses = 'localhost'
port = 5432
max_connections = 100

# Memory settings (adjust based on your RAM)
shared_buffers = 256MB
effective_cache_size = 1GB
work_mem = 4MB
maintenance_work_mem = 64MB

# Logging
log_destination = 'stderr'
logging_collector = on
log_directory = 'pg_log'
log_filename = 'postgresql-%Y-%m-%d_%H%M%S.log'
log_statement = 'all'
log_min_duration_statement = 1000

# Security
ssl = on
```

### 3. Application Deployment

```bash
# Switch to trading user
sudo su - trading

# Clone repository
git clone https://github.com/himanshusdeshmukh2106/algo.git
cd algo

# Create virtual environment
python3.8 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install production WSGI server
pip install uvicorn[standard] gunicorn

# Copy environment configuration
cp .env.example .env
nano .env  # Configure production settings
```

**Production Environment (`.env`):**
```env
# Database (Production)
DATABASE_URL=postgresql://trading_user:secure_password@localhost:5432/nifty_trading_prod
DB_HOST=localhost
DB_PORT=5432
DB_NAME=nifty_trading_prod
DB_USER=trading_user
DB_PASSWORD=secure_password_here

# Application (Production)
APP_HOST=127.0.0.1
APP_PORT=8000
DEBUG=false
LOG_LEVEL=INFO

# Security
JWT_SECRET_KEY=generate_strong_secret_key_here
ALLOWED_HOSTS=your-domain.com,api.your-domain.com

# Trading (Production)
MAX_POSITION_SIZE=500000
DAILY_LOSS_LIMIT=50000
CAPITAL=5000000

# Monitoring
ENABLE_METRICS=true
METRICS_PORT=8001

# Alerts
ENABLE_EMAIL_ALERTS=true
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
EMAIL_USERNAME=alerts@your-domain.com
EMAIL_PASSWORD=your_app_password
ALERT_EMAIL=trading@your-domain.com
```

### 4. Database Initialization

```bash
# Initialize database schema
python scripts/init_db.py

# Verify database setup
python -c "from app.database.connection import get_db_connection; print('Database connection successful')"
```

## 🔧 Process Management with Systemd

### 1. Create Service File

```bash
sudo nano /etc/systemd/system/nifty-trading.service
```

**Service Configuration:**
```ini
[Unit]
Description=NIFTY 50 Trading System
After=network.target postgresql.service
Requires=postgresql.service

[Service]
Type=exec
User=trading
Group=trading
WorkingDirectory=/home/trading/algo
Environment=PATH=/home/trading/algo/venv/bin
ExecStart=/home/trading/algo/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 4
ExecReload=/bin/kill -HUP $MAINPID
KillMode=mixed
TimeoutStopSec=5
PrivateTmp=true
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### 2. Enable and Start Service

```bash
# Reload systemd
sudo systemctl daemon-reload

# Enable service to start on boot
sudo systemctl enable nifty-trading

# Start service
sudo systemctl start nifty-trading

# Check status
sudo systemctl status nifty-trading

# View logs
sudo journalctl -u nifty-trading -f
```

## 🌐 Nginx Reverse Proxy

### 1. Nginx Configuration

```bash
sudo nano /etc/nginx/sites-available/nifty-trading
```

**Nginx Configuration:**
```nginx
server {
    listen 80;
    server_name your-domain.com api.your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com api.your-domain.com;

    # SSL Configuration
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # Security Headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload";

    # Rate Limiting
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
    limit_req zone=api burst=20 nodelay;

    # Main Application
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket support
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    # Static files (if any)
    location /static {
        alias /home/trading/algo/static;
        expires 30d;
        add_header Cache-Control "public, no-transform";
    }

    # Health check endpoint
    location /health {
        proxy_pass http://127.0.0.1:8000/api/system/health;
        access_log off;
    }

    # Metrics endpoint (restrict access)
    location /metrics {
        proxy_pass http://127.0.0.1:8001;
        allow 127.0.0.1;
        allow your.monitoring.ip;
        deny all;
    }
}
```

### 2. Enable Site

```bash
# Enable site
sudo ln -s /etc/nginx/sites-available/nifty-trading /etc/nginx/sites-enabled/

# Test configuration
sudo nginx -t

# Restart Nginx
sudo systemctl restart nginx

# Enable Nginx to start on boot
sudo systemctl enable nginx
```

## 🔐 SSL Certificate with Let's Encrypt

```bash
# Install Certbot
sudo apt install certbot python3-certbot-nginx

# Obtain SSL certificate
sudo certbot --nginx -d your-domain.com -d api.your-domain.com

# Test auto-renewal
sudo certbot renew --dry-run

# Set up automatic renewal (runs twice daily)
sudo crontab -e
# Add line:
0 12 * * * /usr/bin/certbot renew --quiet
```

## 📊 Monitoring and Logging

### 1. Log Management

```bash
# Create log directory
sudo mkdir -p /var/log/nifty-trading
sudo chown trading:trading /var/log/nifty-trading

# Configure log rotation
sudo nano /etc/logrotate.d/nifty-trading
```

**Log Rotation Configuration:**
```
/var/log/nifty-trading/*.log {
    daily
    missingok
    rotate 52
    compress
    delaycompress
    notifempty
    create 644 trading trading
    postrotate
        systemctl reload nifty-trading
    endscript
}
```

### 2. System Monitoring

**Install monitoring tools:**
```bash
# System monitoring
sudo apt install htop iotop nethogs

# Application monitoring
pip install psutil

# Database monitoring
sudo apt install postgresql-contrib
```

**Create monitoring script (`scripts/monitor.py`):**
```python
#!/usr/bin/env python3
"""Production monitoring script"""

import psutil
import requests
import time
import logging

def check_system_resources():
    """Check system resources"""
    cpu_percent = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    
    if cpu_percent > 80:
        logging.warning(f"High CPU usage: {cpu_percent}%")
    
    if memory.percent > 85:
        logging.warning(f"High memory usage: {memory.percent}%")
    
    if disk.percent > 90:
        logging.warning(f"Low disk space: {disk.percent}% used")

def check_application_health():
    """Check application health"""
    try:
        response = requests.get("http://localhost:8000/api/system/health", timeout=10)
        if response.status_code != 200:
            logging.error(f"Health check failed: {response.status_code}")
    except requests.RequestException as e:
        logging.error(f"Application unreachable: {e}")

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('/var/log/nifty-trading/monitor.log'),
            logging.StreamHandler()
        ]
    )
    
    while True:
        check_system_resources()
        check_application_health()
        time.sleep(300)  # Check every 5 minutes
```

**Add to crontab for automatic monitoring:**
```bash
# Add monitoring script to crontab
crontab -e
# Add line:
*/5 * * * * /home/trading/algo/venv/bin/python /home/trading/algo/scripts/monitor.py
```

## 🔄 Backup Strategy

### 1. Database Backup

```bash
# Create backup script
nano /home/trading/scripts/backup_db.sh
```

**Backup Script:**
```bash
#!/bin/bash
BACKUP_DIR="/home/trading/backups"
DATE=$(date +"%Y%m%d_%H%M%S")
DB_NAME="nifty_trading_prod"

# Create backup directory
mkdir -p $BACKUP_DIR

# Database backup
pg_dump $DB_NAME > $BACKUP_DIR/db_backup_$DATE.sql

# Compress backup
gzip $BACKUP_DIR/db_backup_$DATE.sql

# Remove backups older than 30 days
find $BACKUP_DIR -name "db_backup_*.sql.gz" -type f -mtime +30 -delete

echo "Backup completed: $BACKUP_DIR/db_backup_$DATE.sql.gz"
```

**Make executable and schedule:**
```bash
chmod +x /home/trading/scripts/backup_db.sh

# Add to crontab (daily backup at 2 AM)
crontab -e
# Add line:
0 2 * * * /home/trading/scripts/backup_db.sh
```

### 2. Application Backup

```bash
# Create application backup script
nano /home/trading/scripts/backup_app.sh
```

**Application Backup Script:**
```bash
#!/bin/bash
BACKUP_DIR="/home/trading/backups/app"
DATE=$(date +"%Y%m%d_%H%M%S")
APP_DIR="/home/trading/algo"

# Create backup directory
mkdir -p $BACKUP_DIR

# Backup configuration and logs
tar -czf $BACKUP_DIR/app_backup_$DATE.tar.gz \
    --exclude='venv' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='.git' \
    $APP_DIR

# Remove old backups
find $BACKUP_DIR -name "app_backup_*.tar.gz" -type f -mtime +7 -delete

echo "Application backup completed: $BACKUP_DIR/app_backup_$DATE.tar.gz"
```

## 🚨 Disaster Recovery

### 1. System Recovery Plan

**Complete system failure recovery:**
```bash
# 1. Restore from latest system backup
# 2. Reinstall dependencies
sudo apt update
sudo apt install -y python3.8 python3.8-venv postgresql nginx

# 3. Restore application
cd /home/trading
tar -xzf backups/app/app_backup_latest.tar.gz

# 4. Restore database
createdb nifty_trading_prod
gunzip -c backups/db_backup_latest.sql.gz | psql nifty_trading_prod

# 5. Restart services
sudo systemctl start postgresql nginx nifty-trading
```

### 2. Data Recovery Procedures

**Database corruption recovery:**
```bash
# 1. Stop application
sudo systemctl stop nifty-trading

# 2. Backup current state (if possible)
pg_dump nifty_trading_prod > corrupted_db_backup.sql

# 3. Drop and recreate database
dropdb nifty_trading_prod
createdb nifty_trading_prod

# 4. Restore from latest good backup
gunzip -c backups/db_backup_latest.sql.gz | psql nifty_trading_prod

# 5. Restart application
sudo systemctl start nifty-trading
```

## 📈 Performance Optimization

### 1. Database Optimization

**PostgreSQL tuning for trading workload:**
```sql
-- Optimize for trading data
CREATE INDEX CONCURRENTLY idx_candles_symbol_time ON candles(symbol, timestamp);
CREATE INDEX CONCURRENTLY idx_trades_created_at ON trades(created_at);
CREATE INDEX CONCURRENTLY idx_signals_timestamp ON signals(timestamp);

-- Analyze tables regularly
ANALYZE candles;
ANALYZE trades;
ANALYZE signals;
```

### 2. Application Optimization

**Gunicorn configuration (`gunicorn.conf.py`):**
```python
# Gunicorn configuration for production
bind = "127.0.0.1:8000"
workers = 4
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
max_requests = 1000
max_requests_jitter = 50
preload_app = True
timeout = 120
keepalive = 5

# Logging
accesslog = "/var/log/nifty-trading/access.log"
errorlog = "/var/log/nifty-trading/error.log"
loglevel = "info"

# Performance
worker_tmp_dir = "/dev/shm"
```

**Start with Gunicorn:**
```bash
# Update systemd service to use Gunicorn
sudo nano /etc/systemd/system/nifty-trading.service

# Change ExecStart line to:
ExecStart=/home/trading/algo/venv/bin/gunicorn app.main:app -c gunicorn.conf.py
```

## 🔍 Troubleshooting

### Common Issues

**1. Application won't start:**
```bash
# Check logs
sudo journalctl -u nifty-trading -n 50
tail -f /var/log/nifty-trading/error.log

# Check configuration
python -m app.main --check-config
```

**2. Database connection issues:**
```bash
# Test database connection
psql -h localhost -U trading_user -d nifty_trading_prod -c "SELECT 1;"

# Check PostgreSQL status
sudo systemctl status postgresql
sudo tail -f /var/log/postgresql/postgresql-12-main.log
```

**3. High memory usage:**
```bash
# Check process memory usage
ps aux --sort=-%mem | head -20

# Monitor application memory
python -c "
import psutil
for p in psutil.process_iter(['pid', 'name', 'memory_percent']):
    if 'python' in p.info['name']:
        print(f'{p.info[\"pid\"]}: {p.info[\"name\"]} - {p.info[\"memory_percent\"]:.2f}%')
"
```

### Emergency Procedures

**Emergency shutdown:**
```bash
# Stop trading immediately
curl -X POST http://localhost:8000/api/strategies/stop

# Stop application
sudo systemctl stop nifty-trading

# Check for any remaining positions
python scripts/emergency_check.py
```

**Quick restart:**
```bash
# Restart application only
sudo systemctl restart nifty-trading

# Restart all services
sudo systemctl restart postgresql nginx nifty-trading
```

## 📞 Production Support

### Monitoring Checklist (Daily)
- [ ] Check application logs for errors
- [ ] Verify database performance
- [ ] Monitor system resources (CPU, RAM, disk)
- [ ] Check trading strategy performance
- [ ] Verify backup completion
- [ ] Review security logs

### Weekly Tasks
- [ ] Update system packages
- [ ] Rotate and compress logs  
- [ ] Review trading performance metrics
- [ ] Test backup restoration procedure
- [ ] Update API keys if needed

### Monthly Tasks
- [ ] Full system backup
- [ ] Security audit
- [ ] Performance optimization review
- [ ] Update documentation
- [ ] Disaster recovery test

---

**Remember**: Always test deployment procedures in a staging environment before applying to production! 🚀