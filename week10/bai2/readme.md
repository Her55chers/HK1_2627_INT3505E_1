# Bài 2 — API auth + CRUD (Buổi 6) + Talisman, Flask-Limiter, validate input

API Social Network theo spec Buổi 6 (`/auth/login`, CRUD `/posts`), thêm 4 lớp bảo vệ trong [app.py](app.py):

| Lớp | Cách làm |
|---|---|
| 1. Talisman | HSTS (chỉ qua HTTPS), CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy` |
| 2. Flask-Limiter | Login 5/phút theo IP; `POST /posts` 3/phút theo user (`sub` trong JWT) |
| 3. Validate input | marshmallow schema, field lạ bị từ chối; body tối đa 16 KB |
| 4. Auth / authz | JWT kiểm tra chữ ký, `exp`, `sub`, `iss`, `aud`; post riêng tư của người khác → 404 |

Chạy server và lấy token:

```powershell
cd "C:\Users\vulin\Documents\github\HK1_2627_INT3505E_1\week10\bai2"
..\.venv\Scripts\python app.py
```

```powershell
$TOKEN_AN = (curl.exe -s -X POST localhost:5000/auth/login -H "Content-Type: application/json" -d '{\"email\":\"an@example.com\",\"password\":\"Password123!\"}' | ConvertFrom-Json).access_token
$TOKEN_BINH = (curl.exe -s -X POST localhost:5000/auth/login -H "Content-Type: application/json" -d '{\"email\":\"binh@example.com\",\"password\":\"Password456!\"}' | ConvertFrom-Json).access_token
$FORGED = ..\.venv\Scripts\python -c "import jwt,time;print(jwt.encode({'sub':'u2','iss':'week10-social-api','aud':'week10-clients','exp':int(time.time())+900},'attacker-guessed-secret-1234567890','HS256'))"
```

## Lớp 4 — Auth / authz

**1. Đăng nhập lấy JWT**

```powershell
curl.exe -s -X POST localhost:5000/auth/login -H "Content-Type: application/json" -d '{\"email\":\"an@example.com\",\"password\":\"Password123!\"}'
```

![login](images/01-login.png)

**2. Không có token → 401**

```powershell
curl.exe -si localhost:5000/posts/1
```

![no token](images/03-no-token.png)

**3. Token ký bằng secret giả → 401**

```powershell
curl.exe -s localhost:5000/posts/1 -H "Authorization: Bearer $FORGED"
```

![forged token](images/04-forged-token.png)

**4. An đọc post riêng tư của Bình → 404 (chống BOLA)**

```powershell
curl.exe -s localhost:5000/posts/1 -H "Authorization: Bearer $TOKEN_AN"
```

![bola](images/05-bola.png)

**5. Bình (chủ post) đọc được → 200**

```powershell
curl.exe -s localhost:5000/posts/1 -H "Authorization: Bearer $TOKEN_BINH"
```

![owner](images/06-owner.png)

## Lớp 3 — Validate input

**6. Title rỗng, visibility sai, gửi kèm `author_id` (mass assignment) → 400**

```powershell
curl.exe -s -X POST localhost:5000/posts -H "Authorization: Bearer $TOKEN_BINH" -H "Content-Type: application/json" -d '{\"title\":\"\",\"body\":\"hi\",\"visibility\":\"secret\",\"author_id\":\"u1\"}'
```

![invalid post](images/07-invalid-post.png)

**7. Login sai định dạng email → 400**

```powershell
curl.exe -s -X POST localhost:5000/auth/login -H "Content-Type: application/json" -d '{\"email\":\"not-an-email\",\"password\":\"x\"}'
```

![invalid email](images/08-invalid-email.png)

**8. Body quá 16 KB → 413**

```powershell
$big = '{\"title\":\"t\",\"body\":\"' + ('x' * 20000) + '\"}'; curl.exe -s -X POST localhost:5000/posts -H "Authorization: Bearer $TOKEN_BINH" -H "Content-Type: application/json" -d $big
```

![too large](images/09-too-large.png)

## Lớp 1 — Talisman security headers

**9. Header bảo mật (giả lập đứng sau TLS proxy bằng `X-Forwarded-Proto: https` để thấy HSTS)**

```powershell
curl.exe -s -D - -o NUL localhost:5000/posts/1 -H "Authorization: Bearer $TOKEN_BINH" -H "X-Forwarded-Proto: https"
```

![talisman headers](images/02-talisman-headers.png)

## Lớp 2 — Rate limit

Restart server trước phần này để bộ đếm về 0.

**10. Login sai 6 lần → lần 6 bị 429**

```powershell
1..6 | % { curl.exe -s -o NUL -w "login $_ -> %{http_code}\n" -X POST localhost:5000/auth/login -H "Content-Type: application/json" -d '{\"email\":\"an@example.com\",\"password\":\"wrong-pass\"}' }
```

![login limit](images/10-login-limit.png)

**11. Response 429 có `Retry-After`**

```powershell
curl.exe -si -X POST localhost:5000/auth/login -H "Content-Type: application/json" -d '{\"email\":\"an@example.com\",\"password\":\"wrong-pass\"}'
```

![login 429](images/11-login-429.png)

**12. An tạo post 4 lần → lần 4 bị 429 (limit theo user)**

```powershell
1..4 | % { curl.exe -s -o NUL -w "An post $_ -> %{http_code}\n" -X POST localhost:5000/posts -H "Authorization: Bearer $TOKEN_AN" -H "Content-Type: application/json" -d '{\"title\":\"hello\",\"body\":\"world\"}' }
```

![post limit](images/12-post-limit.png)

**13. Bình vẫn tạo post được vì có bộ đếm riêng → 201**

```powershell
curl.exe -s -w "\nHTTP %{http_code}\n" -X POST localhost:5000/posts -H "Authorization: Bearer $TOKEN_BINH" -H "Content-Type: application/json" -d '{\"title\":\"hello\",\"body\":\"world\"}'
```

![other user](images/13-post-other-user.png)
