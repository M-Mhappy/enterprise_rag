import { ReceiptText } from "lucide-react";

export default function MyExpenses({ token }) {
  return (
    <div className="panel">
      <div className="panel-heading">
        <h2>
          <ReceiptText size={18} /> 报销申请
        </h2>
      </div>
      <div className="empty-state">功能建设中…</div>
    </div>
  );
}
