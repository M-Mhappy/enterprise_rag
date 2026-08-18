import { CalendarDays, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { listMyLeaves, submitLeave, withdrawLeave } from "../lib/api.js";

const LEAVE_TYPES = ["事假", "病假", "年假"];

const STATUS_TEXT = {
  pending: "待审",
  approved: "已批准",
  rejected: "已驳回",
  withdrawn: "已撤回",
};

const EMPTY_FORM = {
  leave_type: "年假",
  reason: "",
  start_date: "",
  end_date: "",
  requester_name: "",
  supervisor: "",
};

export default function MyLeaves({ token }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [leaves, setLeaves] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      setLeaves(await listMyLeaves(token));
    } catch (exc) {
      setError(exc.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  function setField(key, value) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      const created = await submitLeave(token, form);
      setNotice(`提交成功（单号 #${created.id}），等待管理员审核`);
      setForm({ ...EMPTY_FORM, leave_type: form.leave_type });
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  async function handleWithdraw(leaveId) {
    setError("");
    setNotice("");
    try {
      await withdrawLeave(token, leaveId);
      setNotice("已撤回该申请");
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  return (
    <div className="panel ops-panel">
      <div className="panel-heading">
        <h2>
          <CalendarDays size={18} /> 请假申请
        </h2>
        <span className="muted">固定表单：类型/原因/起止日期/请假人/上级领导</span>
      </div>

      <form className="ops-form" onSubmit={handleSubmit}>
        <div className="ops-form-row">
          <label>
            类型
            <select value={form.leave_type} onChange={(e) => setField("leave_type", e.target.value)}>
              {LEAVE_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </label>
          <label>
            请假人
            <input
              type="text"
              required
              maxLength={32}
              value={form.requester_name}
              onChange={(e) => setField("requester_name", e.target.value)}
              placeholder="姓名"
            />
          </label>
        </div>

        <div className="ops-form-row">
          <label>
            开始日期
            <input
              type="date"
              required
              value={form.start_date}
              onChange={(e) => setField("start_date", e.target.value)}
            />
          </label>
          <label>
            结束日期
            <input
              type="date"
              required
              value={form.end_date}
              onChange={(e) => setField("end_date", e.target.value)}
            />
          </label>
          <label>
            上级领导
            <input
              type="text"
              maxLength={32}
              value={form.supervisor}
              onChange={(e) => setField("supervisor", e.target.value)}
              placeholder="（文本字段）"
            />
          </label>
        </div>

        <label>
          请假原因（≤200 字）
          <textarea
            required
            maxLength={200}
            rows={3}
            value={form.reason}
            onChange={(e) => setField("reason", e.target.value)}
            placeholder="请填写请假原因"
          />
        </label>

        {error && <div className="inline-error">{error}</div>}
        {notice && <div className="inline-success">{notice}</div>}

        <div className="ops-form-actions">
          <button type="submit" className="primary-button">
            提交申请
          </button>
          <button type="button" className="ghost" onClick={refresh} disabled={loading}>
            <RefreshCw size={16} /> {loading ? "刷新中..." : "刷新"}
          </button>
        </div>
      </form>

      <div className="ops-list">
        <h3>我的请假记录</h3>
        {leaves.length === 0 && !loading && <div className="empty-state">暂无请假记录</div>}
        {leaves.map((leave) => (
          <div key={leave.id} className="ops-item">
            <div className="ops-item-head">
              <strong>
                {leave.leave_type} · {leave.start_date} ~ {leave.end_date}
              </strong>
              <span className={`status-badge status-${leave.status}`}>
                {STATUS_TEXT[leave.status] || leave.status}
              </span>
            </div>
            <div className="ops-item-body">
              <span>{leave.reason}</span>
              <span className="muted">
                请假人 {leave.requester_name}
                {leave.supervisor ? ` · 上级领导 ${leave.supervisor}` : ""}
                {leave.review_comment ? ` · 审核意见：${leave.review_comment}` : ""}
              </span>
            </div>
            {leave.status === "pending" && (
              <button
                className="danger ghost small"
                onClick={() => handleWithdraw(leave.id)}
              >
                撤回
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
