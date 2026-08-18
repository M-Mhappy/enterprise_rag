import { Paperclip, ReceiptText, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { listMyExpenses, submitExpense, withdrawExpense } from "../lib/api.js";

const EXPENSE_CATEGORIES = ["差旅", "办公", "招待", "其他"];
const MAX_ATTACHMENTS = 5;

const STATUS_TEXT = {
  pending: "待审",
  approved: "已批准",
  rejected: "已驳回",
  withdrawn: "已撤回",
};

const EMPTY_FORM = {
  category: "差旅",
  amount: "",
  occurred_date: "",
  invoice_no: "",
  reason: "",
  requester_name: "",
};

export default function MyExpenses({ token }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [files, setFiles] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      setExpenses(await listMyExpenses(token));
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

  function handleFiles(event) {
    const selected = Array.from(event.target.files || []);
    setFiles(selected.slice(0, MAX_ATTACHMENTS));
  }

  function attachmentUrl(expenseId, attachmentId) {
    const base = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";
    return `${base}/expense-reports/${expenseId}/attachments/${attachmentId}`;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      const body = new FormData();
      body.append("category", form.category);
      body.append("amount", form.amount);
      body.append("occurred_date", form.occurred_date);
      body.append("invoice_no", form.invoice_no);
      body.append("reason", form.reason);
      body.append("requester_name", form.requester_name);
      for (const file of files) {
        body.append("files", file);
      }
      const created = await submitExpense(token, body);
      setNotice(`提交成功（单号 #${created.id}），等待管理员审核`);
      setForm(EMPTY_FORM);
      setFiles([]);
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  async function handleWithdraw(expenseId) {
    setError("");
    setNotice("");
    try {
      await withdrawExpense(token, expenseId);
      setNotice("已撤回该报销单");
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  return (
    <div className="panel ops-panel">
      <div className="panel-heading">
        <h2>
          <ReceiptText size={18} /> 报销申请
        </h2>
        <span className="muted">单行明细：类目/金额/日期/发票号/事由 + 发票附件（图片/PDF，≤5 个）</span>
      </div>

      <form className="ops-form" onSubmit={handleSubmit}>
        <div className="ops-form-row">
          <label>
            类目
            <select value={form.category} onChange={(e) => setField("category", e.target.value)}>
              {EXPENSE_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
          <label>
            金额（元）
            <input
              type="number"
              required
              min="0"
              step="0.01"
              value={form.amount}
              onChange={(e) => setField("amount", e.target.value)}
            />
          </label>
          <label>
            发生日期
            <input
              type="date"
              required
              value={form.occurred_date}
              onChange={(e) => setField("occurred_date", e.target.value)}
            />
          </label>
        </div>

        <div className="ops-form-row">
          <label>
            发票号
            <input
              type="text"
              maxLength={64}
              value={form.invoice_no}
              onChange={(e) => setField("invoice_no", e.target.value)}
            />
          </label>
          <label>
            报销人
            <input
              type="text"
              required
              maxLength={32}
              value={form.requester_name}
              onChange={(e) => setField("requester_name", e.target.value)}
            />
          </label>
          <label>
            发票附件（≤{MAX_ATTACHMENTS} 个）
            <input type="file" multiple accept=".jpg,.jpeg,.png,.pdf" onChange={handleFiles} />
          </label>
        </div>

        <label>
          事由（≤200 字）
          <textarea
            required
            maxLength={200}
            rows={3}
            value={form.reason}
            onChange={(e) => setField("reason", e.target.value)}
            placeholder="请填写报销事由"
          />
        </label>

        {files.length > 0 && (
          <div className="muted attachment-preview">
            <Paperclip size={14} /> 已选择 {files.length} 个附件：
            {files.map((f) => f.name).join("、")}
          </div>
        )}

        {error && <div className="inline-error">{error}</div>}
        {notice && <div className="inline-success">{notice}</div>}

        <div className="ops-form-actions">
          <button type="submit" className="primary-button">
            提交报销单
          </button>
          <button type="button" className="ghost" onClick={refresh} disabled={loading}>
            <RefreshCw size={16} /> {loading ? "刷新中..." : "刷新"}
          </button>
        </div>
      </form>

      <div className="ops-list">
        <h3>我的报销记录</h3>
        {expenses.length === 0 && !loading && <div className="empty-state">暂无报销记录</div>}
        {expenses.map((expense) => (
          <div key={expense.id} className="ops-item">
            <div className="ops-item-head">
              <strong>
                {expense.category} · ¥{expense.amount} · {expense.occurred_date}
              </strong>
              <span className={`status-badge status-${expense.status}`}>
                {STATUS_TEXT[expense.status] || expense.status}
              </span>
            </div>
            <div className="ops-item-body">
              <span>{expense.reason}</span>
              <span className="muted">
                报销人 {expense.requester_name}
                {expense.invoice_no ? ` · 发票号 ${expense.invoice_no}` : ""}
                {expense.review_comment ? ` · 审核意见：${expense.review_comment}` : ""}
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
            {expense.status === "pending" && (
              <button
                className="danger ghost small"
                onClick={() => handleWithdraw(expense.id)}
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
