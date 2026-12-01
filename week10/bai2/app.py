"""Bài 2 — Social Network API của Buổi 6 (auth + CRUD posts) + 4 lớp bảo vệ.

Lớp 1  Talisman      : security headers (HSTS, CSP, X-Frame-Options, nosniff, Referrer-Policy).
Lớp 2  Flask-Limiter : login 5/phút theo IP; POST /posts 3/phút theo user (sub trong JWT).
Lớp 3  Validate input: marshmallow schema (unknown field bị từ chối) + giới hạn body 16 KB.
Lớp 4  Auth / authz  : JWT HS256 kiểm tra chữ ký, exp, sub, iss, aud; post riêng tư của người khác -> 404 (chống BOLA).
"""
import os
from datetime import datetime, timedelta, timezone
from itertools import count

import jwt
from flask import Flask, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman
from marshmallow import EXCLUDE, RAISE, Schema, ValidationError, fields, validate
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

# Secret đọc từ biến môi trường (không commit .env). Giá trị mặc định chỉ dùng cho dev.
JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-secret-change-me-in-prod-32b")
JWT_ISS, JWT_AUD = "week10-social-api", "week10-clients"
ACCESS_TTL = timedelta(minutes=15)

# Dữ liệu mẫu (test values)
USERS = {
    "an@example.com": {"id": "u1", "password": generate_password_hash("Password123!")},
    "binh@example.com": {"id": "u2", "password": generate_password_hash("Password456!")},
}
DUMMY_HASH = generate_password_hash("dummy-password")


# ---------- Lớp 3: schema ----------
class LoginSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    email = fields.Email(required=True)
    password = fields.String(required=True, validate=validate.Length(min=8, max=128))


class PostCreateSchema(Schema):
    class Meta:
        unknown = RAISE
    title = fields.String(required=True, validate=validate.Length(min=1, max=200))
    body = fields.String(required=True, validate=validate.Length(min=1, max=5000))
    visibility = fields.String(load_default="public",
                               validate=validate.OneOf(["public", "followers", "private"]))


class PostPatchSchema(PostCreateSchema):
    title = fields.String(validate=validate.Length(min=1, max=200))
    body = fields.String(validate=validate.Length(min=1, max=5000))
    visibility = fields.String(validate=validate.OneOf(["public", "followers", "private"]))


def load_json(schema):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ValidationError({"_body": ["Request body phải là JSON object."]})
    return schema.load(body)


# ---------- Lớp 4: JWT ----------
def issue_token(user_id):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": user_id, "iss": JWT_ISS, "aud": JWT_AUD,
                       "iat": now, "exp": now + ACCESS_TTL}, JWT_SECRET, algorithm="HS256")


def current_user_id():
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    try:
        claims = jwt.decode(auth[7:], JWT_SECRET, algorithms=["HS256"], audience=JWT_AUD,
                            issuer=JWT_ISS, options={"require": ["exp", "sub", "iss", "aud"]})
    except jwt.PyJWTError:
        return None
    return claims["sub"]


def rate_key_user():
    """Rate limit theo user đã xác thực; chưa xác thực thì theo IP."""
    uid = current_user_id()
    return f"user:{uid}" if uid else f"ip:{get_remote_address()}"


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=16 * 1024, RATELIMIT_HEADERS_ENABLED=True,
                      RATELIMIT_STORAGE_URI="memory://")
    app.config.update(config or {})
    app.json.ensure_ascii = False
    # Chạy sau reverse proxy TLS (nginx): tin X-Forwarded-Proto từ 1 proxy để biết request là HTTPS
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)

    # ---------- Lớp 1: Talisman ----------
    Talisman(app,
             force_https=os.getenv("FORCE_HTTPS", "0") == "1",   # bật khi đứng sau TLS proxy
             strict_transport_security=True, strict_transport_security_max_age=31536000,
             content_security_policy={"default-src": "'none'", "frame-ancestors": "'none'"},
             frame_options="DENY", referrer_policy="no-referrer")

    # ---------- Lớp 2: Limiter ----------
    limiter = Limiter(get_remote_address, app=app, default_limits=["100 per minute"])

    posts = {}
    ids = count(1)
    posts[next(ids)] = {"id": 1, "author_id": "u2", "title": "Bài riêng tư của Bình",
                        "body": "Chỉ Bình được đọc.", "visibility": "private"}

    def require_auth():
        uid = current_user_id()
        if not uid:
            return jsonify(error="unauthorized", message="Thiếu hoặc sai access token."), 401, \
                {"WWW-Authenticate": 'Bearer error="invalid_token"'}
        g.uid = uid
        return None

    def visible(post, uid):
        return post["visibility"] == "public" or post["author_id"] == uid

    @app.post("/auth/login")
    @limiter.limit("5 per minute")
    def login():
        data = load_json(LoginSchema())
        user = USERS.get(data["email"].lower())
        # Luôn băm, kể cả khi email không tồn tại -> không lộ tài khoản qua thời gian xử lý
        ok = check_password_hash(user["password"] if user else DUMMY_HASH, data["password"])
        if not (user and ok):
            return jsonify(error="invalid_credentials"), 401
        resp = jsonify(access_token=issue_token(user["id"]), token_type="Bearer",
                       expires_in=int(ACCESS_TTL.total_seconds()))
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.post("/posts")
    @limiter.limit("3 per minute", key_func=rate_key_user)
    def create_post():
        if (err := require_auth()):
            return err
        data = load_json(PostCreateSchema())
        pid = next(ids)
        posts[pid] = {"id": pid, "author_id": g.uid, **data}
        return jsonify(posts[pid]), 201, {"Location": f"/posts/{pid}"}

    @app.get("/posts/<int:pid>")
    def get_post(pid):
        if (err := require_auth()):
            return err
        post = posts.get(pid)
        if not post or not visible(post, g.uid):   # BOLA: không có quyền -> 404, không lộ sự tồn tại
            return jsonify(error="not_found"), 404
        return jsonify(post)

    @app.patch("/posts/<int:pid>")
    def patch_post(pid):
        if (err := require_auth()):
            return err
        post = posts.get(pid)
        if not post or post["author_id"] != g.uid:
            return jsonify(error="not_found"), 404
        post.update(load_json(PostPatchSchema()))
        return jsonify(post)

    @app.delete("/posts/<int:pid>")
    def delete_post(pid):
        if (err := require_auth()):
            return err
        post = posts.get(pid)
        if not post or post["author_id"] != g.uid:
            return jsonify(error="not_found"), 404
        del posts[pid]
        return "", 204

    @app.errorhandler(ValidationError)
    def on_validation(e):
        return jsonify(error="validation_error", fields=e.messages), 400

    @app.errorhandler(429)
    def on_ratelimit(e):
        return jsonify(error="too_many_requests", limit=str(e.description)), 429

    @app.errorhandler(HTTPException)
    def on_http(e):
        return jsonify(error=e.name.lower().replace(" ", "_")), e.code

    return app


app = create_app()

if __name__ == "__main__":
    app.run(port=5000, debug=True)
