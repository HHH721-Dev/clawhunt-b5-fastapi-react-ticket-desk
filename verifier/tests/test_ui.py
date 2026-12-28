"""Browser (black-box UI) tests for the final task specification.

Only `data-testid` hooks and visible text from TASK.md are used; no internal
module, class or CSS class is referenced.
"""

import time
from urllib.parse import parse_qs, urlparse

import httpx
from playwright.sync_api import expect


def rows(page):
    return page.locator('[data-testid="ticket-row"]')


def row(page, ticket_id: int):
    return page.locator(f'[data-testid="ticket-row"][data-ticket-id="{ticket_id}"]')


def row_ids(page):
    return rows(page).evaluate_all("(els) => els.map((el) => Number(el.dataset.ticketId))")


def is_list_request(request) -> bool:
    return request.method == "GET" and urlparse(request.url).path == "/api/tickets"


def is_list_response(response) -> bool:
    return is_list_request(response.request)


def open_home(page, base_url: str):
    page.goto(base_url + "/")
    expect(rows(page).first).to_be_visible()
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 15 条")


def query_of(url: str) -> dict:
    return parse_qs(urlparse(url).query)


def test_initial_render(page, server):
    open_home(page, server.base_url)
    expect(page.locator('[data-testid="page-info"]')).to_have_text("第 1 / 2 页")
    expect(rows(page)).to_have_count(10)
    assert row_ids(page) == [15, 14, 13, 12, 11, 10, 9, 8, 7, 6]

    expect(row(page, 15)).to_contain_text("邮箱登录要求双因素认证")
    expect(row(page, 15).locator('[data-testid="ticket-status"]')).to_have_text("处理中")
    expect(row(page, 15).locator('[data-testid="ticket-priority"]')).to_have_text("中")

    expect(page.locator('[data-testid="stat-open"]')).to_have_text("6")
    expect(page.locator('[data-testid="stat-in_progress"]')).to_have_text("5")
    expect(page.locator('[data-testid="stat-resolved"]')).to_have_text("4")

    expect(page.locator('[data-testid="prev-page"]')).to_be_disabled()
    expect(page.locator('[data-testid="next-page"]')).to_be_enabled()


def test_filters_use_server_params_and_reset_page(page, server):
    open_home(page, server.base_url)
    page.click('[data-testid="next-page"]')
    expect(page.locator('[data-testid="page-info"]')).to_have_text("第 2 / 2 页")
    assert row_ids(page) == [5, 4, 3, 2, 1]

    with page.expect_response(
        lambda r: is_list_response(r) and "status=open" in r.url
    ) as info:
        page.select_option('[data-testid="status-filter"]', "open")
    assert query_of(info.value.url).get("page") == ["1"]
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 6 条")
    expect(page.locator('[data-testid="page-info"]')).to_have_text("第 1 / 1 页")
    assert row_ids(page) == [14, 11, 8, 4, 3, 1]
    expect(page.locator('[data-testid="prev-page"]')).to_be_disabled()
    expect(page.locator('[data-testid="next-page"]')).to_be_disabled()

    with page.expect_response(
        lambda r: is_list_response(r) and "priority=high" in r.url
    ) as info:
        page.select_option('[data-testid="priority-filter"]', "high")
    assert query_of(info.value.url).get("page") == ["1"]
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 3 条")
    assert row_ids(page) == [11, 3, 1]

    with page.expect_response(
        lambda r: is_list_response(r) and "q=" in r.url
    ) as info:
        page.fill('[data-testid="search-input"]', "打印")
    query = query_of(info.value.url)
    assert query.get("q") == ["打印"]
    assert query.get("page") == ["1"]
    assert query.get("status") == ["open"]
    assert query.get("priority") == ["high"]
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 1 条")
    assert row_ids(page) == [1]
    expect(row(page, 1)).to_contain_text("打印机无法双面打印")

    page.fill('[data-testid="search-input"]', "")
    page.select_option('[data-testid="status-filter"]', "")
    page.select_option('[data-testid="priority-filter"]', "")
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 15 条")
    expect(page.locator('[data-testid="page-info"]')).to_have_text("第 1 / 2 页")
    expect(rows(page)).to_have_count(10)


def test_search_is_debounced(page, server):
    open_home(page, server.base_url)
    list_requests = []
    request_times = []

    def collect(request):
        if is_list_request(request):
            list_requests.append(request.url)
            request_times.append(time.monotonic())

    page.on("request", collect)
    page.wait_for_timeout(500)
    list_requests.clear()
    request_times.clear()

    page.locator('[data-testid="search-input"]').press_sequentially("vpn", delay=40)
    last_key = time.monotonic()
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 1 条")
    page.wait_for_timeout(800)
    assert 1 <= len(list_requests) <= 2, list_requests
    assert request_times, "no list request was observed"
    assert request_times[0] - last_key >= 0.24, request_times[0] - last_key
    assert row_ids(page) == [3]


def test_stale_response_does_not_overwrite_newer_query(page, delayed_server):
    open_home(page, delayed_server)
    seen = []

    def collect(request):
        if is_list_request(request):
            seen.append((time.monotonic(), request.url))

    page.on("request", collect)
    # The proxy delays responses for q=打印 by ~0.9s while q=vpn returns fast.
    page.fill('[data-testid="search-input"]', "打印")
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and not any(
        query_of(url).get("q") == ["打印"] for _, url in seen
    ):
        page.wait_for_timeout(20)
    assert any(
        query_of(url).get("q") == ["打印"] for _, url in seen
    ), "the delayed q=打印 request was never issued"
    page.wait_for_timeout(450)
    page.fill('[data-testid="search-input"]', "vpn")

    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 1 条")
    expect(rows(page)).to_have_count(1)
    assert row_ids(page) == [3]
    expect(row(page, 3)).to_contain_text("VPN")

    page.wait_for_timeout(1400)
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 1 条")
    expect(rows(page)).to_have_count(1)
    assert row_ids(page) == [3]
    expect(page.locator('[data-testid="search-input"]')).to_have_value("vpn")


def test_pagination_uses_one_based_page_param(page, server):
    open_home(page, server.base_url)
    with page.expect_response(
        lambda r: is_list_response(r) and "page=2" in r.url
    ) as info:
        page.click('[data-testid="next-page"]')
    assert query_of(info.value.url).get("page") == ["2"]
    expect(page.locator('[data-testid="page-info"]')).to_have_text("第 2 / 2 页")
    expect(rows(page)).to_have_count(5)
    assert row_ids(page) == [5, 4, 3, 2, 1]
    expect(page.locator('[data-testid="prev-page"]')).to_be_enabled()
    expect(page.locator('[data-testid="next-page"]')).to_be_disabled()

    with page.expect_response(
        lambda r: is_list_response(r) and "page=1" in r.url
    ) as info:
        page.click('[data-testid="prev-page"]')
    assert query_of(info.value.url).get("page") == ["1"]
    expect(page.locator('[data-testid="page-info"]')).to_have_text("第 1 / 2 页")
    expect(rows(page)).to_have_count(10)
    assert row_ids(page) == [15, 14, 13, 12, 11, 10, 9, 8, 7, 6]
    expect(page.locator('[data-testid="prev-page"]')).to_be_disabled()


def test_detail_save_updates_row_and_stats_and_persists(page, server):
    open_home(page, server.base_url)
    page.click('[data-testid="ticket-row"][data-ticket-id="12"]')
    expect(page.locator('[data-testid="ticket-detail"]')).to_be_visible()
    expect(page.locator('[data-testid="detail-title"]')).to_have_text("工单系统页面白屏")
    expect(page.locator('[data-testid="detail-description"]')).to_contain_text("控制台")
    expect(page.locator('[data-testid="comment-list"]')).to_contain_text("李四")
    expect(page.locator('[data-testid="comment-list"]')).to_contain_text("已复现")
    expect(page.locator('[data-testid="detail-status"]')).to_have_value("in_progress")

    with page.expect_response(
        lambda r: r.request.method == "PATCH" and r.url.endswith("/api/tickets/12")
    ) as info:
        page.select_option('[data-testid="detail-status"]', "resolved")
        page.click('[data-testid="save-ticket"]')
    assert info.value.status == 200
    payload = info.value.request.post_data_json
    assert payload.get("version") == 1

    expect(page.locator('[data-testid="detail-status"]')).to_have_value("resolved")
    row12 = row(page, 12)
    expect(row12.locator('[data-testid="ticket-status"]')).to_have_text("已解决")
    expect(page.locator('[data-testid="stat-resolved"]')).to_have_text("5")

    page.reload()
    expect(rows(page).first).to_be_visible()
    page.click('[data-testid="ticket-row"][data-ticket-id="12"]')
    expect(page.locator('[data-testid="detail-status"]')).to_have_value("resolved")


def test_conflict_shows_banner_refreshes_and_retry_succeeds(page, server):
    open_home(page, server.base_url)
    page.click('[data-testid="ticket-row"][data-ticket-id="12"]')
    expect(page.locator('[data-testid="detail-title"]')).to_have_text("工单系统页面白屏")
    expect(page.locator('[data-testid="detail-priority"]')).to_have_value("high")

    # Another agent updates the same ticket after the detail was loaded.
    with httpx.Client(base_url=server.base_url, timeout=20) as client:
        external = client.patch(
            "/api/tickets/12", json={"priority": "low", "version": 1}
        )
        assert external.status_code == 200

    with page.expect_response(
        lambda r: r.request.method == "PATCH" and r.url.endswith("/api/tickets/12")
    ) as info:
        page.select_option('[data-testid="detail-status"]', "resolved")
        page.click('[data-testid="save-ticket"]')
    assert info.value.status == 409

    conflict = page.locator('[data-testid="conflict-banner"]')
    expect(conflict).to_be_visible()
    expect(conflict).to_contain_text("冲突")
    # Detail and row are refreshed from err.body.current.
    expect(page.locator('[data-testid="detail-priority"]')).to_have_value("low")
    expect(page.locator('[data-testid="detail-status"]')).to_have_value("in_progress")
    row12 = row(page, 12)
    expect(row12.locator('[data-testid="ticket-priority"]')).to_have_text("低")

    with page.expect_response(
        lambda r: r.request.method == "PATCH" and r.url.endswith("/api/tickets/12")
    ) as info2:
        page.select_option('[data-testid="detail-status"]', "resolved")
        page.click('[data-testid="save-ticket"]')
    assert info2.value.status == 200
    assert info2.value.request.post_data_json.get("version") == 2
    expect(page.locator('[data-testid="detail-status"]')).to_have_value("resolved")
    expect(conflict).to_have_count(0)
    expect(page.locator('[data-testid="stat-resolved"]')).to_have_text("5")

    page.reload()
    expect(rows(page).first).to_be_visible()
    expect(row(page, 12).locator('[data-testid="ticket-status"]')).to_have_text("已解决")
    expect(row(page, 12).locator('[data-testid="ticket-priority"]')).to_have_text("低")


def test_comment_posts_and_persists(page, server):
    open_home(page, server.base_url)
    page.click('[data-testid="ticket-row"][data-ticket-id="12"]')
    expect(page.locator('[data-testid="comment-item"]')).to_have_count(1)
    expect(page.locator('[data-testid="comment-list"]')).to_contain_text("李四")

    page.fill('[data-testid="comment-author"]', "测试员")
    page.fill('[data-testid="comment-body"]', "已定位：接口返回空列表")
    with page.expect_response(
        lambda r: r.request.method == "POST" and r.url.endswith("/api/tickets/12/comments")
    ) as info:
        page.click('[data-testid="submit-comment"]')
    assert info.value.status == 201
    payload = info.value.request.post_data_json
    assert payload.get("author") == "测试员"
    assert payload.get("body") == "已定位：接口返回空列表"

    expect(page.locator('[data-testid="comment-item"]')).to_have_count(2)
    expect(page.locator('[data-testid="comment-list"]')).to_contain_text("测试员")
    expect(page.locator('[data-testid="comment-list"]')).to_contain_text("已定位：接口返回空列表")

    page.reload()
    expect(rows(page).first).to_be_visible()
    page.click('[data-testid="ticket-row"][data-ticket-id="12"]')
    expect(page.locator('[data-testid="comment-item"]')).to_have_count(2)
    expect(page.locator('[data-testid="comment-list"]')).to_contain_text("已定位：接口返回空列表")

    with httpx.Client(base_url=server.base_url, timeout=20) as client:
        stored = client.get("/api/tickets/12/comments").json()["items"]
    assert stored[-1]["author"] == "测试员"
    assert stored[-1]["body"] == "已定位：接口返回空列表"


def test_create_resets_to_page_one_and_refreshes_totals(page, server):
    open_home(page, server.base_url)
    expect(page.locator('[data-testid="stat-open"]')).to_have_text("6")
    page.click('[data-testid="next-page"]')
    expect(page.locator('[data-testid="page-info"]')).to_have_text("第 2 / 2 页")

    page.click('[data-testid="new-ticket-button"]')
    page.fill('[data-testid="title-input"]', "会议室音响没有声音")
    page.fill('[data-testid="description-input"]', "305 会议室音响无输出")
    page.select_option('[data-testid="priority-select"]', "high")
    with page.expect_response(
        lambda r: r.request.method == "POST" and urlparse(r.url).path == "/api/tickets"
    ) as info:
        page.click('[data-testid="submit-ticket"]')
    assert info.value.status == 201
    expect(page.locator('[data-testid="title-input"]')).to_be_hidden()

    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 16 条")
    expect(page.locator('[data-testid="page-info"]')).to_have_text("第 1 / 2 页")
    expect(row(page, 16)).to_contain_text("会议室音响没有声音")
    assert row_ids(page)[0] == 16
    expect(page.locator('[data-testid="stat-open"]')).to_have_text("7")

    page.reload()
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 16 条")
    assert row_ids(page)[0] == 16
    expect(page.locator('[data-testid="stat-open"]')).to_have_text("7")


def test_list_error_shows_banner_and_retry_recovers(page, server):
    state = {"fail": True}

    def handler(route):
        request = route.request
        if state["fail"] and is_list_request(request):
            route.abort()
        else:
            route.continue_()

    page.route("**/api/**", handler)
    page.goto(server.base_url + "/")

    banner = page.locator('[data-testid="error-banner"]')
    expect(banner).to_be_visible()
    expect(banner).to_contain_text("加载失败")
    expect(page.locator('[data-testid="retry-button"]')).to_be_visible()
    expect(page.locator('[data-testid="empty-state"]')).to_have_count(0)

    state["fail"] = False
    page.click('[data-testid="retry-button"]')
    expect(rows(page).first).to_be_visible()
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 15 条")
    expect(page.locator('[data-testid="error-banner"]')).to_have_count(0)
    expect(page.locator('[data-testid="empty-state"]')).to_have_count(0)


def test_empty_state_only_for_successful_empty_result(page, server):
    open_home(page, server.base_url)
    page.fill('[data-testid="search-input"]', "完全不存在的问题xyz")
    empty = page.locator('[data-testid="empty-state"]')
    expect(empty).to_be_visible()
    expect(empty).to_contain_text("没有匹配的工单")
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 0 条")
    expect(page.locator('[data-testid="page-info"]')).to_have_text("第 1 / 1 页")
    expect(page.locator('[data-testid="prev-page"]')).to_be_disabled()
    expect(page.locator('[data-testid="next-page"]')).to_be_disabled()

    page.fill('[data-testid="search-input"]', "")
    expect(page.locator('[data-testid="total-count"]')).to_have_text("共 15 条")
    expect(rows(page)).to_have_count(10)
    expect(empty).to_have_count(0)
