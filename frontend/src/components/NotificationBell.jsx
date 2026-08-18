import { Bell } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { listNotifications, markAllRead } from "../lib/api.js";

export default function NotificationBell({ token }) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const [error, setError] = useState("");
  const panelRef = useRef(null);

  async function refresh() {
    try {
      const data = await listNotifications(token);
      setItems(data.items || []);
      setUnread(data.unread_count || 0);
    } catch (exc) {
      setError(exc.message);
    }
  }

  // 挂载时立即拉取 + 每 30s 轮询
  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 30_000);
    return () => clearInterval(timer);
  }, []);

  // 点击外部关闭
  useEffect(() => {
    function onDocClick(e) {
      if (panelRef.current && !panelRef.current.contains(e.target)) {
        setOpen(false);
      }
    }
    document.addEventListener("click", onDocClick);
    return () => document.removeEventListener("click", onDocClick);
  }, []);

  async function handleMarkAllRead() {
    try {
      await markAllRead(token);
      await refresh();
    } catch (exc) {
      setError(exc.message);
    }
  }

  return (
    <div className="notif-bell" ref={panelRef}>
      <button
        className="icon-button"
        aria-label="通知"
        onClick={() => {
          setOpen((v) => !v);
          if (!open) refresh();
        }}
      >
        <Bell size={18} />
        {unread > 0 && <span className="notif-badge">{unread > 99 ? "99+" : unread}</span>}
      </button>

      {open && (
        <div className="notif-panel">
          <div className="notif-panel-head">
            <strong>通知</strong>
            <button className="ghost small" onClick={handleMarkAllRead}>
              全部已读
            </button>
          </div>
          {error && <div className="inline-error">{error}</div>}
          {items.length === 0 && <div className="empty-state">暂无通知</div>}
          {items.map((n) => (
            <div key={n.id} className={`notif-item${n.is_read ? " read" : ""}`}>
              <strong>{n.title}</strong>
              {n.body && <span>{n.body}</span>}
              <span className="muted">
                {new Date(n.created_at).toLocaleString("zh-CN")}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
