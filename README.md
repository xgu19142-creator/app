# 个人财务分析 Web App

支付宝账单 → AI 分析 → 可视化仪表盘。全栈项目，支持手机 PWA 安装。

---

## 目录结构

```
app开发/
├── backend/                    # Python FastAPI 后端
│   ├── main.py                 # 应用入口，CORS 配置，路由注册
│   ├── requirements.txt
│   ├── .env.example            # 环境变量模板（ALIYUN_API_KEY 等）
│   └── app/
│       ├── routers/
│       │   ├── health.py       # GET  /api/health
│       │   ├── bills.py        # POST /api/bills/upload|parse
│       │   └── analysis.py     # POST /api/analysis/summary|ai-insights
│       ├── services/
│       │   └── csv_parser.py   # 支付宝 CSV 解析（GBK 编码，自动探测表头）
│       └── models/
│           └── bill.py         # Pydantic 数据模型
│
├── frontend/                   # Next.js 15 前端
│   ├── package.json
│   ├── tsconfig.json
│   ├── next.config.mjs
│   ├── tailwind.config.ts
│   ├── postcss.config.mjs
│   ├── eslint.config.mjs
│   ├── public/
│   │   ├── manifest.json       # PWA Manifest
│   │   └── icon.svg
│   └── src/
│       ├── app/
│       │   ├── layout.tsx      # 根 Layout + Metadata
│       │   ├── page.tsx        # 主仪表盘页面
│       │   └── globals.css     # 全局样式（暗色主题）
│       ├── components/
│       │   ├── UploadCard.tsx        # 拖拽上传组件
│       │   ├── SummaryCards.tsx      # 收支汇总卡片
│       │   ├── CategoryPieChart.tsx  # 分类饼图（Recharts）
│       │   ├── MonthlyTrendChart.tsx # 每日趋势柱图（Recharts）
│       │   └── AiInsightPanel.tsx    # AI 洞察面板
│       ├── lib/
│       │   └── api.ts          # 后端 API 封装（typed fetch）
│       └── types/
│           └── bill.ts         # 前端 TypeScript 类型定义
│
├── start.bat                   # Windows 一键启动（开两个 cmd 窗口）
├── .gitignore
└── README.md
```

---

## 技术栈

| 层 | 技术 |
|---|---|
| 前端框架 | Next.js 15 (App Router) + React 18 |
| 前端样式 | Tailwind CSS v3 + 自定义暗色主题 |
| 图表 | Recharts 2.x |
| PWA | Web App Manifest |
| 后端框架 | FastAPI + Uvicorn |
| 数据处理 | Pandas |
| AI 层 | 阿里云 DashScope (Qwen) / 任意 OpenAI 兼容接口 |

---

## 快速启动

### 一键启动（Windows）

双击根目录 `start.bat`，会自动开两个 cmd 窗口分别跑前后端。

前提：已完成下面的 [首次安装](#首次安装) 步骤。

---

### 首次安装

#### 1. 后端

```powershell
cd backend
pip install -r requirements.txt

# 复制环境变量并编辑
copy .env.example .env
# 在 .env 中填入 ALIYUN_API_KEY（可复用 MyFirstAgent 项目里的同一个 key）
```

#### 2. 前端

```powershell
cd frontend
pnpm install            # 或 npm install
copy .env.local.example .env.local
```

> 项目脚手架已经手工写好，**无需** `pnpm create next-app`。直接 install 依赖即可。

---

### 手动启动（开发调试）

**终端 1 — 后端：**
```powershell
cd backend
uvicorn main:app --reload --port 8000
```
访问 http://localhost:8000/docs 查看 Swagger 文档。

**终端 2 — 前端：**
```powershell
cd frontend
pnpm dev
```
访问 http://localhost:3000。

---

## API 接口一览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET  | `/api/health`              | 健康检查 |
| POST | `/api/bills/upload`        | 上传 CSV，返回前5条预览 |
| POST | `/api/bills/parse`         | 上传 CSV，返回全量解析数据 |
| POST | `/api/analysis/summary`    | 统计收支汇总、分类汇总 |
| POST | `/api/analysis/ai-insights`| 调用 AI 生成消费洞察 |

---

## 使用流程

1. 打开支付宝 → 我的 → 账单 → 右上角 ⋯ → 开具交易流水证明 → 用于个人对账 → 下载 CSV
2. 在 Web App 主页拖拽 CSV 上传
3. 自动显示：收支汇总、分类饼图、每日趋势
4. 填写本月预算（可选）→ 点「AI 分析」→ 大模型给出消费诊断

---

## PWA 安装（手机直接用）

1. 用 Chrome / Safari 访问 http://你的电脑IP:3000（手机和电脑在同一 WiFi）
2. 浏览器菜单 → 「添加到主屏幕」
3. 桌面会出现独立 App 图标，全屏运行

> 部署到云端后即可在任何设备访问。推荐 Vercel（前端）+ Railway/Fly.io（后端）。

---

## 后续迭代 Roadmap

- [x] FastAPI 后端骨架 + CORS + 路由分层
- [x] 支付宝 CSV 解析（GBK 编码 + 自动探测表头）
- [x] Next.js 15 前端骨架 + 暗色主题
- [x] 拖拽上传 + 解析预览
- [x] 收支汇总卡片 + 分类饼图 + 每日趋势图
- [x] AI 洞察面板（接入 Qwen）
- [x] PWA Manifest（可添加到手机主屏）
- [ ] 流式输出 AI 洞察（SSE）
- [ ] 月份对比（双月切换）
- [ ] 数据持久化（SQLite / Supabase）
- [ ] 自定义分类规则编辑器
- [ ] 预算超标推送（PWA Notifications）
- [ ] 部署上线（Vercel + Fly.io）

---

## 设计决策

- **前后端分离**：后端纯 API，前端可独立部署到 CDN/Vercel。
- **类型安全**：前端 `types/bill.ts` 与后端 `models/bill.py` 字段对齐，减少接口漂移。
- **AI 层抽象**：`analysis.py` 中通过环境变量切换 base_url + model，可无缝切换 Qwen / DeepSeek / OpenAI / 本地模型。
- **CSV 解析鲁棒性**：支付宝 CSV 前几行是说明文本、表头位置不固定、编码是 GBK。`_find_header_row` 自动定位真正的表头行，避免 hard-code 行号。
- **暗色主题优先**：财务数据看久了，暗色更舒服；后续可加 Light 模式切换。
