HTML_PAGE = r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Feishu Image Recognition</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f6f7f9;
      --panel: #ffffff;
      --ink: #1f2937;
      --muted: #5b6472;
      --line: #d7dce3;
      --accent: #0f766e;
      --accent-dark: #0b5f59;
      --danger: #b42318;
      --ok: #166534;
      --focus: #2563eb;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      background: var(--bg);
      color: var(--ink);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      line-height: 1.45;
    }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 18px 24px;
      border-bottom: 1px solid var(--line);
      background: #fff;
      position: sticky;
      top: 0;
      z-index: 2;
    }
    h1 {
      margin: 0;
      font-size: 18px;
      font-weight: 700;
      letter-spacing: 0;
    }
    main {
      display: grid;
      grid-template-columns: minmax(280px, 380px) minmax(0, 1fr);
      gap: 18px;
      padding: 18px;
      max-width: 1440px;
      margin: 0 auto;
    }
    section {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      overflow: hidden;
    }
    section > h2 {
      margin: 0;
      padding: 14px 16px;
      border-bottom: 1px solid var(--line);
      font-size: 14px;
    }
    .body {
      padding: 16px;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }
    label {
      display: grid;
      gap: 6px;
      color: var(--muted);
      font-size: 12px;
      font-weight: 600;
    }
    input[type="text"], input[type="number"], input[type="password"], textarea {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 9px 10px;
      color: var(--ink);
      background: #fff;
      font: inherit;
      font-size: 13px;
      outline: none;
    }
    textarea {
      min-height: 360px;
      resize: vertical;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      line-height: 1.5;
    }
    input:focus, textarea:focus {
      border-color: var(--focus);
      box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.14);
    }
    .toggle {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 0 2px;
      color: var(--ink);
      font-size: 13px;
    }
    .toggle input {
      width: 42px;
      height: 22px;
      accent-color: var(--accent);
    }
    .actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
    }
    button {
      min-height: 36px;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 0 12px;
      background: #fff;
      color: var(--ink);
      font-weight: 700;
      cursor: pointer;
    }
    button.primary {
      border-color: var(--accent);
      background: var(--accent);
      color: #fff;
    }
    button.primary:hover { background: var(--accent-dark); }
    button:disabled {
      opacity: 0.55;
      cursor: not-allowed;
    }
    .status {
      display: grid;
      gap: 8px;
      font-size: 13px;
    }
    .status-row {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      border-bottom: 1px solid #edf0f4;
      padding-bottom: 7px;
    }
    .status-row:last-child { border-bottom: 0; }
    .pill {
      display: inline-flex;
      align-items: center;
      min-height: 24px;
      border-radius: 999px;
      padding: 2px 8px;
      background: #e8f5f2;
      color: var(--accent-dark);
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
    }
    .pill.bad {
      background: #fff1f0;
      color: var(--danger);
    }
    .pill.ok {
      background: #ecfdf3;
      color: var(--ok);
    }
    .editor {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 14px;
    }
    .message {
      min-height: 20px;
      color: var(--muted);
      font-size: 13px;
    }
    .message.error { color: var(--danger); }
    @media (max-width: 980px) {
      main { grid-template-columns: 1fr; }
      .editor { grid-template-columns: 1fr; }
    }
    @media (max-width: 640px) {
      header { align-items: flex-start; flex-direction: column; }
      main { padding: 12px; }
      .grid { grid-template-columns: 1fr; }
      textarea { min-height: 300px; }
    }
  </style>
</head>
<body>
  <header>
    <h1>飞书识图与生图文案</h1>
    <div class="actions">
      <button id="refreshBtn" type="button">刷新状态</button>
      <button id="runBtn" type="button">运行一次</button>
      <button id="saveBtn" class="primary" type="button">保存配置</button>
    </div>
  </header>

  <main>
    <section>
      <h2>运行参数</h2>
      <div class="body">
        <div class="status" id="statusBox"></div>
        <div style="height: 14px"></div>
        <div class="grid">
          <label>Ark 模型<input id="ark_model" type="text" /></label>
          <label>目标模型<input id="model_target" type="text" /></label>
          <label>国家<input id="country" type="text" /></label>
          <label>平台<input id="platform" type="text" /></label>
          <label>比例<input id="aspect_ratio" type="text" /></label>
          <label>轮询秒数<input id="poll_interval_seconds" type="number" min="1" step="1" /></label>
          <label>并发数<input id="max_concurrency" type="number" min="1" max="10" step="1" /></label>
          <label>保存密码<input id="config_password" type="password" autocomplete="current-password" /></label>
        </div>
        <label class="toggle">
          <span>启用后台轮询</span>
          <input id="polling_enabled" type="checkbox" />
        </label>
        <div class="message" id="message"></div>
      </div>
    </section>

    <section>
      <h2>Prompt 模板</h2>
      <div class="body editor">
        <label>识图报告 Prompt<textarea id="analysis_prompt"></textarea></label>
        <label>生图文案 Prompt<textarea id="generation_prompt"></textarea></label>
      </div>
    </section>
  </main>

  <script>
    const ids = [
      "polling_enabled",
      "ark_model",
      "model_target",
      "country",
      "platform",
      "aspect_ratio",
      "poll_interval_seconds",
      "max_concurrency",
      "analysis_prompt",
      "generation_prompt"
    ];
    const $ = (id) => document.getElementById(id);

    function setMessage(text, isError = false) {
      $("message").textContent = text || "";
      $("message").className = isError ? "message error" : "message";
    }

    function getForm() {
      return {
        polling_enabled: $("polling_enabled").checked,
        ark_model: $("ark_model").value,
        model_target: $("model_target").value,
        country: $("country").value,
        platform: $("platform").value,
        aspect_ratio: $("aspect_ratio").value,
        poll_interval_seconds: Number($("poll_interval_seconds").value),
        max_concurrency: Number($("max_concurrency").value),
        analysis_prompt: $("analysis_prompt").value,
        generation_prompt: $("generation_prompt").value
      };
    }

    function setForm(config) {
      for (const id of ids) {
        if (id === "polling_enabled") {
          $(id).checked = Boolean(config[id]);
        } else {
          $(id).value = config[id] ?? "";
        }
      }
    }

    function renderStatus(status) {
      const missing = status.missing_env && status.missing_env.length
        ? status.missing_env.join(", ")
        : "无";
      const last = status.last_result || {};
      $("statusBox").innerHTML = `
        <div class="status-row"><span>服务状态</span><span class="pill ${status.configured ? "ok" : "bad"}">${status.configured ? "已配置" : "缺少环境变量"}</span></div>
        <div class="status-row"><span>后台轮询</span><span class="pill">${status.polling_enabled ? "开启" : "关闭"}</span></div>
        <div class="status-row"><span>运行中</span><span>${status.running ? "是" : "否"}</span></div>
        <div class="status-row"><span>处理中</span><span>${status.in_flight ?? 0}</span></div>
        <div class="status-row"><span>上次开始</span><span>${status.last_run_started_at || "-"}</span></div>
        <div class="status-row"><span>上次结束</span><span>${status.last_run_finished_at || "-"}</span></div>
        <div class="status-row"><span>匹配/成功/失败</span><span>${last.matched ?? "-"} / ${last.succeeded ?? "-"} / ${last.failed ?? "-"}</span></div>
        <div class="status-row"><span>缺少变量</span><span>${missing}</span></div>
        <div class="status-row"><span>保存密码</span><span>${status.config_password_enabled ? "已启用" : "未配置"}</span></div>
        <div class="status-row"><span>最近错误</span><span>${status.last_error || "-"}</span></div>
      `;
    }

    async function requestJson(url, options) {
      const res = await fetch(url, options);
      const text = await res.text();
      let data = {};
      if (text) data = JSON.parse(text);
      if (!res.ok) {
        throw new Error(data.detail || text || res.statusText);
      }
      return data;
    }

    async function loadConfig() {
      const config = await requestJson("/api/config");
      setForm(config);
    }

    async function loadStatus() {
      const status = await requestJson("/api/status");
      renderStatus(status);
    }

    async function saveConfig() {
      const password = $("config_password").value;
      if (!password) {
        setMessage("请输入保存密码", true);
        return;
      }
      setMessage("保存中...");
      const saved = await requestJson("/api/config", {
        method: "PUT",
        headers: { "Content-Type": "application/json", "X-Config-Password": password },
        body: JSON.stringify(getForm())
      });
      setForm(saved);
      setMessage("已保存");
      await loadStatus();
    }

    async function runOnce() {
      setMessage("已触发运行...");
      const result = await requestJson("/api/run-once", { method: "POST" });
      setMessage(`运行结果：匹配 ${result.matched ?? 0}，成功 ${result.succeeded ?? 0}，失败 ${result.failed ?? 0}`);
      await loadStatus();
    }

    $("saveBtn").addEventListener("click", () => saveConfig().catch(err => setMessage(err.message, true)));
    $("runBtn").addEventListener("click", () => runOnce().catch(err => setMessage(err.message, true)));
    $("refreshBtn").addEventListener("click", () => loadStatus().catch(err => setMessage(err.message, true)));

    Promise.all([loadConfig(), loadStatus()]).catch(err => setMessage(err.message, true));
  </script>
</body>
</html>"""
