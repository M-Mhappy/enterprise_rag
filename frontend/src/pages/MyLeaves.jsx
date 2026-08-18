import { CalendarDays } from "lucide-react";

export default function MyLeaves({ token }) {
  return (
    <div className="panel">
      <div className="panel-heading">
        <h2>
          <CalendarDays size={18} /> 请假申请
        </h2>
      </div>
      <div className="empty-state">功能建设中…</div>
    </div>
  );
}
