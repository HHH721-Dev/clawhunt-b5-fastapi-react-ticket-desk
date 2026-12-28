"""Persistence and lightweight performance checks."""

import time

import httpx


def test_data_survives_server_restart(launch):
    first = launch("persist.db")
    with httpx.Client(base_url=first.base_url, timeout=20) as client:
        created = client.post(
            "/api/tickets", json={"title": "重启后还在", "priority": "high"}
        )
        assert created.status_code == 201
        ticket_id = created.json()["id"]
        patched = client.patch(
            f"/api/tickets/{ticket_id}", json={"status": "in_progress", "version": 1}
        )
        assert patched.status_code == 200
        commented = client.post(
            f"/api/tickets/{ticket_id}/comments",
            json={"author": "甲", "body": "写入磁盘"},
        )
        assert commented.status_code == 201

    second = launch("persist.db")
    with httpx.Client(base_url=second.base_url, timeout=20) as client:
        ticket = client.get(f"/api/tickets/{ticket_id}")
        assert ticket.status_code == 200, ticket.text
        body = ticket.json()
        assert body["title"] == "重启后还在"
        assert body["status"] == "in_progress"
        assert body["version"] == 2
        comments = client.get(f"/api/tickets/{ticket_id}/comments").json()["items"]
        assert any(item["body"] == "写入磁盘" for item in comments)
        assert client.get("/api/stats").json()["by_status"]["open"] == 6
        # Seed data must not be duplicated after a restart.
        assert client.get("/api/tickets").json()["total"] == 16


def test_list_and_filter_stay_fast_with_many_tickets(server):
    with httpx.Client(base_url=server.base_url, timeout=30) as client:
        for index in range(200):
            response = client.post(
                "/api/tickets",
                json={"title": f"压测工单 {index:03d}", "priority": "medium"},
            )
            assert response.status_code == 201

        timings = []
        for _ in range(10):
            started = time.perf_counter()
            response = client.get(
                "/api/tickets",
                params={"q": "压测工单 199", "page": 1, "page_size": 20},
            )
            timings.append(time.perf_counter() - started)
            assert response.status_code == 200
            assert response.json()["total"] == 1

        started = time.perf_counter()
        wide = client.get(
            "/api/tickets",
            params={"page": 2, "page_size": 50, "sort": "priority_desc"},
        )
        wide_elapsed = time.perf_counter() - started
        assert wide.status_code == 200
        assert len(wide.json()["items"]) == 50
        assert wide.json()["total"] == 215

    assert max(timings) < 0.8, timings
    assert wide_elapsed < 0.8, wide_elapsed
