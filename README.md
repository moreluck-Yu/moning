# Moning

每日一句中国古典诗词，自动配图，自动打卡。

每天由 GitHub Actions 跑一次：取当天诗句 → 让 AI 把诗意写成英文绘画提示词 → 生成配图 → 连同天气、每日格言一起发布到 GitHub Issue、Telegram 和本地归档。

## 每日流程

```text
获取每日诗词（jinrishici，失败时用内置默认诗句）
        │
        ▼
le · deepseek-v4.1-flash-1214
读取完整「艺术总监」系统提示词 + 当天诗句，生成英文绘画提示词
（失败时回退到本地模板）
        │
        ▼
mengmaai · gpt-image-2.6-flare
POST https://mengmaai.pro/v1/images/generations
resolution=2k  size=2048x1536  n=1
        │ 未配置 / 失败
        ▼
Unsplash 图片匹配 → 静态备选图片 → 纯文字打卡
        │
        ▼
组装打卡内容（诗句、年度进度、天气、每日格言）
        │
        ▼
发布：GitHub Issue + Telegram + 本地文件
        │
        ▼
归档当天 OUT_DIR/YYYY-MM-DD/ 到仓库
```

## 定时与手动运行

- 定时：`.github/workflows/get_up.yml`，`cron: "0 01 * * *"`，即北京时间每天 09:00。
- 手动：Actions → **GET UP** → **Run workflow**，选择分支即可。

> 手动运行会真实调用 le 和 mengmaai（可能产生费用），并发布到已配置的平台。

## 需要的 Secrets

在仓库 **Settings → Secrets and variables → Actions** 中配置，详见 [GITHUB_SECRETS_SETUP.md](GITHUB_SECRETS_SETUP.md)。

| Secret | 用途 | 必需 |
|---|---|---|
| `LE_API_KEY` | le：生成英文绘画提示词 | 推荐 |
| `MENGMAAI_API_KEY` | mengmaai：生成配图 | 推荐 |
| `UNSPLASH_ACCESS_KEY` | Unsplash 备用图库 | 可选 |
| `TG_TOKEN` / `TG_CHAT_ID` | Telegram 推送 | 可选 |
| `TIAN_API_KEY` | 天行数据每日格言 | 可选 |

`GITHUB_TOKEN`、`GITHUB_REPO` 由 Actions 自动提供，无需手动创建。工作流已声明 `contents: write` 与 `issues: write` 权限。

## 可选环境变量

代码中已有默认值，仅在需要覆盖时设置：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `LE_API_BASE` | `https://elysia.h-e.top/v1` | le 接口地址 |
| `FENXI_MODEL` | `deepseek-v4.1-flash-1214` | 提示词模型 |
| `MENGMAAI_API_BASE` | `https://mengmaai.pro/v1` | 生图接口地址（不含 `/images/generations`） |
| `IMAGE_GENERATION_TIMEOUT` | `60` | mengmaai 单次请求超时（秒） |
| `MAX_RETRY_ATTEMPTS` | `3` | 生图重试次数 |
| `RETRY_DELAY_BASE` | `2` | 重试退避基数 |
| `OUTPUT_DIR` | `OUT_DIR` | 输出目录 |
| `TIMEZONE` | `Asia/Shanghai` | 打卡时区 |
| `SENTENCE_API` | `https://v1.jinrishici.com/all` | 每日诗句接口 |
| `GET_UP_ISSUE_NUMBER` | `1` | GitHub Issue 编号 |

## 本地运行

需要 Python 3.10+。

```bash
pip install -r requirements.txt

python moning_main.py --config-check        # 检查配置
python moning_main.py --status              # 查看系统状态
python moning_main.py --dry-run             # 不发布，但仍可能调用付费接口并写文件
python moning_main.py --weather "晴天 20°C" # 实际打卡
python moning_main.py --help                # 全部参数
```

本地运行前需自行设置对应环境变量（如 `LE_API_KEY`、`MENGMAAI_API_KEY`、`GITHUB_TOKEN`、`GITHUB_REPO`）。`--dry-run` 只跳过发布，不会跳过内容生成。

## 输出与归档

```text
OUT_DIR/
├── metrics.jsonl              # 运行指标，不纳入 Git
└── YYYY-MM-DD/
    ├── mengmaai_*.png         # AI 生成配图（也可能是下载的 jpg/webp）
    ├── unsplash_*.jpg         # Unsplash 备用图
    ├── checkin_*.md           # 当日打卡文本
    └── ...
```

- 工作流只暂存并提交**运行当天**（北京时间）日期目录下的作品，不批量带上历史图片。
- `OUT_DIR/metrics.jsonl` 被 `.gitignore` 忽略，工作流首次运行时会从 Git 跟踪中移除，但文件保留在运行环境。

## 模块

| 文件 | 职责 |
|---|---|
| `moning_main.py` | 入口、命令行参数、每日打卡编排 |
| `content_service.py` | 提示词生成（le）、配图生成（mengmaai）、Unsplash / 静态兜底 |
| `publishing_service.py` | 组装打卡内容，发布到 GitHub Issue、Telegram、本地文件 |
| `config.py` | 环境变量与配置 |
| `error_handler.py` | 统一异常与日志记录 |
| `metrics.py` | 指标采集与健康报告 |
| `test_system.py` | 系统测试脚本（含会访问外部服务的检查，按需单独运行用例） |

`get_up.py`、`cichang.py` 是历史独立脚本，当前工作流不会调用它们。

## 文档

- [GITHUB_SECRETS_SETUP.md](GITHUB_SECRETS_SETUP.md) — Secrets 与运行配置（以这份为准）
- [UNSPLASH_SETUP.md](UNSPLASH_SETUP.md) — Unsplash 配置
- [DESIGN.md](DESIGN.md) — 架构设计（部分内容为历史版本）
- [METRICS.md](METRICS.md) — 指标说明
- [POSTMORTEM.md](POSTMORTEM.md)、[ROADMAP.md](ROADMAP.md)、[MIGRATION_GUIDE.md](MIGRATION_GUIDE.md) — 历史复盘与规划

## 已知事项

- 每日诗词接口、le、mengmaai 或 Telegram 都可能偶发超时；程序会记录状态码和错误类别，并按降级链继续。
- 提示词校验只做基本清理，不再强制英文词数（120–180 词仅为创作指导）。
- mengmaai 返回明确的参数类 4xx 时不会重复重试，直接回退 Unsplash。
