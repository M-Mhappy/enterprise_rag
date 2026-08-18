import { CheckCircle2, ClipboardCheck, Paperclip, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import {
  adminListPendingExpenses,
  adminListPendingLeaves,
  adminReviewExpense,
  adminReviewLeave,
} from "../lib/api.js";

function attachmentUrl(expenseId, attachmentId) {
  const base = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";
  return `${base}/expense-reports/${expenseId}/attachments/${attachmentId}`;
}

export default function ApprovalCenter({ token }) {
  const [leaves, setLeaves] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [expanded, setExpanded] = useState(null); // "leave-3" | "expense-2"

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const [l, e] = await Promise.all([
        adminListPendingLeaves(token),
        adminListPendingExpenses(token),
      ]);
      setLeaves(l);
      setExpenses(e);
    } catch (exc) {
      setError(exc.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleReview(kind, id, approved) {
    let comment = "";
    if (!approved) {
      // 驳回需填意见（可取消）
      comment = window.prompt("请填写驳回意见（可留空）：", "");
      if (comment === null) return;
    }
    setError("");
    setNotice("");
    try {
      if (kind === "leave") {
        await adminReviewLeave(token, id, { approved, comment });
      } else {
        await adminReviewExpense(token, id, { approved, comment });
      }
      setNotice(`${kind === "leave" ? "请假" : "报销"} #${id} 已${approved ? "批准" : "驳回"}`);
      setExpanded(null);
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  function renderLeave(leave) {
    return (
      <div className="ops-item" key={leave.id}>
        <div className="ops-item-head">
          <strong>
            #{leave.id} {leave.leave_type} · {leave.start_date} ~ {leave.end_date}
          </strong>
          <span className="status-badge status-pending">待审</span>
        </div>
        <div className="ops-item-body">
          <span>{leave.reason}</span>
          <span className="muted">
            {leave.requester_name}
            {leave.supervisor ? ` · 上级领导 ${leave.supervisor}` : ""}
          </span>
        </div>
        <div className="ops-item-actions">
          {expanded === `leave-${leave.id}` ? (
            <>
              <button className="ok small" onClick={() => handleReview("leave", leave.id, true)}>
                <CheckCircle2 size={14} /> 确认批准
              </button>
              <button className="danger small" onClick={() => handleReview("leave", leave.id, false)}>
                <XCircle size={14} /> 确认驳回
              </button>
              <button className="ghost small" onClick={() => setExpanded(null)}>
                收起
              </button>
            </>
          ) : (
            <button className="primary-button small" onClick={() => setExpanded(`leave-${leave.id}`)}>
              审核
            </button>
          )}
        </div>
      </div>
    );
  }

  function renderExpense(expense) {
    return (
      <div className="ops-item" key={expense.id}>
        <div className="ops-item-head">
          <strong>
            #{expense.id} {expense.category} · ¥{expense.amount} · {expense.occurred_date}
          </strong>
          <span className="status-badge status-pending">待审</span>
        </div>
        <div className="ops-item-body">
          <span>{expense.reason}</span>
          <span className="muted">
            {expense.requester_name}
            {expense.invoice_no ? ` · 发票号 ${expense.invoice_no}` : ""}
          </span>
          {expense.attachments?.length > 0 && (
            <span className="attachment-links">
              {expense.attachments.map((att) => (
                <a
                  key={att.id}
                  href={attachmentUrl(expense.id, att.id)}
                  target="_blank"
                  rel="noreferrer"
                >
                  <Paperclip size={13} /> {att.filename}
                </a>
              ))}
            </span>
          )}
        </div>
        <div className="ops-item-actions">
          {expanded === `expense-${expense.id}` ? (
            <>
              <button className="ok small" onClick={() => handleReview("expense", expense.id, true)}>
                <CheckCircle2 size={14} /> 确认批准
              </button>
              <button className="danger small" onClick={() => handleReview("expense", expense.id, false)}>
                <XCircle size={14} /> 确认驳回
              </button>
              <button className="ghost small" onClick={() => setExpanded(null)}>
                收起
              </button>
            </>
          ) : (
            <button className="primary-button small" onClick={() => setExpanded(`expense-${expense.id}`)}>
              审核
            </button>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="dashboard-grid admin-scroll-region">
      <section className="panel span-2">
        <h3>
          <ClipboardCheck size={16} /> 待审请假（{leaves.length}）
        </h3>
        {loading && <div className="muted">加载中…</div>}
        {error && <div className="inline-error">{error}</div>}
        {notice && <div className="inline-success">{notice}</div>}
        {!loading && leaves.length === 0 && <div className="empty-state">暂无待审请假</div>}
        {leaves.map(renderLeave)}
      </section>

      <section className="panel span-2">
        <h3>待审报销（{expenses.length}）</h3>
        {!loading && expenses.length === 0 && <div className="empty-state">暂无待审报销</div>}
        {expenses.map(renderExpense)}
      </section>
    </div>
  );
}
