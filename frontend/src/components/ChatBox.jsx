import { SendHorizonal } from "lucide-react";
import { useState } from "react";

export default function ChatBox({ disabled, onAsk }) {
  const [question, setQuestion] = useState("");

  async function submit(event) {
    event.preventDefault();
    const value = question.trim();
    if (!value || disabled) {
      return;
    }
    setQuestion("");
    await onAsk(value);
  }

  return (
    <form className="chat-box" onSubmit={submit}>
      <textarea
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        placeholder="输入你想查询的公司政策或流程..."
        rows={3}
        onKeyDown={(event) => {
          if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
            submit(event);
          }
        }}
      />
      <button className="send-button" type="submit" disabled={disabled || !question.trim()} title="发送">
        <SendHorizonal size={19} />
      </button>
    </form>
  );
}
