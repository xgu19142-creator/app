# 个人财务分析 Web App

支付宝 / 微信账单 → 自动清洗入库 → 可视化仪表盘 → AI 消费洞察。

---

## 功能

- 支付宝 CSV、微信 XLSX 账单一键导入，按 order_id 自动去重
- 月份切换、环比对比、按收/支/分类筛选、关键词搜索
- 分类饼图 + 每日趋势柱图
- 自定义分类规则（前端本地）
- AI 消费洞察（SSE 流式输出，支持预算、环比）
- 导出 CSV / 打印 PDF
- 暗色 / 亮色主题切换
- PWA：手机添加到主屏幕

---

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | Next.js 15 (App Router, standalone) + React 19 |
| 样式 | Tailwind CSS v3 + 自定义暗色主题 |
| 图表 | Recharts 2.x |
| 后端 | FastAPI + Uvicorn |
| 数据库 | SQLite（WAL 模式）+ SQLAlchemy 2 + Alembic |
| 数据处理 | Pandas |
| AI | DeepSeek / 任意 OpenAI 兼容接口（SSE 流式）|
| 部署 | Docker Compose（本地）/ Sealos K8s（云端）|

---

## 目录结构

```
app开发/
├── backend/
│   ├── main.py                   # FastAPI 入口，CORS、中间件、路由注册
│   ├── requirements.txt
│   ├── .env.example              # 环境变量模板
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── alembic.ini
│   ├── migrations/               # Alembic 迁移脚本
│   └── app/
│       ├── db.py                 # SQLAlchemy engine（WAL 模式）+ Session
│       ├── rate_limit.py         # slowapi 限流
│       ├── routers/
│       │   ├── health.py         # GET /api/health
│       │   ├── bills.py          # 上传 / 入库 / 月份 / 查询 / 删除
│       │   └── analysis.py       # AI 洞察（SSE 流式 + DB 缓存）
│       ├── services/
│       │   ├── csv_parser.py     # 支付宝 CSV 解析
│       │   ├── wechat_parser.py  # 微信 XLSX 解析
│       │   ├── storage.py        # CRUD（去重、月份缓存、AI 缓存失效）
│       │   └── summary.py        # 纯函数汇总计算
│       └── models/
│           ├── bill.py           # Pydantic 模型
│           └── db_models.py      # SQLAlchemy ORM
│
├── frontend/
│   ├── next.config.mjs           # standalone 模式 + /api/* rewrite
│   ├── Dockerfile                # 多阶段构建（BACKEND_URL 构建期烘入）
│   ├── .dockerignore
│   └── src/
│       ├── app/
│       │   ├── layout.tsx
│       │   ├── page.tsx          # 主仪表盘（所有状态）
│       │   ├── globals.css
│       │   └── api/ping/route.ts # 轻量健康探针
│       ├── components/
│       │   ├── UploadCard.tsx
│       │   ├── SummaryCards.tsx
│       │   ├── RecordTable.tsx
│       │   ├── RecordFilter.tsx
│       │   ├── CategoryPieChart.tsx
│       │   ├── MonthlyTrendChart.tsx
│       │   ├── AiInsightPanel.tsx
│       │   ├── CategoryRulesModal.tsx
│       │   ├── ThemeProvider.tsx
│       │   ├── ThemeToggle.tsx
│       │   └── SWRegistrar.tsx
│       ├── lib/
│       │   ├── api.ts            # 后端 API 封装
│       │   ├── categoryRules.ts  # 自定义分类规则（localStorage）
│       │   ├── month.ts          # 月份工具函数
│       │   └── notifications.ts  # PWA 推送
│       └── types/bill.ts
│
├── sealos/                       # Sealos K8s 部署清单
│   ├── secret.yaml
│   ├── backend.yaml
│   └── frontend.yaml
│
├── docker-compose.yml            # 本地一键启动
├── build-push.ps1                # 构建并推送镜像到 Docker Hub
└── .gitignore
```

---

## 本地运行（Docker，推荐）

```powershell
# 1. 复制后端环境变量并填写 AI Key
copy backend\.env.example backend\.env
# 编辑 backend\.env，填入 AI_API_KEY

# 2. 启动（首次会构建镜像，约 3-5 分钟）
docker compose up -d

# 3. 浏览器打开
# http://localhost:3000
```

停止：
```powershell
docker compose down
```

---

## 本地开发（不用 Docker）

**后端：**
```powershell
cd backend
pip install -r requirements.txt
copy .env.example .env   # 填入 AI_API_KEY
uvicorn main:app --reload --port 8000
```
Swagger 文档：http://localhost:8000/docs

**前端：**
```powershell
cd frontend
npm install
npm run dev
```
页面：http://localhost:3000

---

## 云端部署（Sealos）

### 第一步：推送镜像

```powershell
docker login
.\build-push.ps1 -User 你的DockerHub用户名
```

### 第二步：填写 YAML 占位符

| 文件 | 占位符 | 说明 |
|---|---|---|
| `sealos/secret.yaml` | `<YOUR_AI_API_KEY>` | DeepSeek API Key |
| `sealos/backend.yaml` | `<YOUR_DOCKERHUB_USER>` | Docker Hub 用户名 |
| `sealos/backend.yaml` | `<YOUR_BACKEND_DOMAIN>` | Sealos 分配的后端域名 |
| `sealos/backend.yaml` | `<YOUR_FRONTEND_DOMAIN>` | Sealos 分配的前端域名（CORS 用）|
| `sealos/frontend.yaml` | `<YOUR_DOCKERHUB_USER>` | Docker Hub 用户名 |
| `sealos/frontend.yaml` | `<YOUR_FRONTEND_DOMAIN>` | Sealos 分配的前端域名 |

> 域名在 Sealos 控制台创建 Ingress 时分配，可以先用预期域名填写，部署后确认。

### 第三步：Apply（按顺序）

```bash
kubectl apply -f sealos/secret.yaml
kubectl apply -f sealos/backend.yaml
kubectl apply -f sealos/frontend.yaml
```

---

## API 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| POST | `/api/bills/parse` | 解析账单（不入库） |
| POST | `/api/bills/import` | 解析 + 入库，返回 inserted/skipped/months |
| GET | `/api/bills/months` | 列出所有月份及条数 |
| GET | `/api/bills/records?month=YYYY-MM` | 查询某月记录（支持 limit/offset 分页）|
| GET | `/api/bills/summary?month=YYYY-MM` | 某月聚合汇总（SQL 级计算）|
| DELETE | `/api/bills/month/{month}` | 删除某月全部记录 |
| POST | `/api/analysis/ai-insights` | AI 洞察（SSE 流式，支持 budget / previous_month）|

---

## 使用流程

1. 支付宝 → 我的 → 账单 → 右上角 ⋯ → 开具交易流水证明 → 用于个人对账 → 下载 CSV
2. 微信 → 我 → 服务 → 钱包 → 账单 → 右上角 → 导出账单 → 下载 XLSX
3. 拖拽上传到 Web App，自动入库（重复按 order_id 去重）
4. 选月份查看汇总 / 图表 / 明细，可开启「对比上月」
5. 填写预算（可选）→ 点「AI 分析」→ 流式输出消费洞察

---

## PWA（手机使用）

1. 手机和电脑在同一 WiFi，或访问云端域名
2. Chrome / Safari → 浏览器菜单 → 添加到主屏幕
3. 桌面出现独立 App 图标，全屏运行
