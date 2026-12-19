# Alert Bot

A lightweight, self-hosted notification gateway that delivers
Grafana alerts to the Bale messenger.

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)
![Grafana](https://img.shields.io/badge/Grafana-Alerting-F46800)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero-success)

## Features

- Grafana webhook integration
- Bale messenger notifications
- Critical and warning alerts
- Resolved notifications
- Bearer token authentication
- Docker-based deployment
- Health check endpoint
- Container resource limits
- No external Python dependencies

## Architecture

    Prometheus / Loki
           |
        Grafana
           |
      HTTP Webhook
           |
       Alert Bot
           |
       Bale API
           |
       End User

## Requirements

- Docker and Docker Compose
- Grafana with alerting enabled
- Bale bot token
- Bale chat ID

## Getting Started

Clone the repository:

    git clone https://github.com/ablfaxl/alert-bot.git
    cd alert-bot

Create the environment file:

    cp .env.example .env
    chmod 600 .env
    nano .env

Generate a secure webhook secret:

    openssl rand -hex 32

Configure the following environment variables:

| Variable | Description |
| --- | --- |
| BALE_BOT_TOKEN | Bale bot API token |
| BALE_CHAT_ID | Destination chat identifier |
| WEBHOOK_SECRET | Webhook authentication secret |

## Deployment

The default Compose configuration expects an existing Docker
network named monitoring_internal.

For an independent installation, create it first:

    docker network inspect monitoring_internal >/dev/null 2>&1 || \
      docker network create --internal monitoring_internal

Grafana must be connected to the same network.

Start the notification gateway:

    docker compose up -d --wait

Check the service status:

    docker compose ps
    docker compose logs -f

## Grafana Configuration

Create a new Webhook Contact Point:

| Setting | Value |
| --- | --- |
| Name | Production-Bale |
| Integration | Webhook |
| URL | http://bale-alerts:8080/webhook |
| Method | POST |
| Authorization Scheme | Bearer |
| Authorization Credentials | WEBHOOK_SECRET |

Leave HTTP Basic Authentication empty.

Enable resolved notifications and configure notification
policies to route the required alerts to this contact point.

## Notification Example

    CRITICAL | Production Alert

    Alert: Container Down
    Server: production-01
    Status: FIRING

    The production service is unavailable.

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | /healthz | Service health check |
| POST | /webhook | Receive Grafana alerts |

## Security

- Never commit the .env file.
- Use a unique and secure webhook secret.
- Keep the Bale bot token confidential.
- No public port exposure is required.
- The container runs as a non-root user.
- The container filesystem is read-only.

## Limitations

The gateway requires an active internet connection to Bale.
If the entire host goes offline, notifications cannot be sent.
An independent external monitoring system is recommended.

Notifications may be duplicated when a partially successful
delivery is retried.

## Author

**Abolfazl Taghavi**

- Website: https://ablfaxl.ir
- GitHub: https://github.com/ablfaxl

## Daily Production Health Report

Alert Bot includes an optional scheduled infrastructure
report delivered directly to Bale every morning.

### Report Features

- CPU, RAM and disk utilization
- Server uptime and load average
- Docker container health and availability
- HTTP and HTTPS availability checks
- Successful backup jobs in the last 24 hours
- Failed backup jobs in the last 24 hours
- Last backup execution result
- Next scheduled backup
- Production infrastructure summary

### Installation

The notification gateway must already be running.

    sudo bash install-report.sh

The default schedule is 10:00 AM, Asia/Tehran.

### Manual Execution

    sudo systemctl start production-daily-report.service

### Schedule Status

    systemctl list-timers production-daily-report.timer

### Report Logs

    journalctl -u production-daily-report.service -n 100

### Change Schedule

Edit the timer configuration:

    sudo systemctl edit --full production-daily-report.timer

Then reload the configuration:

    sudo systemctl daemon-reload
    sudo systemctl restart production-daily-report.timer

### Uninstall Daily Reports

    sudo systemctl disable --now production-daily-report.timer

### Customization

Edit scripts/daily-report.py to configure:

- Expected Docker container names
- Domain health check endpoints
- Backup systemd service and timer names
- Server name and timezone

Run install-report.sh again after updating the configuration.

The default report configuration targets the author's
production infrastructure and should be customized for
other environments.

Backup results are based on systemd execution records.
Successful jobs do not guarantee backup integrity or
successful restoration.

