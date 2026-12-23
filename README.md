# DeepSeek Chat

一个基于 **React + FastAPI + MySQL** 的 DeepSeek 风格 AI 聊天应用：支持注册登录、SSE 流式输出、会话管理、深度思考、联网搜索、Markdown 流式渲染，以及 Flash / V4 Pro 模型手动切换，使用 Docker Compose 一键部署。

> 规格与设计：[规格设计文档](./docs/规格设计文档.md) ｜ 开发计划：[开发计划文档](./docs/开发计划.md)

## 功能特性

- **账号体系**：用户名 + 密码注册 / 登录，bcrypt 密码哈希，JWT 鉴权，登录态保持与路由守卫
- **会话管理**：会话列表、新建会话、行内重命名、删除确认、切换会话、首条消息自动生成标题、数据按用户隔离
- **SSE 流式对话**：`fetch` + `ReadableStream` 读取 `text/event-stream`，逐字输出，可随时停止并保留已生成内容
- **深度思考**：开关控制 `thinking` 模式，思考过程（`reasoning_content`）在独立折叠面板中流式展示
- **联网搜索**：Flash 使用 DeepSeek 原生 `deepseek_web_search` / `deepseek_read_url` 服务端工具；V4 Pro 由后端调用 Search API 检索并注入上下文；展示搜索进度与参考来源
- **模型切换**：顶栏在 `DeepSeek V4.1 Flash`（`deepseek-flash`）与 `DeepSeek V4 Pro`（`deepseek-v4-pro`）之间切换，偏好随会话记忆
- **Markdown 流式渲染**：GFM 标题、列表、表格、引用、代码块高亮、一键复制代码，未闭合代码块也能正常显示
- **Docker 部署**：前端 Nginx、后端 FastAPI、MySQL 8.4 三个容器，健康检查 + 数据卷持久化

## 技术栈

| 层次 | 技术 |
| --- | --- |
| 前端 | React 18、Vite 6、React Router 6、react-markdown、remark-gfm、rehype-highlight、lucide-react |
| 后端 | FastAPI、Uvicorn、SQLAlchemy 2、PyMySQL、httpx、PyJWT、bcrypt、pydantic-settings |
| 数据库 | MySQL 8.4 |
| 测试 | pytest（SQLite 内存库 + Mock 模式）、Vitest |
| 部署 | Docker 多阶段构建、Docker Compose、Nginx |

## 目录结构

```text
.
├── backend/                 # FastAPI 后端
│   ├── app/
│   │   ├── routers/         # auth / conversations / chat / meta
│   │   ├── services/        # deepseek 适配器、自动标题
│   │   ├── config.py        # 配置
│   │   ├── database.py      # 引擎与会话
│   │   ├── models.py        # ORM 模型
│   │   ├── schemas.py       # Pydantic 模型
│   │   ├── security.py      # bcrypt + JWT
│   │   ├── deps.py          # 当前用户依赖
│   │   └── main.py          # 应用入口
│   ├── tests/               # pytest 测试
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                # React 前端
│   ├── src/
│   │   ├── api/             # REST 客户端、SSE 解析
│   │   ├── context/         # AuthContext
│   │   ├── components/      # 侧边栏、消息、Markdown、输入区等
│   │   ├── pages/           # 登录注册页、聊天页
│   │   └── styles/
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── docs/
│   ├── 规格设计文档.md
│   └── 开发计划.md
├── .githooks/               # 保护 main 的本地 Git 钩子
├── .github/                 # PR 模板与 CI
├── docker-compose.yml
├── .env.example
└── README.md
```

## 快速开始（Docker Compose）

### 前置条件

- Docker Desktop（含 Compose v2）或 Docker Engine + Compose 插件
- 一个 DeepSeek API Key（<https://platform.deepseek.com>）；没有 Key 时可用 Mock 模式体验界面

### 启动

```bash
# 1. 准备环境变量
cp .env.example .env
# 编辑 .env：至少填写 DEEPSEEK_API_KEY；生产环境务必替换 JWT_SECRET 与数据库密码

# 2. 构建并启动三个容器
docker compose up -d --build

# 3. 查看状态（三个服务应为 healthy）
docker compose ps

# 4. 浏览器访问
# http://localhost:8080
```

首次启动 MySQL 初始化需要约 20–40 秒，`backend` 会等待 `db` 健康后启动。

### 常用命令

```bash
docker compose logs -f backend      # 查看后端日志
docker compose restart backend      # 重启后端
docker compose down                 # 停止并移除容器（保留数据卷）
docker compose down -v              # 停止并删除数据卷（清空数据库，慎用）
docker compose up -d --build        # 更新代码后重新构建
```

### 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `FRONTEND_PORT` | `8080` | 前端映射到宿主机的端口 |
| `MYSQL_DATABASE` | `deepseek_chat` | 数据库名 |
| `MYSQL_USER` | `deepseek` | 数据库用户 |
| `MYSQL_PASSWORD` | `deepseek_pass` | 数据库用户密码（建议使用 URL 安全字符） |
| `MYSQL_ROOT_PASSWORD` | `root_pass_change_me` | MySQL root 密码 |
| `JWT_SECRET` | `dev-only-change-me` | JWT 签名密钥，生产必须替换 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `10080` | 登录有效期（分钟） |
| `DEEPSEEK_API_KEY` | 空 | DeepSeek API Key |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | DeepSeek API 地址 |
| `DEEPSEEK_MODEL_FLASH` | `deepseek-flash` | Flash 模型 ID |
| `DEEPSEEK_MODEL_PRO` | `deepseek-v4-pro` | V4 Pro 模型 ID |
| `DEEPSEEK_MOCK` | `false` | 设为 `true` 时不调用真实 API，使用内置演示流（仅开发/演示） |
| `DEEPSEEK_SEARCH_COUNT` | `5` | V4 Pro 降级搜索条数（1–10） |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:8080` | 允许的跨域来源，逗号分隔 |

## 本地开发

### 后端

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

# 方式 A：使用 Docker 只启动 MySQL
docker compose up -d db

# 方式 B：本机已有 MySQL，创建库并设置 DATABASE_URL
# CREATE DATABASE deepseek_chat DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

export DATABASE_URL="mysql+pymysql://deepseek:deepseek_pass@localhost:3306/deepseek_chat?charset=utf8mb4"
export JWT_SECRET="local-dev-secret"
export DEEPSEEK_MOCK=true          # 无 API Key 时启用演示流
# export DEEPSEEK_API_KEY="sk-..."

uvicorn app.main:app --reload --port 8000
```

- API 文档（Swagger）：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/api/health>

运行测试（使用 SQLite 内存库与 Mock 模式，无需 MySQL 与 API Key）：

```bash
cd backend
pip install -r requirements-dev.txt
pytest -q
```

### 前端

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173，/api 代理到 http://localhost:8000
npm test           # Vitest 单元测试
npm run build      # 生产构建
```

## 分支规范

| 分支 | 用途 | 规则 |
| --- | --- | --- |
| `main` | 稳定发布分支 | **禁止直接提交、推送**；仅通过 `dev → main` 的 Pull Request 合入；合并后打版本标签 |
| `dev` | 集成分支 | 所有 `feature/*` 分支从此创建并合并回此分支 |
| `feature/<task>` | 功能开发分支 | 一个任务一个分支，完成后 `--no-ff` 合并到 `dev` 并删除 |

```bash
# 克隆后启用本地保护钩子
git config core.hooksPath .githooks

# 开始新任务
git checkout dev && git pull --ff-only origin dev
git checkout -b feature/<task>
# ... 开发并提交 ...
git checkout dev
git merge --no-ff feature/<task>
git branch -d feature/<task>
git push origin dev

# 发布：在 GitHub 上创建 dev -> main 的 Pull Request，检查通过后合并
git checkout main && git pull --ff-only origin main
git tag -a v1.0.0 -m "release: v1.0.0" && git push origin v1.0.0
```

### 远程 `main` 分支保护（GitHub 设置）

本地钩子只能防止本机误操作，请在 GitHub 仓库 **Settings → Rules → Rulesets**（或 **Branches**）为 `main` 配置：

- 禁止直接推送（Restrict pushes / Block direct pushes），仅允许通过 Pull Request 合入
- Require a pull request before merging
- Require status checks to pass：选择 CI 中的 `backend` 与 `frontend`
- Block force pushes

`.githooks/pre-commit` 与 `.githooks/pre-push` 会在提交或推送 `main` 时直接报错退出。

## API 与 SSE 概览

- 完整接口说明见 [规格设计文档 第 8 节](./docs/规格设计文档.md#8-api-规格)
- SSE 事件协议见 [规格设计文档 第 9 节](./docs/规格设计文档.md#9-sse-协议规格)

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/api/auth/register` | 注册并返回 JWT |
| `POST` | `/api/auth/login` | 登录并返回 JWT |
| `GET` | `/api/auth/me` | 当前用户 |
| `GET` / `POST` | `/api/conversations` | 会话列表 / 新建会话 |
| `GET` / `PATCH` / `DELETE` | `/api/conversations/{id}` | 会话详情 / 重命名或切换模型 / 删除 |
| `GET` | `/api/conversations/{id}/messages` | 会话消息列表 |
| `POST` | `/api/chat/stream` | SSE 流式对话（`start` / `thinking` / `content` / `search` / `done` / `error`） |
| `GET` | `/api/models` | 模型目录与能力 |
| `GET` | `/api/health` | 健康检查 |

## 常见问题

- **没有 DeepSeek API Key 能运行吗？** 可以。在 `.env` 中设置 `DEEPSEEK_MOCK=true`，后端会返回内置的演示流（包含思考过程、联网搜索事件与 Markdown 示例），用于界面演示与联调；生产环境请设为 `false` 并配置真实 Key。
- **回答不是逐字出现？** 检查 Nginx 是否关闭了代理缓冲（`proxy_buffering off`），以及后端是否返回 `X-Accel-Buffering: no`；本项目已内置配置。
- **数据库密码包含特殊字符导致连接失败？** Compose 会把 `MYSQL_PASSWORD` 拼进 `DATABASE_URL`，请使用字母数字组合，或直接设置 `DATABASE_URL` 环境变量覆盖。
- **V4 Pro 的联网搜索和 Flash 有何不同？** Flash 使用 DeepSeek 原生服务端 Web Tools（支持深度思考搜索）；V4 Pro 由后端调用 Search API 检索后注入上下文。两者在前端展示的搜索状态与来源一致。

## 参考文档

- DeepSeek 模型与价格：<https://api-docs.deepseek.com/quick_start/pricing>
- DeepSeek 深度思考：<https://api-docs.deepseek.com/guides/thinking_mode>
- DeepSeek Web Tools：<https://api-docs.deepseek.com/guides/web_tools>
- DeepSeek Search & Fetch：<https://api-docs.deepseek.com/guides/search>
