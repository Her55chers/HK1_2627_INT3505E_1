# Bài 3 — prometheus_flask_exporter + Prometheus + Grafana (4 panel RED + 1 alert rule)

| Thành phần | File |
|---|---|
| Flask API có `/metrics` | [app/app.py](app/app.py) |
| Traffic giả lập (có request chậm và lỗi 5xx) | [app/loadgen.py](app/loadgen.py) |
| Prometheus scrape config | [prometheus/prometheus.yml](prometheus/prometheus.yml) |
| Alert rule `ApiP95High` (p95 > 500ms trong 1 phút) | [prometheus/rules/alert.yml](prometheus/rules/alert.yml) |
| Dashboard 4 panel RED (provisioned) | [grafana/dashboards/flask-red.json](grafana/dashboards/flask-red.json) |

Chạy toàn bộ stack:

```powershell
cd "C:\Users\vulin\Documents\github\HK1_2627_INT3505E_1\week10\bai3"
docker compose up -d --build
```

Grafana: http://localhost:3000 (admin / admin) · Prometheus: http://localhost:9090

**1. App lộ RED metrics tại `/metrics`**

```powershell
curl.exe -s localhost:8000/metrics | Select-String "^flask_http_request_total|_duration_seconds_count"
```

![metrics](images/1-metrics.png)

**2. Prometheus scrape target `flask-api` đang up**

```powershell
(curl.exe -s localhost:9090/api/v1/targets | ConvertFrom-Json).data.activeTargets | Select-Object scrapeUrl, health, lastScrape | Format-List
```

![targets](images/2-targets.png)

**3. Rate — tổng request/s**

```powershell
curl.exe -s localhost:9090/api/v1/query --data-urlencode 'query=sum(rate(flask_http_request_total[1m]))'
```

![rate](images/3-rate.png)

**4. Errors — % response 5xx**

```powershell
curl.exe -s localhost:9090/api/v1/query --data-urlencode 'query=100 * sum(rate(flask_http_request_total{status=~\"5..\"}[1m])) / sum(rate(flask_http_request_total[1m]))'
```

![errors](images/4-errors.png)

**5. Duration — p95 theo endpoint (giây)**

```powershell
curl.exe -s localhost:9090/api/v1/query --data-urlencode 'query=histogram_quantile(0.95, sum by (le, endpoint) (rate(flask_http_request_duration_seconds_bucket[1m])))'
```

![p95](images/5-p95.png)

**6. Alert rule đã được Prometheus nạp**

```powershell
(curl.exe -s localhost:9090/api/v1/rules | ConvertFrom-Json).data.groups.rules | Select-Object name, state, health, duration, query | Format-List
```

![rule](images/6-rule.png)

**7. Alert `ApiP95High` đang firing**

```powershell
curl.exe -s localhost:9090/api/v1/alerts
```

![alert](images/7-alert.png)

**8. Xuất PNG dashboard qua Grafana render API**

```powershell
curl.exe -s -u admin:admin -o images/dashboard.png "localhost:3000/render/d/flask-red/flask-api-red?orgId=1&from=now-10m&to=now&width=1600&height=800&tz=Asia/Ho_Chi_Minh&kiosk"
```

![export png](images/8-export-png.png)

Dashboard `flask-api · RED` (Rate, Errors %, p95 theo endpoint, p50/p95/p99 với ngưỡng alert 500ms):

![dashboard](images/dashboard.png)

Tắt stack:

```powershell
docker compose down
```
