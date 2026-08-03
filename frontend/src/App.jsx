import { LogOut, MessageSquare, ShieldCheck } from "lucide-react";
import { useState } from "react";
import Login from "./pages/Login.jsx";
import EmployeeChat from "./pages/EmployeeChat.jsx";
import AdminDashboard from "./pages/AdminDashboard.jsx";
import { useAuth } from "./hooks/useAuth.js";

export default function App() {
  const auth = useAuth();
  const [view, setView] = useState("primary");

  if (auth.checking) {
    return <div className="app-loading">正在连接企业助手...</div>;
  }

  if (!auth.isAuthenticated) {
    return <Login onLogin={auth.login} />;
  }

  const isAdmin = auth.role === "admin";
  const activeView = isAdmin && view === "admin" ? "admin" : "chat";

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

        <nav className="side-nav" aria-label="主导航">
          <button className={activeView === "chat" ? "active" : ""} onClick={() => setView("primary")}>
            <MessageSquare size={18} />
            <span>员工问答</span>
          </button>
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

      <main className="main-surface">
        {activeView === "admin" ? <AdminDashboard token={auth.token} /> : <EmployeeChat token={auth.token} />}
      </main>
    </div>
  );
}
