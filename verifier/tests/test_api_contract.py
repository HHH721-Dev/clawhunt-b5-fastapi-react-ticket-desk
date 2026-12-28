"""Black-box API contract tests for the final task specification."""

from concurrent.futures import ThreadPoolExecutor

import httpx


def ids(items):
    return [item["id"] for item in items]


def get_tickets(api, **params):
    response = api.get("/api/tickets", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_default_list_envelope_and_default_order(api):
    body = get_tickets(api)
    assert {"items", "total", "page", "page_size", "pages"} <= set(body)
    assert body["total"] == 15
    assert body["page"] == 1
    assert body["page_size"] == 10
    assert body["pages"] == 2
    assert ids(body["items"]) == [15, 14, 13, 12, 11, 10, 9, 8, 7, 6]
    required = {
        "id",
        "title",
        "description",
        "status",
        "priority",
        "assignee",
        "version",
        "created_at",
        "updated_at",
    }
    assert required <= set(body["items"][0])
    assert all(item["version"] == 1 for item in body["items"])
    assert all(item["created_at"].endswith("Z") for item in body["items"])


def test_pagination_and_bounds(api):
    page2 = get_tickets(api, page=2)
    assert ids(page2["items"]) == [5, 4, 3, 2, 1]
    assert page2["total"] == 15
    assert page2["pages"] == 2

    page3 = get_tickets(api, page=3, page_size=5)
    assert ids(page3["items"]) == [5, 4, 3, 2, 1]
    assert page3["pages"] == 3

    big = get_tickets(api, page=99)
    assert big["items"] == []
    assert big["total"] == 15
    assert big["page"] == 99
    assert big["page_size"] == 10
    assert big["pages"] == 2

    wide = get_tickets(api, page_size=50)
    assert len(wide["items"]) == 15
    assert wide["pages"] == 1

    for params in (
        {"page": 0},
        {"page": -1},
        {"page_size": 0},
        {"page_size": 51},
        {"page": "abc"},
        {"status": "done"},
        {"priority": "urgent"},
        {"sort": "newest"},
    ):
        response = api.get("/api/tickets", params=params)
        assert response.status_code == 422, f"{params} -> {response.status_code} {response.text}"


def test_filters_and_search(api):
    open_tickets = get_tickets(api, status="open")
    assert open_tickets["total"] == 6
    assert ids(open_tickets["items"]) == [14, 11, 8, 4, 3, 1]

    in_progress = get_tickets(api, status="in_progress")
    assert ids(in_progress["items"]) == [15, 12, 9, 5, 2]

    resolved = get_tickets(api, status="resolved")
    assert ids(resolved["items"]) == [13, 10, 7, 6]

    high = get_tickets(api, priority="high")
    assert high["total"] == 6
    assert ids(high["items"]) == [12, 11, 5, 3, 2, 1]

    unassigned = get_tickets(api, assignee="未分配")
    assert unassigned["total"] == 3
    assert ids(unassigned["items"]) == [14, 8, 3]

    assigned = get_tickets(api, assignee="张三")
    assert ids(assigned["items"]) == [12, 6, 1]

    # q searches title OR description, ASCII case-insensitively, trimming whitespace.
    for term in ("vpn", "VPN", "  vpn  "):
        match = get_tickets(api, q=term)
        assert match["total"] == 1, term
        assert ids(match["items"]) == [3], term

    printed = get_tickets(api, q="打印")
    assert printed["total"] == 4
    assert ids(printed["items"]) == [14, 6, 2, 1]

    login = get_tickets(api, q="登录")
    assert login["total"] == 4
    assert ids(login["items"]) == [15, 8, 5, 4]

    combined = get_tickets(api, q="打印", status="open")
    assert combined["total"] == 2
    assert ids(combined["items"]) == [14, 1]

    open_high = get_tickets(api, status="open", priority="high")
    assert ids(open_high["items"]) == [11, 3, 1]

    blank = get_tickets(api, q="   ")
    assert blank["total"] == 15

    nothing = get_tickets(api, q="不存在的关键词")
    assert nothing["total"] == 0
    assert nothing["items"] == []
    assert nothing["pages"] == 0


def test_filters_apply_to_dynamically_created_data(api):
    created = api.post(
        "/api/tickets",
        json={
            "title": "动态检索 关键词甲乙丙",
            "description": "仅用于验证检索与筛选",
            "priority": "low",
            "assignee": "周七",
        },
    )
    assert created.status_code == 201
    ticket = created.json()
    ticket_id = ticket["id"]

    by_title = get_tickets(api, q="关键词甲乙丙")
    assert by_title["total"] == 1
    assert ids(by_title["items"]) == [ticket_id]

    by_description = get_tickets(api, q="仅用于验证检索")
    assert by_description["total"] == 1
    assert ids(by_description["items"]) == [ticket_id]

    by_assignee = get_tickets(api, assignee="周七")
    assert ids(by_assignee["items"]) == [ticket_id]

    by_priority = get_tickets(api, priority="low", q="关键词甲乙丙")
    assert ids(by_priority["items"]) == [ticket_id]

    patched = api.patch(
        f"/api/tickets/{ticket_id}", json={"status": "resolved", "version": 1}
    )
    assert patched.status_code == 200
    resolved = get_tickets(api, status="resolved", q="关键词甲乙丙")
    assert ids(resolved["items"]) == [ticket_id]
    still_open = get_tickets(api, status="open", q="关键词甲乙丙")
    assert still_open["total"] == 0


def test_sorting_priority_and_updated(api):
    by_priority = get_tickets(api, sort="priority_desc", page_size=50)
    assert [item["priority"] for item in by_priority["items"]] == (
        ["high"] * 6 + ["medium"] * 6 + ["low"] * 3
    )
    assert ids(by_priority["items"][:6]) == [12, 11, 5, 3, 2, 1]
    assert ids(by_priority["items"][6:12]) == [15, 10, 9, 8, 7, 4]
    assert ids(by_priority["items"][12:]) == [14, 13, 6]

    by_updated = get_tickets(api, sort="updated_desc", page_size=50)
    assert ids(by_updated["items"]) == list(range(15, 0, -1))

    updated = api.patch("/api/tickets/1", json={"priority": "low", "version": 1})
    assert updated.status_code == 200
    assert updated.json()["version"] == 2

    by_updated_after = get_tickets(api, sort="updated_desc", page_size=50)
    assert ids(by_updated_after["items"])[0] == 1
    # created_desc is unaffected by the update.
    by_created = get_tickets(api, sort="created_desc", page_size=50)
    assert ids(by_created["items"])[-1] == 1


def test_create_defaults_and_validation(api):
    created = api.post(
        "/api/tickets",
        json={
            "title": "  新工单标题  ",
            "description": "  描述内容  ",
            "priority": "high",
            "assignee": "   ",
        },
    )
    assert created.status_code == 201, created.text
    ticket = created.json()
    assert ticket["id"] == 16
    assert ticket["title"] == "新工单标题"
    assert ticket["description"] == "描述内容"
    assert ticket["status"] == "open"
    assert ticket["priority"] == "high"
    assert ticket["assignee"] == "未分配"
    assert ticket["version"] == 1
    assert ticket["created_at"] == ticket["updated_at"]
    assert ticket["created_at"].endswith("Z")

    listing = get_tickets(api)
    assert listing["total"] == 16
    assert ids(listing["items"])[0] == 16

    minimal = api.post("/api/tickets", json={"title": "只带标题"})
    assert minimal.status_code == 201
    minimal_ticket = minimal.json()
    assert minimal_ticket["description"] == ""
    assert minimal_ticket["priority"] == "medium"
    assert minimal_ticket["assignee"] == "未分配"

    stats = api.get("/api/stats").json()
    assert stats["by_status"] == {"open": 8, "in_progress": 5, "resolved": 4}
    assert stats["by_priority"] == {"low": 3, "medium": 7, "high": 7}

    for payload in (
        {"title": "   "},
        {"description": "missing title"},
        {"title": "x" * 121},
        {"title": "ok", "priority": "urgent"},
        {"title": "ok", "description": "x" * 2001},
    ):
        response = api.post("/api/tickets", json=payload)
        assert response.status_code == 422, f"{payload} -> {response.status_code}"


def test_trim_before_length_limits(api):
    title = "  " + "题" * 120 + "  "
    description = "  " + "述" * 2000 + "  "
    assignee = "  " + "人" * 40 + "  "
    created = api.post(
        "/api/tickets",
        json={"title": title, "description": description, "assignee": assignee},
    )
    assert created.status_code == 201, created.text
    ticket = created.json()
    assert ticket["title"] == "题" * 120
    assert ticket["description"] == "述" * 2000
    assert ticket["assignee"] == "人" * 40


def test_detail_and_not_found(api):
    response = api.get("/api/tickets/1")
    assert response.status_code == 200
    assert response.json()["title"] == "打印机无法双面打印"

    missing = api.get("/api/tickets/9999")
    assert missing.status_code == 404
    assert missing.json() == {"detail": "ticket not found"}

    assert api.get("/api/tickets/not-an-int").status_code == 422


def test_health_spa_fallback_and_api_404(api):
    health = api.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    deep_link = api.get("/tickets/5")
    assert deep_link.status_code == 200
    assert deep_link.text.lstrip().lower().startswith("<!doctype html")

    for path in ("/api/nonexistent", "/api"):
        response = api.get(path)
        assert response.status_code == 404, f"{path} -> {response.status_code}"
        assert response.headers["content-type"].startswith("application/json")

    traversal = api.get("/..%2f..%2f..%2f..%2f..%2f..%2fetc%2fpasswd")
    assert traversal.status_code in (200, 400, 403, 404)
    assert "root:x:0:0" not in traversal.text
    if traversal.status_code == 200:
        assert traversal.text.lstrip().lower().startswith("<!doctype html")


def test_patch_success_version_bump_and_conflict(api):
    before = api.get("/api/tickets/2").json()
    assert before["version"] == 1

    first = api.patch("/api/tickets/2", json={"status": "resolved", "version": 1})
    assert first.status_code == 200, first.text
    after = first.json()
    assert after["version"] == 2
    assert after["status"] == "resolved"
    for key in ("title", "description", "priority", "assignee", "created_at"):
        assert after[key] == before[key]
    assert after["updated_at"] != before["updated_at"]

    second = api.patch("/api/tickets/2", json={"priority": "low", "version": 2})
    assert second.status_code == 200
    second_body = second.json()
    assert second_body["version"] == 3
    assert second_body["priority"] == "low"
    assert second_body["status"] == "resolved"

    stale = api.patch("/api/tickets/2", json={"status": "open", "version": 2})
    assert stale.status_code == 409, stale.text
    conflict = stale.json()
    assert conflict.get("detail") == "version conflict"
    assert conflict.get("current") == second_body
    assert api.get("/api/tickets/2").json() == second_body

    assert api.patch("/api/tickets/2", json={"status": "open"}).status_code == 422
    assert api.patch("/api/tickets/2", json={"status": "open", "version": 0}).status_code == 422
    assert api.patch("/api/tickets/2", json={"status": "done", "version": 3}).status_code == 422
    assert api.patch("/api/tickets/2", json={"title": "   ", "version": 3}).status_code == 422
    assert api.get("/api/tickets/2").json()["version"] == 3

    missing = api.patch("/api/tickets/9999", json={"status": "open", "version": 1})
    assert missing.status_code == 404
    assert missing.json() == {"detail": "ticket not found"}


def test_patch_title_description_assignee_subset(api):
    before = api.get("/api/tickets/3").json()
    first = api.patch(
        "/api/tickets/3", json={"title": "  新标题  ", "version": before["version"]}
    )
    assert first.status_code == 200, first.text
    after_title = first.json()
    assert after_title["title"] == "新标题"
    assert after_title["version"] == before["version"] + 1
    assert after_title["updated_at"] != before["updated_at"]
    for key in ("description", "status", "priority", "assignee", "created_at"):
        assert after_title[key] == before[key]

    second = api.patch(
        "/api/tickets/3",
        json={
            "description": "更新后的描述",
            "assignee": "李四",
            "version": after_title["version"],
        },
    )
    assert second.status_code == 200, second.text
    after_fields = second.json()
    assert after_fields["description"] == "更新后的描述"
    assert after_fields["assignee"] == "李四"
    assert after_fields["title"] == "新标题"
    assert after_fields["status"] == before["status"]
    assert after_fields["priority"] == before["priority"]
    assert after_fields["version"] == after_title["version"] + 1

    third = api.patch(
        "/api/tickets/3",
        json={
            "title": "组合标题",
            "description": "组合描述",
            "assignee": "   ",
            "version": after_fields["version"],
        },
    )
    assert third.status_code == 200, third.text
    after_combo = third.json()
    assert after_combo["title"] == "组合标题"
    assert after_combo["description"] == "组合描述"
    assert after_combo["assignee"] == "未分配"
    assert after_combo["version"] == after_fields["version"] + 1

    boundary = api.patch(
        "/api/tickets/3",
        json={
            "title": "  " + "改" * 120 + "  ",
            "description": "  " + "评" * 2000 + "  ",
            "assignee": "  " + "甲" * 40 + "  ",
            "version": after_combo["version"],
        },
    )
    assert boundary.status_code == 200, boundary.text
    after_boundary = boundary.json()
    assert after_boundary["title"] == "改" * 120
    assert after_boundary["description"] == "评" * 2000
    assert after_boundary["assignee"] == "甲" * 40
    assert after_boundary["version"] == after_combo["version"] + 1

    for payload in (
        {"title": "   ", "version": after_boundary["version"]},
        {"title": "x" * 121, "version": after_boundary["version"]},
        {"description": "x" * 2001, "version": after_boundary["version"]},
        {"assignee": "x" * 41, "version": after_boundary["version"]},
    ):
        response = api.patch("/api/tickets/3", json=payload)
        assert response.status_code == 422, f"{payload} -> {response.status_code}"
    assert api.get("/api/tickets/3").json() == after_boundary


def test_concurrent_updates_same_version(api, server):
    created = api.post("/api/tickets", json={"title": "并发保存测试", "priority": "medium"})
    assert created.status_code == 201
    ticket_id = created.json()["id"]
    url = f"{server.base_url}/api/tickets/{ticket_id}"

    def send_patch(index):
        payload = {
            "status": ["resolved", "in_progress"][index % 2],
            "version": 1,
        }
        with httpx.Client(timeout=20) as client:
            return client.patch(url, json=payload).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(send_patch, range(8)))

    assert statuses.count(200) == 1, statuses
    assert statuses.count(409) == 7, statuses

    final = api.get(f"/api/tickets/{ticket_id}").json()
    assert final["version"] == 2
    assert final["status"] in {"resolved", "in_progress"}


def test_comments_contract(api):
    seeded = api.get("/api/tickets/1/comments")
    assert seeded.status_code == 200
    items = seeded.json()["items"]
    assert ids(items) == [1]
    assert items[0]["ticket_id"] == 1
    assert items[0]["author"] == "张三"
    assert "墨盒" in items[0]["body"]
    assert items[0]["created_at"].endswith("Z")

    created = api.post(
        "/api/tickets/1/comments", json={"author": "测试员", "body": "  已处理  "}
    )
    assert created.status_code == 201, created.text
    comment = created.json()
    assert comment["id"] == 3
    assert comment["ticket_id"] == 1
    assert comment["author"] == "测试员"
    assert comment["body"] == "已处理"

    after = api.get("/api/tickets/1/comments").json()["items"]
    assert ids(after) == [1, 3]
    assert after[-1]["body"] == "已处理"

    assert api.get("/api/tickets/2/comments").json() == {"items": []}
    assert api.get("/api/tickets/9999/comments").status_code == 404
    assert (
        api.post("/api/tickets/9999/comments", json={"author": "a", "body": "b"}).status_code
        == 404
    )

    boundary = api.post(
        "/api/tickets/1/comments",
        json={
            "author": "  " + "作" * 80 + "  ",
            "body": "  " + "文" * 2000 + "  ",
        },
    )
    assert boundary.status_code == 201, boundary.text
    boundary_body = boundary.json()
    assert boundary_body["author"] == "作" * 80
    assert boundary_body["body"] == "文" * 2000

    for payload in (
        {"author": "   ", "body": "x"},
        {"author": "x", "body": "   "},
        {"author": "x"},
        {"body": "x"},
        {"author": "x" * 81, "body": "x"},
    ):
        response = api.post("/api/tickets/1/comments", json=payload)
        assert response.status_code == 422, f"{payload} -> {response.status_code}"


def test_stats_always_have_all_keys_and_reflect_changes(api):
    stats = api.get("/api/stats")
    assert stats.status_code == 200
    assert stats.json() == {
        "by_status": {"open": 6, "in_progress": 5, "resolved": 4},
        "by_priority": {"low": 3, "medium": 6, "high": 6},
    }

    created = api.post("/api/tickets", json={"title": "统计刷新测试", "priority": "high"})
    assert created.status_code == 201
    patched = api.patch("/api/tickets/1", json={"status": "resolved", "version": 1})
    assert patched.status_code == 200

    after = api.get("/api/stats").json()
    assert after["by_status"] == {"open": 6, "in_progress": 5, "resolved": 5}
    assert after["by_priority"] == {"low": 3, "medium": 6, "high": 7}
