import {
  CalendarDays,
  FileText,
  LogOut,
  MessageSquare,
  ReceiptText,
  ShieldCheck,
  DoorOpen,
} from "lucide-react";
import { useState } from "react";
import Login from "./pages/Login.jsx";
import EmployeeChat from "./pages/EmployeeChat.jsx";
import AdminDashboard from "./pages/AdminDashboard.jsx";
import MeetingRooms from "./pages/MeetingRooms.jsx";
import MyLeaves from "./pages/MyLeaves.jsx";
import MyExpenses from "./pages/MyExpenses.jsx";
import NotificationBell from "./components/NotificationBell.jsx";
import { useAuth } from "./hooks/useAuth.js";

const NAV_ITEMS = [
  { id: "chat", label: "政策咨询", icon: MessageSquare },
  { id: "meeting", label: "会议室", icon: DoorOpen },
  { id: "leave", label: "请假", icon: CalendarDays },
  { id: "expense", label: "报销", icon: ReceiptText },
];

export default function App() {
  const auth = useAuth();
  const [view, setView] = useState("chat");

  if (auth.checking) {
    return <div className="app-loading">正在连接企业助手...</div>;
  }

  if (!auth.isAuthenticated) {
    return <Login onLogin={auth.login} />;
  }

  const isAdmin = auth.role === "admin";
  const activeView = view === "admin" ? "admin" : view;

  function renderView() {
    switch (activeView) {
      case "admin":
        return <AdminDashboard token={auth.token} />;
      case "meeting":
        return <MeetingRooms token={auth.token} />;
      case "leave":
        return <MyLeaves token={auth.token} />;
      case "expense":
        return <MyExpenses token={auth.token} />;
      default:
        return <EmployeeChat token={auth.token} />;
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <div className="brand-mark">EC</div>
          <div>
            <div className="brand-title">Enterprise Copilot</div>
            <div className="brand-subtitle">企业知识助手</div>
          </div>
        </div>

        <div className="sidebar-notif">
          <NotificationBell token={auth.token} />
        </div>

        <nav className="side-nav" aria-label="主导航">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              className={activeView === item.id ? "active" : ""}
              onClick={() => setView(item.id)}
            >
              <item.icon size={18} />
              <span>{item.label}</span>
            </button>
          ))}
          {isAdmin && (
            <button className={activeView === "admin" ? "active" : ""} onClick={() => setView("admin")}>
              <ShieldCheck size={18} />
              <span>管理员看板</span>
            </button>
          )}
        </nav>

        <div className="sidebar-footer">
          <div className="user-chip">
            <span>{auth.user?.email}</span>
            <strong>{auth.role}</strong>
          </div>
          <button className="icon-text ghost" onClick={auth.logout}>
            <LogOut size={17} />
            <span>退出</span>
          </button>
        </div>
      </aside>

      <main className="main-surface">{renderView()}</main>
    </div>
  );
}
