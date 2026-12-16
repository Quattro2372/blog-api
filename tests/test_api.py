from uuid import uuid4

import pytest

PASSWORD = "secret12345"
ARTICLE = {
    "title": "День в горах",
    "content": "Я в восторге! Это замечательная поездка.",
    "category_id": 1,
    "status": "published",
}


def bearer(token):
    return {"Authorization": "Bearer " + token}


def signup(c):
    data = {"login": "test_" + uuid4().hex, "password": PASSWORD}
    info = dict(first_name="Иван", last_name="Петров", **data)
    reg = c.post("auth/register", json=info)
    assert reg.status_code == 201 and "password" not in reg.text
    tokens = c.post("auth/login", json=data).json()
    return info, tokens


@pytest.fixture
def author(client):
    return bearer(signup(client)[1]["access_token"])


@pytest.fixture
def reader(client):
    return bearer(signup(client)[1]["access_token"])


def post(c, author, **changes):
    response = c.post("articles", headers=author, json=ARTICLE | changes)
    assert response.status_code == 201, response.text
    return response.json()


def test_auth(client):
    c = client
    info, tokens = signup(c)
    assert c.post("auth/register", json=info).status_code == 409
    same_login = info | {"login": f" {info['login'].upper()} "}
    assert c.post("auth/register", json=same_login).status_code == 409
    login = {"login": info["login"], "password": "incorrect"}
    assert c.post("auth/login", json=login).status_code == 401
    assert c.get("me", headers=bearer(tokens["refresh_token"])).status_code == 401
    assert c.get("me").status_code == 401
    refresh = {"refresh_token": tokens["refresh_token"]}
    new = c.post("auth/refresh", json=refresh)
    assert new.status_code == 200 and new.json() != tokens
    assert c.post("auth/refresh", json=refresh).status_code == 401
    h = bearer(new.json()["access_token"])
    assert c.get("me", headers=h).json()["login"] == info["login"]
    data = {"old_password": "incorrect", "new_password": "newpass123"}
    assert c.put("auth/password", headers=h, json=data).status_code == 403
    data["old_password"] = PASSWORD
    same = {"old_password": PASSWORD, "new_password": PASSWORD}
    assert c.put("auth/password", headers=h, json=same).status_code == 400
    assert c.put("auth/password", headers=h, json=data).status_code == 204
    assert c.get("me", headers=h).status_code == 401
    assert (
        c.post("auth/refresh", json={"refresh_token": new.json()["refresh_token"]}).status_code
        == 401
    )
    login["password"] = PASSWORD
    assert c.post("auth/login", json=login).status_code == 401
    login["password"] = data["new_password"]
    h = bearer(c.post("auth/login", json=login).json()["access_token"])
    assert c.get("me", headers=h).status_code == 200


def test_validation(client, author):
    assert client.get("categories").json()[0]["name"] == "Путешествия"
    assert client.post("articles", json=ARTICLE).status_code == 401
    for changes in ({"title": "  "}, {"content": ""}, {"status": "private"}, {"author_id": 1}):
        assert client.post("articles", headers=author, json=ARTICLE | changes).status_code == 422
    assert (
        client.post("articles", headers=author, json=ARTICLE | {"category_id": 999}).status_code
        == 404
    )
    assert client.get("articles?size=51").status_code == 422
    response = client.post("auth/login", json={"login": "anna", "password": "abc!"})
    assert response.status_code == 422 and "abc!" not in response.text


def test_draft_publish_and_remove(client, author, reader):
    c = client
    article = post(c, author, status="draft")
    path = f"articles/{article['id']}"
    assert article["sentiment"] == "positive" and article["age_rating"] == "0+"
    assert c.get(path).status_code == 404
    assert c.get(path, headers=reader).status_code == 404
    assert c.get(path, headers=author).json()["views"] == 0
    assert c.get("me/articles?status=draft", headers=author).json()["total"] == 1
    assert c.get("me/articles", headers=reader).json()["total"] == 0
    assert c.get("articles", params={"author_id": article["author"]["id"]}).json()["total"] == 0
    assert (
        c.post(
            "comments", headers=author, json={"article_id": article["id"], "content": "Тест"}
        ).status_code
        == 404
    )
    revised = ARTICLE | {"content": "Ужасная поездка. Кошмарный фильм про насилие. Я разочарован."}
    a = c.put(path, headers=author, json=revised).json()
    assert a["status"] == "published" and a["age_rating"] == "16+" and a["sentiment"] == "negative"
    assert c.get(path).json()["views"] == 1
    assert c.put(path, headers=reader, json=ARTICLE).status_code == 403
    assert c.delete(path, headers=reader).status_code == 403
    assert c.delete(path, headers=author).status_code == 204
    assert c.get(path).status_code == 404


def test_author_edits_without_adding_views(client, author, reader):
    article = post(client, author)
    path = f"articles/{article['id']}"
    # Открытие публикации, загрузка редактора и возврат после сохранения.
    assert client.get(path, headers=author).json()["views"] == 0
    assert client.get(path, headers=author).json()["views"] == 0
    updated = ARTICLE | {"title": "Новая редакция"}
    assert client.put(path, headers=author, json=updated).json()["views"] == 0
    assert client.get(path, headers=author).json()["views"] == 0
    assert client.get(path, headers=reader).json()["views"] == 1
    assert client.get(path).json()["views"] == 2
    assert client.get(path, headers=author).json()["views"] == 2


def test_filter_and_page(client, author):
    a = post(client, author)
    b = post(client, author, category_id=2)
    query = {"author_id": a["author"]["id"], "size": 1}
    page = client.get("articles", params=query).json()
    assert page["total"] == 2 and page["items"][0]["id"] == b["id"]
    assert client.get("articles", params=query | {"page": 2}).json()["items"][0]["id"] == a["id"]
    assert client.get("articles", params=query | {"category_id": 2}).json()["total"] == 1


def test_likes(client, author, reader):
    path = f"articles/{post(client, author)['id']}"
    for _ in range(2):
        result = client.put(path + "/like", headers=reader).json()
        assert result["liked"] and result["likes_count"] == 1
    assert client.get(path, headers=reader).json()["liked"]
    assert not client.get(path).json()["liked"]
    assert client.delete(path + "/like", headers=reader).json()["likes_count"] == 0


def test_comments(client, author, reader):
    assert client.get("comments?hidden=true").status_code == 401
    c = client
    aid = post(c, author)["id"]
    path = f"articles/{aid}"
    data = {"article_id": aid, "content": "Спасибо!"}
    assert c.post("comments", json=data).status_code == 401
    response = c.post("comments", headers=reader, json=data)
    assert response.status_code == 201
    cid = response.json()["id"]
    url = f"comments/{cid}"
    assert c.get(url).json()["content"] == data["content"]
    edit = {"content": "Интересная статья"}
    assert c.put(url, headers=author, json=edit).status_code == 403
    assert c.put(url, headers=reader, json=edit).json()["content"] == edit["content"]
    assert c.delete(url, headers=author).status_code == 403
    moderation = url + "/moderation"
    assert c.patch(moderation, headers=reader, json={"hidden": True}).status_code == 403
    assert c.patch(moderation, headers=author, json={"hidden": True}).json()["hidden"]
    assert c.get(url).status_code == 404
    query = f"comments?article_id={aid}"
    assert c.get(query).json()["total"] == 0
    assert c.get(query + "&hidden=true", headers=author).json()["total"] == 1
    assert c.get(query + "&hidden=true", headers=reader).json()["total"] == 0
    assert not c.patch(moderation, headers=author, json={"hidden": False}).json()["hidden"]
    assert c.get(path).json()["comments_count"] == 1
    assert c.delete(url, headers=reader).status_code == 204
    for _ in range(2):
        comment = c.post("comments", headers=reader, json=data).json()
    uid = comment["author"]["id"]
    page = c.get(query + f"&author_id={uid}&size=1&page=2").json()
    assert page["total"] == 2 and len(page["items"]) == 1
    assert c.get(query + "&author_id=999999").json()["total"] == 0
    c.put(path, headers=author, json=ARTICLE | {"status": "draft"})
    assert c.get(query).json()["total"] == 0
    assert c.get(f"comments/{comment['id']}").status_code == 404
    c.put(path, headers=author, json=ARTICLE)
    c.delete(path, headers=author)
    assert c.get(query).json()["total"] == 0
    assert c.get(f"comments/{comment['id']}").status_code == 404


def test_publication_order_and_preview(client, author):
    draft = post(client, author, status="draft")
    assert draft["published_at"] is None
    other = post(client, author)
    url = f"articles/{draft['id']}"
    data = ARTICLE | {"content": "абв" * 200}
    published = client.put(url, headers=author, json=data).json()
    assert published["published_at"]
    client.put(f"articles/{other['id']}", headers=author, json=ARTICLE | {"title": "Правка"})
    feed = client.get("articles", params={"author_id": other["author"]["id"]}).json()["items"]
    assert [a["id"] for a in feed] == [draft["id"], other["id"]]
    assert feed[0]["excerpt"] == data["content"][:200] and "content" not in feed[0]
    assert client.get(url).json()["content"] == data["content"]
    edited = client.put(url, headers=author, json=data).json()
    assert edited["published_at"] == published["published_at"]


def test_delete_removes_rows(client, author, reader):
    import sqlite3

    from app.core.config import DB_PATH

    article_id = post(client, author)["id"]
    path = f"articles/{article_id}"
    client.post(
        "comments", headers=reader, json={"article_id": article_id, "content": "Тест"}
    ).raise_for_status()
    client.put(path + "/like", headers=reader).raise_for_status()

    def counts(db):
        return db.execute(
            "SELECT (SELECT COUNT(*) FROM comments WHERE article_id=?), "
            "(SELECT COUNT(*) FROM likes WHERE article_id=?)",
            (article_id, article_id),
        ).fetchone()

    with sqlite3.connect(DB_PATH) as db:
        assert counts(db) == (1, 1)
        client.delete(path, headers=author).raise_for_status()
        assert counts(db) == (0, 0)
