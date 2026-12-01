"""Sinh traffic liên tục vào API để Prometheus có dữ liệu RED."""
import json
import os
import random
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.getenv("TARGET", "http://app:8000")


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=5).read()
    except urllib.error.HTTPError:
        pass
    except Exception as e:  # app chưa lên
        print("loadgen:", e, flush=True)
        time.sleep(1)


def one():
    r = random.random()
    if r < 0.45:
        call("POST", "/api/orders", {"item": random.choice(["book", "pen", "lamp"])})
    elif r < 0.85:
        call("GET", f"/api/orders/{random.randint(1, 400)}")
    else:
        call("GET", "/api/report")


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=6) as pool:
        while True:
            pool.submit(one)
            time.sleep(random.uniform(0.02, 0.08))
