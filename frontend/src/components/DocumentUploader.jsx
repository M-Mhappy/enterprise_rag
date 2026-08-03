import { UploadCloud } from "lucide-react";
import { useRef, useState } from "react";
import { apiRequest } from "../lib/api.js";

export default function DocumentUploader({ token, onUploaded }) {
  const inputRef = useRef(null);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState("");

  async function upload(event) {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    setUploading(true);
    setMessage("");
    const form = new FormData();
    form.append("file", file);
    try {
      const result = await apiRequest("/admin/documents", {
        token,
        method: "POST",
        body: form,
      });
      setMessage(`${result.filename} 已上传，分块 ${result.chunk_count}`);
      await onUploaded?.();
    } catch (exc) {
      setMessage(exc.message || "上传失败");
    } finally {
      setUploading(false);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
    }
  }

  return (
    <div className="upload-strip">
      <input ref={inputRef} type="file" accept=".md,.docx" onChange={upload} />
      <UploadCloud size={20} />
      <span>{uploading ? "正在解析与向量化..." : "上传 Word 或 Markdown 文档"}</span>
      {message && <strong>{message}</strong>}
    </div>
  );
}
