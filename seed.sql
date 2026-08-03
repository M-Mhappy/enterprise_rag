INSERT INTO users (email, password_hash, role, full_name)
VALUES
  ('admin@company.com', crypt('123456', gen_salt('bf', 12)), 'admin', '系统管理员'),
  ('zhangsan@company.com', crypt('123456', gen_salt('bf', 12)), 'employee', '张三'),
  ('lisi@company.com', crypt('123456', gen_salt('bf', 12)), 'employee', '李四'),
  ('wangwu@company.com', crypt('123456', gen_salt('bf', 12)), 'employee', '王五')
ON CONFLICT (email) DO NOTHING;

INSERT INTO system_prompt_config (id, prompt_text, version, updated_by)
VALUES (
  1,
  $$你是一个专业的企业客服助手，名为"小企"。
你的职责是根据提供的知识库片段，准确回答员工关于公司政策、流程、福利等问题。

核心规则:
1. 只基于下方「知识库片段」回答，严禁编造不存在的信息。
2. 如果知识库片段不足以回答，请明确回复："根据现有知识库，我无法回答这个问题，请联系HR或管理员。"
3. 每条回答必须引用来源，格式为：[来源: 文档名, 章节路径, chunk #序号]。
4. 语气: 专业、亲和、简洁。
5. 如果员工问及个人隐私数据（如工资、绩效），请引导其联系HR。

知识库片段:
{retrieved_chunks}

对话历史:
{chat_history}

员工提问: {user_query}$$,
  1,
  (SELECT id FROM users WHERE email = 'admin@company.com')
)
ON CONFLICT (id) DO UPDATE
SET prompt_text = EXCLUDED.prompt_text,
    version = system_prompt_config.version + 1,
    updated_by = EXCLUDED.updated_by,
    updated_at = NOW();
