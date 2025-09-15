# Deployment Guide

<cite>
**Referenced Files in This Document**   
- [setup.py](file://setup.py)
- [DEPLOYMENT.md](file://DEPLOYMENT.md)
- [ZERODHA_INTEGRATION_GUIDE.md](file://ZERODHA_INTEGRATION_GUIDE.md)
- [requirements.txt](file://requirements.txt)
- [.env.example](file://.env.example)
- [scripts/init_db.py](file://scripts/init_db.py)
- [app/main.py](file://app/main.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Development Environment Setup](#development-environment-setup)
3. [Production Environment Setup](#production-environment-setup)
4. [Zerodha API Integration](#zerodha-api-integration)
5. [Deployment Topologies](#deployment-topologies)
6. [Process Management](#process-management)
7. [Logging and Monitoring](#logging-and-monitoring)
8. [Security Hardening](#security-hardening)
9. [Backup and Disaster Recovery](#backup-and-disaster-recovery)
10. [24/7 Operations](#247-operations)
11. [Troubleshooting Guide](#troubleshooting-guide)

## Introduction

This deployment guide provides comprehensive instructions for setting up and running the NIFTY 50 Algorithmic Trading System in both development and production environments. The system is designed to detect consolidation patterns in NIFTY 50 stocks and execute trades through Zerodha's Kite API. This document covers the complete deployment lifecycle, from initial setup to ongoing operations, ensuring reliable and secure 24/7 trading operations.

The trading system consists of multiple components including market data services, pattern detection algorithms, risk management modules, and integration with Zerodha for order execution. Proper deployment requires careful configuration of dependencies, database connections, API credentials, and system parameters to ensure optimal performance and security.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L1-L50)

## Development Environment Setup

### Using setup.py for Initial Configuration

The trading system includes a comprehensive setup script that automates the initial configuration process. The `setup.py` script performs several critical setup steps to prepare the development environment.

```python
def main():
    """Main setup function"""
    try:
        print_banner()
        check_requirements()
        setup_virtual_environment()
        install_dependencies()
        setup_environment_file()
        setup_database()
        initialize_database()
        run_tests()
        print_next_steps()
    except KeyboardInterrupt:
        print("\n\n❌ Setup interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Setup failed with error: {e}")
        sys.exit(1)
```

The setup process begins with system requirement verification, checking for Python 3.8+, PostgreSQL, and Git. It then creates a virtual environment, installs dependencies from requirements.txt, sets up environment configuration from a template, creates and initializes the PostgreSQL database, and runs basic tests to verify the installation.

**Section sources**
- [setup.py](file://setup.py#L1-L265)

### Dependency Installation Process

The system relies on a comprehensive set of Python dependencies specified in requirements.txt. The setup.py script automatically installs these dependencies in the virtual environment. The installation process prioritizes using the virtual environment's pip to ensure isolation from system packages.

For manual installation outside the setup script, use the following command after activating the virtual environment:

```bash
pip install -r requirements.txt
```

The dependencies include critical packages for web API development (FastAPI, Uvicorn), database operations (SQLAlchemy, asyncpg), trading functionality (pandas, numpy), and Zerodha API integration (kiteconnect). Additional development dependencies are available for testing and debugging.

**Section sources**
- [setup.py](file://setup.py#L100-L130)
- [requirements.txt](file://requirements.txt)

### Database Configuration for Development

The setup process includes automated database configuration for development environments. The script prompts for a database name (default: nifty_trading) and creates the database using PostgreSQL's createdb command. It then initializes the database schema by executing the init_db.py script, which creates all necessary tables and relationships.

The database configuration is managed through environment variables in the .env file, which is created from the .env.example template. This approach separates configuration from code and allows for easy environment-specific settings.

**Section sources**
- [setup.py](file://setup.py#L180-L220)
- [scripts/init_db.py](file://scripts/init_db.py)

## Production Environment Setup

### Linux Server Preparation

For production deployment on Linux servers (Ubuntu 20.04+ or CentOS 8+), begin with system preparation:

```bash
# Update system packages
sudo apt update && sudo apt upgrade -y

# Install required packages
sudo apt install -y python3.8 python3.8-venv python3-pip postgresql postgresql-contrib nginx redis-server

# Install build tools for Python packages
sudo apt install -y build-essential python3.8-dev libpq-dev
```

Create a dedicated user for the trading application to follow the principle of least privilege. This user will own the application files and run the trading processes, minimizing potential security risks.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L50-L80)

### PostgreSQL Production Configuration

Configure PostgreSQL for production workloads with optimized settings for the trading system's database requirements:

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

Create a dedicated database and user with appropriate privileges, ensuring the user has CREATEDB permission for schema migrations and maintenance operations.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L90-L150)

### Application Deployment Configuration

Deploy the application using a production-grade WSGI server such as Gunicorn with Uvicorn workers for ASGI support. Configure the production environment variables in the .env file with appropriate settings for the production environment:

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
```

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L150-L250)

## Zerodha API Integration

### Prerequisites and Account Setup

To integrate with Zerodha's Kite API, you need an active Zerodha trading account and a Kite Connect subscription. Register at the Zerodha Developer Console to create an application and obtain your API Key and API Secret. Configure your application with the appropriate redirect URL for OAuth callback handling.

The integration supports both paper trading and live trading modes, allowing for thorough testing before deploying with real capital. Paper trading mode simulates trades without executing them in the live market, providing a safe environment for strategy validation.

**Section sources**
- [ZERODHA_INTEGRATION_GUIDE.md](file://ZERODHA_INTEGRATION_GUIDE.md#L1-L50)

### Configuration and Authentication

Configure Zerodha integration through environment variables in the .env file:

```bash
# Zerodha Configuration
ZERODHA_ENABLED=True
ZERODHA_API_KEY=your_api_key_here
ZERODHA_API_SECRET=your_api_secret_here
ZERODHA_ACCESS_TOKEN=your_access_token_here
ZERODHA_USER_ID=your_user_id_here
ZERODHA_PAPER_TRADING=True  # Set to False for live trading
```

For production environments, implement automated token generation using the OAuth flow to ensure uninterrupted trading operations. The access token has a limited lifespan and must be refreshed periodically to maintain the connection.

**Section sources**
- [ZERODHA_INTEGRATION_GUIDE.md](file://ZERODHA_INTEGRATION_GUIDE.md#L150-L200)

### Testing Integration

Verify the Zerodha integration using the provided API endpoints:

```bash
# Check integration status
curl http://localhost:8000/api/v1/zerodha/status

# Initialize integration
curl -X POST http://localhost:8000/api/v1/zerodha/initialize

# Test market data
curl http://localhost:8000/api/v1/zerodha/market-data/test?symbols=RELIANCE,TCS

# Test order management (Paper Trading)
curl http://localhost:8000/api/v1/zerodha/orders/test
```

Monitor the system logs during testing to ensure successful connection establishment and data retrieval. The web interface also provides integration status information and connectivity testing tools.

**Section sources**
- [ZERODHA_INTEGRATION_GUIDE.md](file://ZERODHA_INTEGRATION_GUIDE.md#L200-L250)

## Deployment Topologies

### Local Development Deployment

For local development, deploy the system on a developer workstation with the following configuration:

- Python virtual environment for dependency isolation
- Local PostgreSQL instance for database storage
- Development server (Uvicorn) with auto-reload
- In-memory caching or local Redis instance
- Direct access to Zerodha API for market data and paper trading

This topology allows for rapid development and testing of trading strategies with minimal infrastructure requirements.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L1-L50)

### Cloud VM Deployment

Deploy the system on cloud virtual machines (AWS EC2, Google Cloud, Azure) with the following architecture:

```mermaid
graph TB
subgraph "Cloud Infrastructure"
VM[Virtual Machine]
DB[(PostgreSQL)]
Cache[(Redis)]
end
VM --> DB
VM --> Cache
Client[Trading Client] --> VM
Exchange[Zerodha API] --> VM
style VM fill:#4CAF50,stroke:#388E3C
style DB fill:#2196F3,stroke:#1976D2
style Cache fill:#FF9800,stroke:#F57C00
```

**Diagram sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L50-L300)

Configure the VM with adequate resources (8+ CPU cores, 16GB+ RAM) to handle real-time market data processing and algorithmic trading. Use cloud provider services for automated backups, monitoring, and high availability.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L50-L300)

### Containerized (Docker) Deployment

For containerized deployment, create Docker images for the application and supporting services:

```dockerfile
FROM python:3.8-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Use Docker Compose to orchestrate the complete system:

```yaml
version: '3.8'
services:
  app:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://user:pass@db:5432/trading
    depends_on:
      - db
      - redis

  db:
    image: postgres:12
    environment:
      - POSTGRES_DB=trading
      - POSTGRES_USER=user
      - POSTGRES_PASSWORD=pass

  redis:
    image: redis:6
```

This approach provides consistent environments across development, staging, and production, with easy scaling and deployment.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L300-L400)

## Process Management

### Systemd Service Management

For Linux systems, use systemd to manage the trading application as a system service:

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

Enable the service to start automatically on system boot and configure automatic restarts on failure to ensure 24/7 operation.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L400-L450)

### PM2 Process Management

Alternatively, use PM2 for process management, especially in Node.js environments or when managing multiple Python applications:

```bash
# Install PM2
npm install -g pm2

# Start application
pm2 start "uvicorn app.main:app --host 127.0.0.1 --port 8000" --name "nifty-trading"

# Save process list
pm2 save

# Startup configuration
pm2 startup
```

PM2 provides advanced features like load balancing, monitoring, and zero-downtime reloads, making it suitable for high-availability trading systems.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L450-L500)

## Logging and Monitoring

### Centralized Logging Configuration

Configure comprehensive logging to capture system events, trading activities, and errors:

```python
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/nifty-trading/app.log'),
        logging.StreamHandler()
    ]
)
```

Implement log rotation to manage disk space usage and retain historical logs for auditing and troubleshooting. Configure different log levels for various components to balance detail and performance.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L500-L550)

### System Monitoring Setup

Implement system monitoring to track resource utilization and application health:

```python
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
```

Schedule regular monitoring checks via cron jobs and configure alerts for critical conditions that may affect trading operations.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L550-L600)

## Security Hardening

### Network Security Configuration

Secure the deployment with proper network configuration:

- Configure firewall rules to allow only necessary ports (HTTP/HTTPS, SSH)
- Use Nginx as a reverse proxy with SSL termination
- Implement rate limiting to prevent abuse
- Configure security headers (HSTS, XSS protection, frame protection)

```nginx
server {
    listen 443 ssl http2;
    server_name your-domain.com api.your-domain.com;

    # Security Headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload";

    # Rate Limiting
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
    limit_req zone=api burst=20 nodelay;
}
```

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L600-L650)

### Credential Management

Securely manage API credentials and sensitive information:

- Store credentials in environment variables, not in code
- Use strong, randomly generated secrets for JWT and other security tokens
- Implement regular credential rotation
- Restrict database user privileges to minimum required
- Use SSL/TLS for all database connections

Never commit credentials to version control and use .env files with appropriate gitignore rules.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L650-L700)

## Backup and Disaster Recovery

### Database Backup Strategy

Implement regular database backups to protect trading data:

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
```

Schedule daily backups via cron and store backups in multiple locations, including offsite storage, to protect against data center failures.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L700-L750)

### Application Backup and Recovery

Backup application configuration and critical data:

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
```

Document the complete recovery procedure, including steps to restore from backups in case of system failure or data corruption.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L750-L800)

## 24/7 Operations

### Automatic Restart and Health Checks

Ensure continuous operation with automatic restart mechanisms and health checks:

```ini
[Service]
Restart=always
RestartSec=10
HealthCheckInterval=30s
HealthCheckCommand=/usr/bin/curl -f http://localhost:8000/api/system/health || exit 1
```

Implement health check endpoints that verify database connectivity, market data availability, and system resources. Configure process managers to restart the application if health checks fail.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L800-L850)

### High Availability Considerations

For mission-critical trading operations, consider high availability configurations:

- Deploy multiple instances across different availability zones
- Use load balancers to distribute traffic
- Implement failover mechanisms for database and application
- Monitor system health and automatically route traffic to healthy instances

While the current system architecture is designed for single-instance deployment, these considerations are important for scaling to high-availability requirements.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L850-L900)

## Troubleshooting Guide

### Common Deployment Issues

#### Application Won't Start
```bash
# Check logs
sudo journalctl -u nifty-trading -n 50
tail -f /var/log/nifty-trading/error.log

# Check configuration
python -m app.main --check-config
```

Verify virtual environment activation, dependency installation, and configuration file correctness. Check database connectivity and ensure all required services are running.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L900-L950)

#### Database Connection Issues
```bash
# Test database connection
psql -h localhost -U trading_user -d nifty_trading_prod -c "SELECT 1;"

# Check PostgreSQL status
sudo systemctl status postgresql
sudo tail -f /var/log/postgresql/postgresql-12-main.log
```

Verify database service status, user privileges, connection parameters, and network connectivity. Check firewall rules that might block database connections.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L950-L1000)

#### High Memory Usage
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

Identify memory-intensive processes and investigate potential memory leaks. Consider optimizing data processing algorithms or increasing system memory if consistently high usage is observed.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L1000-L1050)

### Emergency Procedures

#### Emergency Shutdown
```bash
# Stop trading immediately
curl -X POST http://localhost:8000/api/strategies/stop

# Stop application
sudo systemctl stop nifty-trading

# Check for any remaining positions
python scripts/emergency_check.py
```

In emergency situations, immediately stop trading activities and application processes to prevent unintended trades. Verify all positions are closed and no pending orders exist.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L1050-L1100)

#### Quick Restart
```bash
# Restart application only
sudo systemctl restart nifty-trading

# Restart all services
sudo systemctl restart postgresql nginx nifty-trading
```

For non-critical issues, perform quick restarts of the application or all services to resolve transient problems while minimizing downtime.

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L1100-L1150)