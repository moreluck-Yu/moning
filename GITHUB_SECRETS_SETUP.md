# GitHub Secrets 配置指南

## 📋 配置步骤

### 1. 进入 GitHub 仓库设置
1. 打开仓库页面
2. 点击 **Settings**
3. 左侧选择 **Secrets and variables** → **Actions**
4. 点击 **New repository secret**

### 2. 配置配图服务

**mengmaai 是唯一的 AI 生图服务。** 未配置或生成失败后直接尝试 Unsplash；图库不可用时依次回退至静态图、纯文字。图片密钥均不影响配置检查。

- **MENGMAAI_API_KEY**：启用首选服务。在仓库 Actions 的 Secrets 中以此名称保存 mengmaai 专用密钥原文，不加引号或 Bearer 前缀。不要放入 Variables、代码、日志或聊天。只在 `GET UP` 步骤注入。
- 默认 POST 到 https://mengmaai.pro/v1/images/generations，模型 gpt-image-2.6-flare，resolution=2k，size=2048 × 1536，n=1。仅需覆盖时设置仓库 **Variable** `MENGMAAI_API_BASE`，默认 https://mengmaai.pro/v1，只使用可信 HTTPS 地址，不含 /images/generations。
- **UNSPLASH_ACCESS_KEY**：可选 Unsplash Access Key。

工作流使用 GitHub 自动提供的 `GITHUB_TOKEN` 和 `github.repository`，无需手动创建这两个 Secret。需具备 Issues 和仓库内容写权限。

### 3. 可选 Secrets

#### **LE_API_KEY**（启用自适应绘图提示词）
- **供应商**：le，使用其提供的 `deepseek-v4.1-flash-1214` 模型，不使用 DeepSeek 官方密钥。
- **Name**: `LE_API_KEY`
- **Secret**: 仅粘贴适用于 `https://elysia.h-e.top/v1` 的专用密钥，不加引号或 `Bearer` 前缀，点击 **Add secret**。不要将密钥写进代码、工作流或聊天。
- 只在 `GET UP` 步骤注入。该服务接收诗句，返回英文提示词；每次配图最多请求一次 LE，完整合规英文正文原样传给 mengmaai，生图重试复用该正文。不复用旧 `OPENAI_API_KEY`。
- 未配置、请求失败或输出不符合格式时，用本地模板继续生图。配置检查通过不代表模型已连通。

#### **TG_TOKEN** / **TG_CHAT_ID** (可选)
- **Name**: `TG_TOKEN`
- **Value**: Telegram Bot Token
- **Name**: `TG_CHAT_ID`
- **Value**: Telegram Chat ID

### 4. 可选环境变量（可放在 workflow 中）
这些不一定需要存为 Secret，代码内已有默认值，仅在需要覆盖时设置：
- `FENXI_MODEL`（默认 `deepseek-v4.1-flash-1214`）
- `LE_API_BASE`（默认 `https://elysia.h-e.top/v1`，只可覆盖为可信服务地址）
- `IMAGE_GENERATION_TIMEOUT`（mengmaai 单次请求超时，默认 60 秒）
- `UNSPLASH_TIMEOUT`
- `OUTPUT_DIR`

GitHub Actions 仅归档本次运行（北京时间）日期子目录中的图片与 Markdown，历史归档保持不动；排除 `OUT_DIR/metrics.jsonl`，并推送到本次运行的分支（`github.ref_name`）。当前工作区中其他未跟踪的历史图片不随首次部署自动批量上传。

## 🚀 测试配置

密钥仅在 GitHub Secrets 中配置。`--dry-run` 不发布，但仍可能调用付费接口并保存文件。进入 AI 生图流程后，日志 `Image prompt source: le` 表示已采用模型输出；`fallback` 表示使用本地模板。
```bash
python moning_main.py --config-check
python moning_main.py --dry-run
```

## 🔍 常见问题

### 1. 配置错误
- 运行 `python moning_main.py --config-check` 查看缺失项

### 2. 发布失败
- 检查 `GITHUB_TOKEN` 是否有 Issues 写权限
- 确认 `GITHUB_REPO` 格式为 `owner/repo`

### 3. 图片生成失败
- 确认已为所选供应商添加对应 Secret，首选服务为 `MENGMAAI_API_KEY`。
- 若覆盖了 `MENGMAAI_API_BASE`，确认地址正确。不要输出密钥或完整响应排查。

---

配置完成后即可运行日常打卡流程。
