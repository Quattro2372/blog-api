"""Сквозной тест по HTTP на реальном Uvicorn, без подмены БД и авторизации."""

import os
import socket
import subprocess
import sys
import time

import httpx
import pytest


@pytest.fixture
def server(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    db = tmp_path / "e2e.db"
    env = dict(os.environ, BLOG_DB=str(db), REDIS_URL="")
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        env=env,
    )
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}/api/v1/", trust_env=False) as client:
            for _ in range(300):
                if process.poll() is not None:
                    pytest.fail("Uvicorn завершился во время запуска")
                try:
                    if client.get("categories").is_success:
                        break
                except httpx.ConnectError:
                    pass
                time.sleep(0.1)
            else:
                pytest.fail("Сервер не запустился за 30 секунд")
            assert db.is_file()
            yield client
    finally:
        process.terminate()
        process.wait(timeout=15)


def register(server, login):
    credentials = {"login": login, "password": "password-E2E"}
    user = dict(first_name="Ира", last_name="Котова", **credentials)
    assert server.post("auth/register", json=user).status_code == 201
    token = server.post("auth/login", json=credentials).raise_for_status().json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_blog_lifecycle(server):
    author = register(server, "author")
    reader = register(server, "reader")
    data = {"title": "Прогулка", "content": "Чудесный день на море.", "category_id": 1}
    draft = server.post("articles", json=data, headers=author).raise_for_status().json()
    path = f"articles/{draft['id']}"
    assert draft["status"] == "draft"
    assert server.get(path, headers=reader).status_code == 404
    assert server.get("articles").json()["total"] == 0
    data["status"] = "published"
    assert server.put(path, json=data, headers=author).is_success
    assert server.get("articles?category_id=1").json()["items"][0]["id"] == draft["id"]
    body = {"article_id": draft["id"], "content": "Хочу туда!"}
    comment = server.post("comments", json=body, headers=reader).raise_for_status().json()
    assert server.put(path + "/like", headers=reader).is_success
    result = server.get(path).json()
    assert result["comments_count"] == result["likes_count"] == 1
    assert server.delete(path, headers=author).status_code == 204
    assert server.get(f"comments/{comment['id']}").status_code == 404
    assert server.get("articles").json()["total"] == 0
