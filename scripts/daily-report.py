#!/usr/bin/env python3

import json
import time
import shutil
import datetime
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Tehran")
NOW = datetime.datetime.now(TZ)

def run(*args, timeout=30):
    return subprocess.run(
        args, capture_output=True,
        text=True, timeout=timeout
    )

def output(*args):
    return run(*args).stdout.strip()

def cpu_sample():
    values = list(map(
        int, Path("/proc/stat").read_text()
        .splitlines()[0].split()[1:9]
    ))
    return sum(values), values[3] + values[4]

def cpu_usage():
    t1, i1 = cpu_sample()
    time.sleep(1)
    t2, i2 = cpu_sample()
    return 100 * (1 - (i2-i1) / max(t2-t1, 1))

def memory_usage():
    mem = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        mem[key] = int(value.split()[0])

    total = mem["MemTotal"]
    used = total - mem["MemAvailable"]

    return (
        used / 1048576,
        total / 1048576,
        100 * used / total
    )

def icon(value):
    if value >= 90:
        return "🔴"
    if value >= 80:
        return "🟡"
    return "🟢"

lines = [
    "📊 DAILY PRODUCTION REPORT",
    "━━━━━━━━━━━━━━━━━━━━",
    NOW.strftime("%Y-%m-%d | %H:%M"),
    "Server: production-01",
    "",
    "💻 SERVER RESOURCES"
]

cpu = cpu_usage()
used, total, ram = memory_usage()

disk = shutil.disk_usage("/")
disk_percent = 100 * (disk.total-disk.free) / disk.total

lines.extend([
    f"{icon(cpu)} CPU: {cpu:.1f}%",
    f"{icon(ram)} RAM: {used:.1f}/{total:.1f} GB ({ram:.1f}%)",
    f"{icon(disk_percent)} Disk: {disk.used/2**30:.1f}/{disk.total/2**30:.1f} GB ({disk_percent:.1f}%)",
    f"Load: {output('cat', '/proc/loadavg').split()[0]}",
    f"Uptime: {output('uptime', '-p')}",
    ""
])

groups = {
    "ARTA SYSTEM": [
        "production-api-1",
        "production-landing-1",
        "production-bale-bot-1",
        "production-postgres-1",
        "production-rustfs-1",
        "production-turbo-cache-1"
    ],
    "ABLFAXL WEB": [
        "production-personal-web-1",
        "production-personal-api-1",
        "production-personal-db-1",
        "production-personal-rustfs-1"
    ],
    "GATEWAY": [
        "production-gateway-1"
    ],
    "MONITORING": [
        "monitoring-grafana-1",
        "monitoring-prometheus-1",
        "monitoring-alloy-1",
        "monitoring-loki-1",
        "monitoring-cadvisor-1",
        "monitoring-node-exporter-1",
        "monitoring-blackbox-1",
        "monitoring-postgres-arta-1",
        "monitoring-postgres-ablfaxl-1",
        "monitoring-bale-alerts-1"
    ]
}

healthy = running = problems = 0

for group, containers in groups.items():
    lines.append(f"📦 {group}")

    for name in containers:
        short = name.removeprefix("production-")
        short = short.removeprefix("monitoring-")
        short = short.removesuffix("-1")

        result = run(
            "docker", "inspect",
            "--format", "{{json .State}}", name
        )

        if result.returncode:
            lines.append(f"🔴 {short}: NOT FOUND")
            problems += 1
            continue

        state = json.loads(result.stdout)
        health = state.get("Health", {}).get("Status")

        if state["Status"] == "running" and health == "healthy":
            lines.append(f"🟢 {short}: HEALTHY")
            healthy += 1

        elif state["Status"] == "running" and health is None:
            lines.append(f"🟢 {short}: RUNNING")
            running += 1

        else:
            lines.append(
                f"🔴 {short}: "
                f"{health or state['Status']}"
            )
            problems += 1

    lines.append("")

# Backup report

lines.extend([
    "💾 BACKUP REPORT — LAST 24H",
    "━━━━━━━━━━━━━━━━━━━━"
])

unit = "production-backup.service"

properties = dict(
    line.split("=", 1)
    for line in output(
        "systemctl", "show", unit,
        "-p", "LoadState",
        "-p", "Type",
        "-p", "Result",
        "-p", "ExecMainExitTimestamp",
        "-p", "ExecMainStatus",
        "-p", "ActiveState"
    ).splitlines()
    if "=" in line
)

logs = run(
    "journalctl",
    "-u", unit,
    "--since", "24 hours ago",
    "--no-pager",
    "-o", "json"
)

success = 0
failed = 0
events = []

if logs.returncode == 0:
    for line in logs.stdout.splitlines():
        try:
            event = json.loads(line)

            if event.get("UNIT") != unit:
                continue

            if event.get("JOB_TYPE") != "start":
                continue

            result = event.get("JOB_RESULT")

            if not result:
                continue

            stamp = datetime.datetime.fromtimestamp(
                int(event["__REALTIME_TIMESTAMP"]) / 1000000,
                TZ
            ).strftime("%m-%d %H:%M")

            if result == "done":
                success += 1
                events.append(f"🟢 {stamp}: SUCCESS")
            else:
                failed += 1
                events.append(f"🔴 {stamp}: {result.upper()}")

        except (ValueError, KeyError, TypeError):
            continue

if properties.get("LoadState") != "loaded":
    lines.append("🔴 Backup service not found")

elif logs.returncode != 0:
    lines.append("🔴 Backup journal unavailable")

elif properties.get("Type") != "oneshot":
    lines.append("🟡 Backup job counts not verified")
    lines.append("Service is not Type=oneshot")

else:
    lines.extend([
        f"🟢 Successful: {success}",
        f"{'🔴' if failed else '🟢'} Failed: {failed}"
    ])

    if not events:
        lines.append("🟡 No recorded backup results in 24h")

    lines.extend(events[-5:])

last_exit = properties.get("ExecMainExitTimestamp")

if last_exit and last_exit != "n/a":
    lines.append(f"Last exit: {last_exit}")
    lines.append(
        f"Last result: {properties.get('Result', 'unknown')}"
    )
else:
    lines.append("Last backup result: Unknown")

lines.append(
    "Backup timer: " +
    output("systemctl", "is-active", "production-backup.timer")
)

next_backup = output(
    "systemctl", "show",
    "production-backup.timer",
    "-p", "NextElapseUSecRealtime",
    "--value"
)

if next_backup:
    lines.append(f"Next backup: {next_backup}")

# Domain checks

lines.extend(["", "🌐 DOMAIN HEALTH"])

domains = {
    "Arta Website": "https://artafakor.ir",
    "Arta Panel": "https://panel.artafakor.ir",
    "Arta API": "https://api.artafakor.ir/api/health",
    "Personal Website": "https://ablfaxl.ir",
    "Grafana": "https://analyze.ablfaxl.ir/api/health",
    "Turbo Dashboard": "https://turbo.ablfaxl.ir"
}

domain_errors = 0

for name, url in domains.items():
    result = run(
        "curl", "--noproxy", "*",
        "-L", "-s", "--max-time", "10",
        "-o", "/dev/null",
        "-w", "%{http_code}", url
    )

    code = result.stdout.strip()
    ok = result.returncode == 0 and code.startswith("2")

    if not ok:
        domain_errors += 1

    lines.append(
        f"{'🟢' if ok else '🔴'} {name}: {code or 'FAILED'}"
    )

lines.extend([
    "",
    "━━━━━━━━━━━━━━━━━━━━",
    "📋 SUMMARY",
    f"✅ Healthy: {healthy}",
    f"🟢 Running: {running}",
    f"⚠️ Container Issues: {problems}",
    f"⚠️ Domain Issues: {domain_errors}",
    "",
    "https://analyze.ablfaxl.ir"
])

message = "\n".join(lines)

print(message, flush=True)

# Send through the existing Bale notification service

subprocess.run([
    "docker", "exec", "-i",
    "-w", "/app",
    "monitoring-bale-alerts-1",
    "python", "-c",
    "import sys; from app import send; send(sys.stdin.read())"
], input=message, text=True, check=True, timeout=60)

print("SUCCESS: Daily report delivered")
