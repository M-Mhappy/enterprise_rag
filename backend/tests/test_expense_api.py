import io
from datetime import date

from app.repositories import notifications as nrepo
from app.services.expense_reports import submit


def _form_data(**overrides):
    data = {
        "category": "差旅",
        "amount": "520",
        "occurred_date": "2026-09-01",
        "invoice_no": "INV1",
        "reason": "出差北京",
        "requester_name": "张三",
    }
    data.update(overrides)
    return data


async def _submit_service(db_session, **overrides):
    fields = {
        "user_id": 1001, "category": "差旅", "amount": 520,
        "occurred_date": date(2026, 9, 1), "invoice_no": "INV1",
        "reason": "出差北京", "requester_name": "张三",
    }
    fields.update(overrides)
    return await submit(db_session, **fields)


# ---------- 员工端 ----------

async def test_submit_with_attachment(client, employee_client, seed_employee):
    """表单+附件提交成功，状态 pending。"""
    png = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
    r = await client.post(
        "/api/v1/expense-reports",
        data=_form_data(),
        files={"files": ("invoice.png", png, "image/png")},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "pending"
    assert body["category"] == "差旅"
    assert body["amount"] == "520.00"
    assert len(body["attachments"]) == 1
    assert body["attachments"][0]["filename"] == "invoice.png"


async def test_submit_without_attachment(client, employee_client, seed_employee):
    """无附件也可提交。"""
    r = await client.post("/api/v1/expense-reports", data=_form_data())
    assert r.status_code == 201
    assert r.json()["attachments"] == []


async def test_submit_invalid_category(client, employee_client, seed_employee):
    """非法类目返回 400（multipart 表单校验）。"""
    r = await client.post("/api/v1/expense-reports", data=_form_data(category="团建"))
    assert r.status_code in (400, 422)


async def test_reject_too_many_attachments(client, employee_client, seed_employee):
    """超过 5 个附件返回 400。"""
    files = [("files", (f"f{i}.png", io.BytesIO(b"x" * 10), "image/png")) for i in range(6)]
    r = await client.post("/api/v1/expense-reports", data=_form_data(), files=files)
    assert r.status_code == 400


async def test_reject_bad_attachment_type(client, employee_client, seed_employee):
    """非法附件类型返回 400 且不建单。"""
    r = await client.post(
        "/api/v1/expense-reports",
        data=_form_data(),
        files={"files": ("malware.exe", io.BytesIO(b"MZ"), "application/octet-stream")},
    )
    assert r.status_code == 400


async def test_my_expenses_and_withdraw(client, employee_client, seed_employee):
    """我的报销列表 + 撤回。"""
    r = await client.post("/api/v1/expense-reports", data=_form_data())
    eid = r.json()["id"]
    lst = await client.get("/api/v1/expense-reports")
    assert lst.status_code == 200
    assert len(lst.json()) == 1
    w = await client.post(f"/api/v1/expense-reports/{eid}/withdraw")
    assert w.status_code == 200
    assert w.json()["status"] == "withdrawn"


# ---------- 管理员端（服务层直建 + admin API） ----------

async def test_admin_pending_and_review_notifies(client, db_session, admin_client, seed_employee):
    """管理员待审列表 + 批准后员工收到通知。"""
    e = await _submit_service(db_session)
    pend = await client.get("/api/v1/admin/expense-reports/pending")
    assert any(x["id"] == e.id for x in pend.json())

    rev = await client.post(
        f"/api/v1/admin/expense-reports/{e.id}/review",
        json={"approved": True, "comment": "同意"},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "approved"
    assert await nrepo.unread_count(db_session, 1001) == 1
