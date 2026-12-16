import os

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

covered = set()
operations = set()


@pytest.fixture(scope="session")
def application(tmp_path_factory):
    # Все тесты работают с отдельной базой, даже при запуске внутри Docker Compose.
    os.environ["BLOG_DB"] = str(tmp_path_factory.mktemp("db") / "test.db")
    os.environ.pop("REDIS_URL", None)
    from app.main import app

    return app


@pytest.fixture(scope="session")
def client(application):
    routes = [r for r in application.routes if isinstance(r, APIRoute)]
    operations.update((method, r.path) for r in routes for method in r.methods)

    def record(response):
        # Учитываем метод только при получении успешного HTTP-ответа.
        if response.is_success:
            for route in routes:
                if route.path_regex.fullmatch(response.request.url.path):
                    covered.add((response.request.method, route.path))

    with TestClient(application, base_url="http://testserver/api/v1/") as c:
        c.event_hooks["response"].append(record)
        yield c


def pytest_terminal_summary(terminalreporter):
    if operations:
        hits = len(operations & covered)
        terminalreporter.write_line(f"API: {hits}/{len(operations)} операций с ответом 2xx")
        for method, path in sorted(operations - covered):
            terminalreporter.write_line(f"Не проверено: {method} {path}")
