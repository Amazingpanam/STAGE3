import os
import time
import re
import requests
from collections import deque

SLACK_WEBHOOK_URL = os.getenv('SLACK_WEBHOOK_URL')
ERROR_RATE_THRESHOLD = float(os.getenv('ERROR_RATE_THRESHOLD', 2.0))
WINDOW_SIZE = int(os.getenv('WINDOW_SIZE', 200))
ALERT_COOLDOWN_SEC = int(os.getenv('ALERT_COOLDOWN_SEC', 300))

error_count = 0
request_count = 0
last_pool = None
last_alert_time = time.time()

def tail_log(file):
    with open(file, 'r') as f:
        while True:
            line = f.readline()
            if not line:
                time.sleep(0.1)
                continue
            process_log_line(line)

def process_log_line(line):
    global error_count, request_count, last_pool
    match = re.search(r'(?P<pool>.+?) (?P<release>.+?) (?P<upstream_status>\d{3}) (?P<request_time>.+?) (?P<upstream_response_time>.+)', line)
    if match:
        pool = match.group('pool')
        upstream_status = match.group('upstream_status')
        request_count += 1

        # Check for failover
        if last_pool and pool != last_pool:
            send_slack_alert(f"Failover detected: {last_pool} → {pool}")
        last_pool = pool

        # Track errors
        if upstream_status.startswith('5'):
            error_count += 1

        # Check error rate
        if request_count >= WINDOW_SIZE:
            error_rate = (error_count / request_count) * 100
            if error_rate > ERROR_RATE_THRESHOLD:
                send_slack_alert(f"High error rate detected: {error_rate:.2f}%")
            reset_counters()

def reset_counters():
    global error_count, request_count
    error_count = 0
    request_count = 0

def send_slack_alert(message):
    global last_alert_time
    current_time = time.time()
    if current_time - last_alert_time >= ALERT_COOLDOWN_SEC:
        requests.post(SLACK_WEBHOOK_URL, json={"text": message})
        last_alert_time = current_time

if __name__ == "__main__":
    tail_log('/var/log/nginx/access.log')
