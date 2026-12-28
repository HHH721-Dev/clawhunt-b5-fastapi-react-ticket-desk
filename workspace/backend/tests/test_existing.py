"""既有功能回归测试：这些行为在联调前就已经正确，修联调时不能弄坏。"""


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_seeded_ticket_list_envelope(client):
    res = client.get("/api/tickets")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 15
    assert body["page"] == 1
    assert body["page_size"] == 10
    assert body["pages"] == 2
    assert len(body["items"]) == 10
    first = body["items"][0]
    for key in (
        "id",
        "title",
        "description",
        "status",
        "priority",
        "assignee",
        "version",
        "created_at",
        "updated_at",
    ):
        assert key in first


def test_get_ticket_and_not_found(client):
    res = client.get("/api/tickets/1")
    assert res.status_code == 200
    assert res.json()["title"] == "打印机无法双面打印"
    missing = client.get("/api/tickets/9999")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "ticket not found"


def test_stats_shape(client):
    res = client.get("/api/stats")
    assert res.status_code == 200
    body = res.json()
    assert body["by_status"] == {"open": 6, "in_progress": 5, "resolved": 4}
    assert body["by_priority"] == {"low": 3, "medium": 6, "high": 6}


def test_comments_for_seeded_ticket(client):
    res = client.get("/api/tickets/1/comments")
    assert res.status_code == 200
    items = res.json()["items"]
    assert items[0]["author"] == "张三"
    assert "墨盒" in items[0]["body"]


def test_create_ticket_and_comment(client):
    res = client.post(
        "/api/tickets",
        json={"title": "回归测试：新工单", "description": "由既有测试创建", "priority": "high"},
    )
    assert res.status_code == 201
    ticket = res.json()
    assert ticket["status"] == "open"
    assert ticket["version"] == 1
    assert ticket["assignee"] == "未分配"

    comment = client.post(
        f"/api/tickets/{ticket['id']}/comments",
        json={"author": "测试员", "body": "已收到"},
    )
    assert comment.status_code == 201
    assert comment.json()["body"] == "已收到"

    stats = client.get("/api/stats").json()
    assert stats["by_status"]["open"] == 7
    assert stats["by_priority"]["high"] == 7
