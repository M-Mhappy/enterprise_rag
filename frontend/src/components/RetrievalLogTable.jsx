export default function RetrievalLogTable({ logs, onSelect }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>时间</th>
            <th>用户</th>
            <th>问题</th>
            <th>命中</th>
            <th>Top1</th>
            <th>状态</th>
            <th>耗时</th>
          </tr>
        </thead>
        <tbody>
          {logs.map((log) => (
            <tr key={log.id} onClick={() => onSelect?.(log)}>
              <td>{formatDateTime(log.created_at)}</td>
              <td>#{log.user_id}</td>
              <td className="truncate">{log.query_text}</td>
              <td>{log.hit_count}</td>
              <td>{formatScore(log.top1_score)}</td>
              <td>
                <span className={log.is_zero_hit ? "status-badge warn" : "status-badge ok"}>
                  {log.is_zero_hit ? "零召回" : "有效"}
                </span>
              </td>
              <td>{(log.embedding_latency_ms || 0) + (log.retrieval_latency_ms || 0)} ms</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function formatDateTime(value) {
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
