"""Bài 1 — Flask Orders API nhỏ để đóng gói Docker + CI/CD.

/livez  : process còn sống (không phụ thuộc gì).
/readyz : sẵn sàng nhận traffic (ở đây: đã nạp xong cấu hình).
/version: trả git SHA được bake vào image lúc build -> kiểm tra đúng artifact sau deploy.
"""
import os
from itertools import count

from flask import Flask, jsonify, request

GIT_SHA = os.getenv("GIT_SHA", "dev")


def create_app():
    app = Flask(__name__)
    orders = {}
    ids = count(1)

    @app.get("/livez")
    def livez():
        return {"status": "alive"}

    @app.get("/readyz")
    def readyz():
        return {"status": "ready", "orders_in_memory": len(orders)}

    @app.get("/version")
    def version():
        return {"git_sha": GIT_SHA}

    @app.post("/api/orders")
    def create_order():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get("item"), str) \
                or not isinstance(body.get("qty"), int) or body["qty"] < 1:
            return jsonify(error="body must be {item: string, qty: int >= 1}"), 400
        oid = next(ids)
        orders[oid] = {"id": oid, "item": body["item"], "qty": body["qty"], "status": "created"}
        return jsonify(orders[oid]), 201, {"Location": f"/api/orders/{oid}"}

    @app.get("/api/orders/<int:oid>")
    def get_order(oid):
        if oid not in orders:
            return jsonify(error="not found"), 404
        return jsonify(orders[oid])

    return app


app = create_app()

if __name__ == "__main__":
    app.run(port=8000, debug=True)
