import {
  BarChart3,
  Bot,
  ClipboardCheck,
  FileStack,
  History,
  MessageSquareText,
  RefreshCw,
  Save,
  Search,
  Settings2,
  Trash2,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import ApprovalCenter from "../components/ApprovalCenter.jsx";
import DocumentUploader from "../components/DocumentUploader.jsx";
import MeetingRoomAdmin from "../components/MeetingRoomAdmin.jsx";
import RetrievalLogTable from "../components/RetrievalLogTable.jsx";
import { apiRequest } from "../lib/api.js";

const TABS = [
  { id: "overview", label: "统计", icon: BarChart3 },
  { id: "approval", label: "审批", icon: ClipboardCheck },
  { id: "documents", label: "文档", icon: FileStack },
  { id: "retrieval", label: "召回", icon: Search },
  { id: "tokens", label: "Token", icon: Bot },
  { id: "conversations", label: "对话", icon: MessageSquareText },
  { id: "prompt", label: "Prompt", icon: Settings2 },
];

const PAGE_SIZE = 20;

export default function AdminDashboard({ token }) {
  const [tab, setTab] = useState("overview");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [documents, setDocuments] = useState([]);
  const [retrievalLogs, setRetrievalLogs] = useState([]);
  const [retrievalPage, setRetrievalPage] = useState(1);
  const [retrievalTotal, setRetrievalTotal] = useState(0);
  const [selectedLog, setSelectedLog] = useState(null);
  const [stats, setStats] = useState(null);
  const [tokens, setTokens] = useState(null);
  const [tokenLogs, setTokenLogs] = useState([]);
  const [tokenPage, setTokenPage] = useState(1);
  const [tokenTotal, setTokenTotal] = useState(0);
  const [conversations, setConversations] = useState([]);
  const [conversationDetail, setConversationDetail] = useState(null);
  const [prompt, setPrompt] = useState(null);
  const [promptDraft, setPromptDraft] = useState("");
  const [notice, setNotice] = useState("");
  const [loadingMore, setLoadingMore] = useState("");

  useEffect(() => {
    refreshAll();
  }, []);

  async function refreshAll() {
    setLoading(true);
    setError("");
    try {
      const [docData, logData, statData, tokenData, tokenLogData, convData, promptData] = await Promise.all([
        apiRequest("/admin/documents", { token }),
        apiRequest(`/admin/retrieval-logs?page=1&page_size=${PAGE_SIZE}`, { token }),
        apiRequest("/admin/retrieval-stats?days=7", { token }),
        apiRequest("/admin/tokens", { token }),
        apiRequest(`/admin/token-usage-logs?page=1&page_size=${PAGE_SIZE}`, { token }),
        apiRequest("/admin/conversations?limit=20", { token }),
        apiRequest("/admin/system-prompt", { token }),
      ]);
      setDocuments(docData);
      setRetrievalLogs(logData.logs || []);
      setRetrievalPage(logData.page || 1);
      setRetrievalTotal(logData.total || 0);
      setStats(statData);
      setTokens(tokenData);
      setTokenLogs(tokenLogData.logs || []);
      setTokenPage(tokenLogData.page || 1);
      setTokenTotal(tokenLogData.total || 0);
      setConversations(convData.conversations || []);
      setPrompt(promptData);
      setPromptDraft(promptData.prompt_text || "");
    } catch (exc) {
      setError(exc.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadMoreRetrievalLogs() {
    setLoadingMore("retrieval");
    setError("");
    try {
      const nextPage = retrievalPage + 1;
      const result = await apiRequest(`/admin/retrieval-logs?page=${nextPage}&page_size=${PAGE_SIZE}`, { token });
      setRetrievalLogs((items) => [...items, ...(result.logs || [])]);
      setRetrievalPage(result.page || nextPage);
      setRetrievalTotal(result.total || 0);
    } catch (exc) {
      setError(exc.message);
    } finally {
      setLoadingMore("");
    }
  }

  async function loadMoreTokenLogs() {
    setLoadingMore("tokens");
    setError("");
    try {
      const nextPage = tokenPage + 1;
      const result = await apiRequest(`/admin/token-usage-logs?page=${nextPage}&page_size=${PAGE_SIZE}`, { token });
      setTokenLogs((items) => [...items, ...(result.logs || [])]);
      setTokenPage(result.page || nextPage);
      setTokenTotal(result.total || 0);
    } catch (exc) {
      setError(exc.message);
    } finally {
      setLoadingMore("");
    }
  }

  async function deleteDocument(id) {
    if (!window.confirm(`确认删除文档 #${id}？`)) {
      return;
    }
    setError("");
    try {
      await apiRequest(`/admin/documents/${id}`, { token, method: "DELETE" });
      await refreshAll();
    } catch (exc) {
      setError(exc.message);
    }
  }

  async function openConversation(id) {
    setError("");
    try {
      const result = await apiRequest(`/admin/conversations/${id}`, { token });
      setConversationDetail(result);
    } catch (exc) {
      setError(exc.message);
    }
  }

  async function savePrompt() {
    setNotice("");
    setError("");
    try {
      const result = await apiRequest("/admin/system-prompt", {
        token,
        method: "PUT",
        body: { prompt_text: promptDraft },
      });
      setNotice(`Prompt 已更新到版本 ${result.version}`);
      const next = await apiRequest("/admin/system-prompt", { token });
      setPrompt(next);
      setPromptDraft(next.prompt_text);
    } catch (exc) {
      setError(exc.message);
    }
  }

  const activeTab = useMemo(() => TABS.find((item) => item.id === tab), [tab]);

  return (
    <div className="workspace admin-workspace">
      <section className="panel admin-header">
        <div>
          <h2>{activeTab?.label || "管理员看板"}</h2>
          <p>知识库、召回质量、Token 消耗与全量对话</p>
        </div>
        <button className="icon-text" onClick={refreshAll} disabled={loading}>
          <RefreshCw size={17} />
          <span>{loading ? "刷新中" : "刷新"}</span>
        </button>
      </section>

      <section className="panel tab-panel">
        <div className="tabs" role="tablist">
          {TABS.map((item) => {
            const Icon = item.icon;
            return (
              <button key={item.id} className={tab === item.id ? "active" : ""} onClick={() => setTab(item.id)}>
                <Icon size={17} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
      </section>

      {error && <div className="inline-error">{error}</div>}
      {notice && <div className="inline-success">{notice}</div>}

      {tab === "approval" && <ApprovalCenter token={token} />}
      {tab === "approval" && <MeetingRoomAdmin token={token} />}

      {tab === "overview" && (
        <div className="dashboard-grid admin-scroll-region">
          <Metric title="总查询" value={stats?.total_queries ?? 0} />
          <Metric title="零召回率" value={`${Math.round((stats?.zero_hit_rate || 0) * 100)}%`} />
          <Metric title="平均 Top1" value={formatScore(stats?.avg_top1_score)} />
          <Metric title="Token 总量" value={tokens?.total_tokens ?? 0} />
          <section className="panel span-2">
            <h3>文档引用排行</h3>
            <div className="rank-list">
              {(stats?.top_documents || []).map((item) => (
                <div key={`${item.doc_id}-${item.doc_name}`}>
                  <span>{item.doc_name}</span>
                  <strong>{item.hit_count}</strong>
                </div>
              ))}
            </div>
          </section>
          <section className="panel span-2">
            <h3>用户 Token 消耗</h3>
            <div className="rank-list">
              {(tokens?.per_user || []).map((item) => (
                <div key={item.user_id}>
                  <span>{item.full_name} / {item.email}</span>
                  <strong>{item.total_tokens}</strong>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {tab === "documents" && (
        <section className="panel admin-scroll-panel">
          <div className="panel-heading">
            <div>
              <h3>知识文档</h3>
              <p>上传后会解析、分块、写入 Milvus Lite</p>
            </div>
          </div>
          <DocumentUploader token={token} onUploaded={refreshAll} />
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>文件名</th>
                  <th>分块</th>
                  <th>状态</th>
                  <th>上传时间</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                {documents.map((doc) => (
                  <tr key={doc.id}>
                    <td>{doc.id}</td>
                    <td>{doc.original_filename}</td>
                    <td>{doc.chunk_count}</td>
                    <td><span className="status-badge ok">{doc.status}</span></td>
                    <td>{formatDateTime(doc.created_at)}</td>
                    <td>
                      <button className="icon-button danger" onClick={() => deleteDocument(doc.id)} title="删除文档">
                        <Trash2 size={16} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {tab === "retrieval" && (
        <div className="split-grid admin-scroll-region">
          <section className="panel admin-scroll-panel">
            <h3>召回日志</h3>
            <RetrievalLogTable logs={retrievalLogs} onSelect={setSelectedLog} />
            <TableFooter
              count={retrievalLogs.length}
              total={retrievalTotal}
              loading={loadingMore === "retrieval"}
              onLoadMore={loadMoreRetrievalLogs}
            />
          </section>
          <section className="panel detail-panel admin-scroll-panel">
            <h3>召回片段</h3>
            {selectedLog ? (
              <div className="chunk-stack">
                {selectedLog.retrieved_chunks.length === 0 && (
                  <div className="empty-state small"><History size={24} /><span>本次未查询知识库</span></div>
                )}
                {selectedLog.retrieved_chunks.map((chunk) => (
                  <article key={`${chunk.doc_id}-${chunk.chunk_index}-${chunk.rank}`} className="chunk-card">
                    <div>
                      <strong>{chunk.doc_name}</strong>
                      <span className="chunk-meta">
                        {chunk.injected ? <em>已注入</em> : <em className="muted">未注入</em>}
                        综合 #{chunk.final_rank || chunk.rank} {formatScore(chunk.final_score)}
                      </span>
                    </div>
                    <p>
                      {chunk.section_path} / chunk #{chunk.chunk_index}
                      {" / "}
                      dense {formatRank(chunk.dense_rank)} {formatScore(chunk.dense_score)}
                      {" / "}
                      结构 {formatRank(chunk.structure_rank)} {formatScore(chunk.structure_score)}
                    </p>
                    {(chunk.dense_query_variant || chunk.structure_query_variant) && (
                      <p>
                        {chunk.structure_query_variant ? `结构查询：${chunk.structure_query_variant}` : ""}
                        {chunk.structure_query_variant && chunk.dense_query_variant ? " / " : ""}
                        {chunk.dense_query_variant ? `正文查询：${chunk.dense_query_variant}` : ""}
                      </p>
                    )}
                    {chunk.structure_text && <pre>{chunk.structure_text}</pre>}
                    <pre>{chunk.chunk_text}</pre>
                  </article>
                ))}
              </div>
            ) : (
              <div className="empty-state small"><History size={24} /><span>点击一条日志查看召回片段</span></div>
            )}
          </section>
        </div>
      )}

      {tab === "tokens" && (
        <section className="panel admin-scroll-panel">
          <h3>模型调用明细</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>时间</th>
                  <th>用户</th>
                  <th>模型</th>
                  <th>类型</th>
                  <th>输入</th>
                  <th>输出</th>
                  <th>总量</th>
                </tr>
              </thead>
              <tbody>
                {tokenLogs.map((log) => (
                  <tr key={log.id}>
                    <td>{formatDateTime(log.created_at)}</td>
                    <td>#{log.user_id}</td>
                    <td>{log.model_name}</td>
                    <td>{log.call_type}</td>
                    <td>{log.input_tokens}</td>
                    <td>{log.output_tokens}</td>
                    <td>{log.total_tokens}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <TableFooter
            count={tokenLogs.length}
            total={tokenTotal}
            loading={loadingMore === "tokens"}
            onLoadMore={loadMoreTokenLogs}
          />
        </section>
      )}

      {tab === "conversations" && (
        <div className="split-grid">
          <section className="panel">
            <h3>员工对话</h3>
            <div className="conversation-list">
              {conversations.map((item) => (
                <button key={item.id} onClick={() => openConversation(item.id)}>
                  <span>{item.title}</span>
                  <strong>{item.user_full_name} / {formatDateTime(item.updated_at)}</strong>
                </button>
              ))}
            </div>
          </section>
          <section className="panel detail-panel">
            <h3>对话详情</h3>
            {conversationDetail ? (
              <div className="admin-messages">
                {conversationDetail.messages.map((message) => (
                  <article key={message.id} className={`message ${message.role}`}>
                    <div className="message-role">{message.role}</div>
                    <div className="message-content">{message.content}</div>
                  </article>
                ))}
              </div>
            ) : (
              <div className="empty-state small"><MessageSquareText size={24} /><span>选择一条对话</span></div>
            )}
          </section>
        </div>
      )}

      {tab === "prompt" && (
        <section className="panel prompt-panel">
          <div className="panel-heading">
            <div>
              <h3>System Prompt</h3>
              <p>当前版本 {prompt?.version ?? "-"}，更新后会清除缓存</p>
            </div>
            <button className="icon-text" onClick={savePrompt}>
              <Save size={17} />
              <span>保存</span>
            </button>
          </div>
          <div className="prompt-editor">
            <textarea
              value={promptDraft}
              onChange={(event) => setPromptDraft(event.target.value)}
              aria-label="System Prompt"
            />
          </div>
        </section>
      )}
    </div>
  );
}

function Metric({ title, value }) {
  return (
    <section className="panel metric-card">
      <span>{title}</span>
      <strong>{value}</strong>
    </section>
  );
}

function TableFooter({ count, total, loading, onLoadMore }) {
  const hasMore = count < total;
  return (
    <div className="table-footer">
      <span>已显示 {count} / {total}</span>
      {hasMore && (
        <button className="icon-text ghost" onClick={onLoadMore} disabled={loading}>
          <RefreshCw size={16} />
          <span>{loading ? "加载中" : "加载更多"}</span>
        </button>
      )}
    </div>
  );
}

function formatDateTime(value) {
  if (!value) {
    return "-";
  }
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function formatScore(value) {
  if (value === null || value === undefined) {
    return "-";
  }
  return Number(value).toFixed(4);
}

function formatRank(value) {
  if (value === null || value === undefined) {
    return "#-";
  }
  return `#${value}`;
}
