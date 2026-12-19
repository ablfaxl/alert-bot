import os
import json
import hmac
import logging
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = os.environ["BALE_BOT_TOKEN"]
CHAT_ID = int(os.environ["BALE_CHAT_ID"])
SECRET = os.environ["WEBHOOK_SECRET"]

logging.basicConfig(level=logging.INFO)

def send(text):
    req = urllib.request.Request(
        f"https://tapi.bale.ai/bot{TOKEN}/sendMessage",
        data=json.dumps({
            "chat_id": CHAT_ID,
            "text": text
        }, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=10) as response:
        result = json.load(response)

    if not result.get("ok"):
        raise RuntimeError("Bale rejected message")

def format_alert(alert):
    labels = alert.get("labels", {})
    annotations = alert.get("annotations", {})
    status = alert.get("status", "firing")
    severity = labels.get("severity", "warning")

    if status == "resolved":
        header = "🟢 RESOLVED | رفع مشکل"
    elif severity == "critical":
        header = "🔴 CRITICAL | هشدار بحرانی"
    else:
        header = "🟡 WARNING | هشدار"

    return (
        f"{header}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"Alert: {labels.get('alertname', 'Unknown')}\n"
        f"Server: {labels.get('server', 'production-01')}\n"
        f"Instance: {labels.get('instance', '-')}\n"
        f"Status: {status.upper()}\n\n"
        f"{annotations.get('summary', '')}\n"
        f"{annotations.get('description', '')}\n\n"
        "https://analyze.ablfaxl.ir/alerting/list"
    )[:3000]

class Handler(BaseHTTPRequestHandler):
    def reply(self, code, text):
        body = text.encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            self.reply(200, "OK")
        else:
            self.reply(404, "Not Found")

    def do_POST(self):
        if self.path != "/webhook":
            return self.reply(404, "Not Found")

        if not hmac.compare_digest(
            self.headers.get("Authorization", "").encode(),
            f"Bearer {SECRET}".encode()
        ):
            return self.reply(401, "Unauthorized")

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1048576:
                return self.reply(413, "Invalid size")

            self.connection.settimeout(10)
            data = json.loads(self.rfile.read(length))
            alerts = data.get("alerts", [])

            if not isinstance(alerts, list) or not alerts:
                return self.reply(400, "No alerts")

            for alert in alerts:
                send(format_alert(alert))

            logging.info("Delivered %d alerts", len(alerts))
            self.reply(200, "Delivered")

        except Exception as e:
            logging.error("Delivery failed: %s", type(e).__name__)
            self.reply(502, "Delivery failed")

if __name__ == "__main__":
    logging.info("Bale Alerts started on port 8080")
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
