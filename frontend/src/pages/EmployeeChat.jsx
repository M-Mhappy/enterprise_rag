import { Clock3, FileText, MessageCircle, RefreshCw } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import ChatBox from "../components/ChatBox.jsx";
import { apiRequest } from "../lib/api.js";

export default function EmployeeChat({ token }) {
  const [conversations, setConversations] = useState([]);
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    loadHistory();
  }, []);

  async function loadHistory() {
    setError("");
    try {
      const result = await apiRequest("/chat/history?limit=20", { token });
      setConversations(result.conversations || []);
    } catch (exc) {
      setError(exc.message);
    }
  }

  async function openConversation(id) {
    setError("");
    setConversationId(id);
    try {
      const result = await apiRequest(`/chat/history/${id}`, { token });
      setMessages(result.messages || []);
    } catch (exc) {
      setError(exc.message);
    }
  }

  async function ask(question) {
    setPending(true);
    setError("");
    const userMessage = { id: `local-${Date.now()}`, role: "user", content: question, citations: [] };
    setMessages((items) => [...items, userMessage]);
    try {
      const result = await apiRequest("/chat", {
        token,
        method: "POST",
        body: { question, conversation_id: conversationId },
      });
      setConversationId(result.conversation_id);
      setMessages((items) => [
        ...items,
        {
          id: `assistant-${Date.now()}`,
          role: "assistant",
          content: result.answer,
          citations: result.citations || [],
          input_tokens: result.tokens_used?.input || 0,
          output_tokens: result.tokens_used?.output || 0,
          retrieval: result.retrieval,
        },
      ]);
      await loadHistory();
    } catch (exc) {
      setError(exc.message);
    } finally {
      setPending(false);
    }
  }

  const activeTitle = useMemo(() => {
    const found = conversations.find((item) => item.id === conversationId);
    return found?.title || "新对话";
  }, [conversations, conversationId]);

  return (
    <div className="workspace two-column">
      <section className="panel history-panel">
        <div className="panel-heading">
          <div>
            <h2>对话历史</h2>
            <p>最近 20 条</p>
          </div>
          <button className="icon-button" onClick={loadHistory} title="刷新历史">
            <RefreshCw size={17} />
          </button>
        </div>
        <button
          className={`history-item ${conversationId === null ? "active" : ""}`}
          onClick={() => {
            setConversationId(null);
            setMessages([]);
          }}
        >
          <MessageCircle size={17} />
          <span>新对话</span>
        </button>
        <div className="history-list">
          {conversations.map((item) => (
            <button
              key={item.id}
              className={`history-item ${item.id === conversationId ? "active" : ""}`}
              onClick={() => openConversation(item.id)}
            >
              <Clock3 size={16} />
              <span>{item.title}</span>
            </button>
          ))}
        </div>
      </section>

      <section className="panel chat-panel">
        <div className="panel-heading">
          <div>
            <h2>{activeTitle}</h2>
            <p>回答将附带文档名、章节路径和 chunk 序号</p>
          </div>
        </div>

        {error && <div className="inline-error">{error}</div>}

        <div className="messages">
          {messages.length === 0 && (
            <div className="empty-state">
              <FileText size={28} />
              <strong>可以开始提问</strong>
              <span>例如：年假几天？报销需要哪些材料？</span>
            </div>
          )}
          {messages.map((message) => (
            <article key={message.id} className={`message ${message.role}`}>
              <div className="message-role">{message.role === "user" ? "我" : "企业助手"}</div>
              <div className="message-content">{message.content}</div>
              {message.retrieval && (
                <div className="metric-row compact">
                  <span>命中 {message.retrieval.hit_count}</span>
                  <span>Top1 {formatScore(message.retrieval.top1_score)}</span>
                  <span>{message.retrieval.is_zero_hit ? "零召回" : "已召回"}</span>
                </div>
              )}
              {message.citations?.length > 0 && (
                <div className="citation-list">
                  {message.citations.map((item, index) => (
                    <span key={`${item.doc_id}-${item.chunk_index}-${index}`}>
                      {item.doc_name} / {item.section_path} / chunk #{item.chunk_index}
                    </span>
                  ))}
                </div>
              )}
            </article>
          ))}
          {pending && <div className="typing">正在检索知识库并生成回答...</div>}
        </div>

        <ChatBox disabled={pending} onAsk={ask} />
      </section>
    </div>
  );
}

function formatScore(value) {
  if (value === null || value === undefined) {
    return "-";
  }
  return Number(value).toFixed(4);
}
