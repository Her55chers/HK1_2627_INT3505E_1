# Bài 1 — Dockerfile + GitHub Actions, tag image bằng git SHA

Workflow: [.github/workflows/week10-bai1.yml](../../.github/workflows/week10-bai1.yml) (test → build tag `${{ github.sha }}` → smoke test → push GHCR).

Build và chạy local:

```powershell
cd "C:\Users\vulin\Documents\github\HK1_2627_INT3505E_1\week10\bai1"
$sha = git rev-parse HEAD
docker build --build-arg GIT_SHA=$sha -t week10-bai1:$sha .
docker run -d --name bai1 -p 8000:8000 week10-bai1:$sha
```

**1. Image được tag bằng git SHA**

```powershell
docker images week10-bai1 --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}"
```

![docker images](images/1-image.png)

**2. Liveness**

```powershell
curl.exe -s localhost:8000/livez
```

![livez](images/2-livez.png)

**3. Readiness**

```powershell
curl.exe -s localhost:8000/readyz
```

![readyz](images/3-readyz.png)

**4. SHA bên trong container khớp tag image**

```powershell
curl.exe -s localhost:8000/version
```

![version](images/4-version.png)

**5. Tạo order**

```powershell
curl.exe -si -X POST localhost:8000/api/orders -H "Content-Type: application/json" -d '{\"item\":\"book\",\"qty\":2}'
```

![create order](images/5-create.png)

**6. Đọc order**

```powershell
curl.exe -s localhost:8000/api/orders/1
```

![get order](images/6-get.png)

**7. Body không hợp lệ → 400**

```powershell
curl.exe -s -X POST localhost:8000/api/orders -H "Content-Type: application/json" -d '{\"item\":\"book\",\"qty\":0}'
```

![invalid order](images/7-invalid.png)

**8. Container chạy non-root**

```powershell
docker exec bai1 whoami
```

![whoami](images/8-user.png)
