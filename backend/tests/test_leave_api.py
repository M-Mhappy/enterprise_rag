from datetime import date

from app.repositories import notifications as nrepo
from app.services.leave_requests import submit


async def _submit_api(client):
    return await client.post("/api/v1/leave-requests", json={
        "leave_type": "年假",
        "reason": "回老家探亲",
        "start_date": "2026-09-01",
        "end_date": "2026-09-03",
        "requester_name": "张三",
        "supervisor": "李经理",
    })


async def _submit_service(db_session, leave_type="年假", reason="回老家探亲"):
    return await submit(
        db_session, user_id=1001, leave_type=leave_type, reason=reason,
        start_date=date(2026, 9, 1), end_date=date(2026, 9, 3),
        requester_name="张三", supervisor="李经理",
    )


# ---------- 员工端 ----------

async def test_submit_and_list(client, employee_client, seed_employee):
    """员工提交请假单，可在我的列表看到，状态 pending。"""
    r = await _submit_api(client)
    assert r.status_code == 201
    assert r.json()["status"] == "pending"
    lst = await client.get("/api/v1/leave-requests")
    assert lst.status_code == 200
    assert len(lst.json()) == 1
    assert lst.json()[0]["leave_type"] == "年假"


async def test_submit_invalid_type_rejected(client, employee_client, seed_employee):
    """非法假别返回 422。"""
    bad = await client.post("/api/v1/leave-requests", json={
        "leave_type": "婚假", "reason": "x",
        "start_date": "2026-09-01", "end_date": "2026-09-01",
        "requester_name": "张三", "supervisor": "李经理",
    })
    assert bad.status_code == 422


async def test_withdraw(client, employee_client, seed_employee):
    """待审可撤回。"""
    r = await _submit_api(client)
    lid = r.json()["id"]
    w = await client.post(f"/api/v1/leave-requests/{lid}/withdraw")
    assert w.status_code == 200
    assert w.json()["status"] == "withdrawn"


async def test_withdraw_missing_404(client, employee_client, seed_employee):
    """撤回不存在的单返回 404。"""
    w = await client.post("/api/v1/leave-requests/99999/withdraw")
    assert w.status_code == 404


# ---------- 管理员端（服务层直建数据 + admin API 操作） ----------

async def test_admin_pending_list(client, db_session, admin_client, seed_employee):
    """管理员待审列表包含新提交的请假单。"""
    lr = await _submit_service(db_session)
    pend = await client.get("/api/v1/admin/leave-requests/pending")
    assert pend.status_code == 200
    assert any(x["id"] == lr.id for x in pend.json())


async def test_admin_review_notifies_employee(client, db_session, admin_client, seed_employee):
    """管理员批准后，员工收到站内通知（unread_count=1）。"""
    lr = await _submit_service(db_session)
    rev = await client.post(
        f"/api/v1/admin/leave-requests/{lr.id}/review",
        json={"approved": True, "comment": "同意"},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "approved"
    assert await nrepo.unread_count(db_session, 1001) == 1


async def test_reject_then_resubmit(client, db_session, admin_client, seed_employee):
    """驳回后可重交（生成新待审单，保留驳回历史）。"""
    lr = await _submit_service(db_session)
    r1 = await client.post(
        f"/api/v1/admin/leave-requests/{lr.id}/review",
        json={"approved": False, "comment": "人手不足"},
    )
    assert r1.status_code == 200
    assert r1.json()["status"] == "rejected"
    # 驳回后可重交：服务层新建一张
    lr2 = await _submit_service(db_session)
    assert lr2.id != lr.id
    assert lr2.status == "pending"


# ---------- 通知 ----------

async def test_notification_list_and_mark_read(client, db_session, employee_client, seed_employee):
    """员工查看通知列表并标记已读，角标归零。"""
    await nrepo.create(db_session, user_id=1001, title="测试通知", body="",
                       related_type="leave", related_id=1)
    n = await client.get("/api/v1/notifications")
    assert n.status_code == 200
    assert n.json()["unread_count"] == 1
    assert n.json()["items"][0]["title"] == "测试通知"

    await client.post("/api/v1/notifications/read-all")
    n2 = await client.get("/api/v1/notifications")
    assert n2.json()["unread_count"] == 0
