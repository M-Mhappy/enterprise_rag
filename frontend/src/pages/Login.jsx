import { LogIn } from "lucide-react";
import { useState } from "react";

export default function Login({ onLogin }) {
  const [email, setEmail] = useState("zhangsan@company.com");
  const [password, setPassword] = useState("123456");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      await onLogin(email.trim(), password);
    } catch (exc) {
      setError(exc.message || "登录失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="login-screen">
      <section className="login-panel">
        <div className="login-heading">
          <div className="brand-mark large">EC</div>
          <div>
            <h1>Enterprise Copilot</h1>
            <p>登录企业知识助手</p>
          </div>
        </div>

        <form className="login-form" onSubmit={handleSubmit}>
          <label>
            邮箱
            <input value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" />
          </label>
          <label>
            密码
            <input
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              type="password"
              autoComplete="current-password"
            />
          </label>
          {error && <div className="form-error">{error}</div>}
          <button className="primary-button" type="submit" disabled={loading}>
            <LogIn size={18} />
            <span>{loading ? "登录中" : "登录"}</span>
          </button>
        </form>

        <div className="quick-accounts">
          <button type="button" onClick={() => setEmail("zhangsan@company.com")}>
            员工账号
          </button>
          <button type="button" onClick={() => setEmail("admin@company.com")}>
            管理员账号
          </button>
        </div>
      </section>
    </main>
  );
}
