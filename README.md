# A 股研究助手

用自然语言查行情、筛股票、看榜单，再从结果进入个股页核对数据与公告。

当前仓库是 P0 骨架：

- `backend/`：FastAPI + SQLAlchemy（异步）+ JWT 登录 + 积分额度 + PostgreSQL 行情/快照 + DeepSeek 解析 + SSE 对话
- `frontend/`：Next.js 16 + React 19 + Tailwind + lightweight-charts K 线
- `docs/`：技术方案设计文档（V1.28）
- `docker-compose.yml`：PostgreSQL 16 + Redis 7（本机已有 PostgreSQL 18 / Memurai，可直接用）

> 本机已切到 PostgreSQL，并用新浪公开接口灌入 **5,224 只沪深股票** 的最新快照，
> 其中 200 只预拉了 120 个交易日历史，其余股票打开个股页时按需拉取。
> 对话已接入 DeepSeek：模型解析问句生成受控 DSL，后端确定性执行查询，再由模型基于结构化结果写自然回答。
> 没有网络/数据源时可以用 `--demo` 灌 mock 数据；接口契约不变。

## 目录

```text
.
├── backend/
│   ├── app/
│   │   ├── api/routes/      # health / auth / chat / market / screener / stocks / usage
│   │   ├── core/            # 配置、JWT
│   │   ├── db/              # 模型、会话、种子数据
│   │   ├── schemas/         # 请求/响应模型
│   │   ├── services/        # 额度、榜单、数据库读取、LLM 网关
│   │   ├── etl/             # Tushare / 新浪 / demo 数据同步、快照构建
│   │   ├── main.py
│   │   └── mock_data.py
│   ├── tests/
│   ├── pyproject.toml
│   └── .env.example
├── frontend/
│   └── src/app/             # App Router 页面
├── docs/
│   └── A股研究助手-技术方案设计文档.md
├── docker-compose.yml
└── README.md
```

## 快速开始

一键启动（推荐，自动开两个窗口）：

```text
双击项目根目录的 start-dev.cmd
```

后端固定 `8001`，前端固定 `3000`；`frontend/.env.local` 已把 `/api` 代理到 8001。

### 1. 后端

项目根目录已有 `.venv`，直接安装依赖：

```bash
# 在项目根目录
.venv/Scripts/python.exe -m pip install -e "backend[dev]"
```

启动（本机 8000 被其他项目占用，统一用 8001）：

```bash
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
```

也可以直接运行 `backend\scripts\run_api.cmd`。

- API 文档：http://localhost:8001/docs
- 健康检查：http://localhost:8001/api/health
- 首次启动会自动建表并写入套餐。
- 本机 `backend/.env` 已指向 PostgreSQL `astock` 库；换机器时复制 `.env.example`。

### 2. 前端

```bash
cd frontend
npm install        # 首次已安装可跳过
npm run dev
```

打开 http://localhost:3000 。

前端通过 `next.config.ts` 将 `/api/*` 代理到 `http://127.0.0.1:8001`（`frontend/.env.local` 也写好了），所以登录 Cookie 同源可用。

如果换端口：

```bash
# 终端 1：后端换到 8002
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8002

# 终端 2：前端指向 8002
cd frontend
API_BASE_URL=http://127.0.0.1:8002 npm run dev
```

### 3. 开发登录

开发环境不接短信，验证码固定为 `123456`：

- 手机号：任意 11 位，例如 `13800000000`
- 验证码：`123456`

登录后访问 `/chat`；未登录调用 `/api/chat` 会返回 401。

## 已实现的骨架能力

| 能力 | 接口 | 说明 |
| --- | --- | --- |
| 首页看板 | 前端 `/dashboard` | 指数、涨跌分布、行业热度、今日领涨、最新公告、自选一屏汇总 |
| 个股研究档案 | `GET /api/stocks/{symbol}/profile` | 一次返回行情、公司画像、区间指标、财务、公告、同行业样本 |
| 行业全景 | `GET /api/market/industries`、前端 `/sectors` | 一级行业涨跌分布、成交额、领涨股；与上市板块切换查看 |
| 行业与公司画像 | `python -m app.etl.industry` | 东方财富公司基本信息，补齐行业、主营、省份；每周自动同步 |
| 衍生指标 | 快照字段 | 5/20/60 日收益、振幅、量比、120 日高低、20 日均成交额 |
| 融资融券 | `margin_details`、`GET /api/market/capital` | 个股融资余额、融券余额、融资净买入；每日收盘后同步 |
| 北向资金 | `northbound_flows`、`northbound_holdings` | 北向成交额、南向净买入、个股北向持股市值与比例 |
| 龙虎榜 | `dragon_tiger_details`、`dragon_tiger_seats`、`GET /api/market/dragon-tiger` | 最新披露日上榜个股、买卖额、净额、上榜原因、买卖前五席位 |
| 大宗交易 | `block_trades`、`GET /api/market/block-trades` | 最近 60 个交易日逐笔成交、折溢价、买卖方 |
| 股东户数 | `shareholder_counts`、`GET /api/market/shareholders` | 最近披露的股东户数、变化比例、户均市值 |
| 市场事件页 | 前端 `/events` | 龙虎榜 / 大宗交易 / 股东户数 / 分红 / 解禁 / 质押切换查看 |
| 分红送转 | `dividend_plans`、`GET /api/market/dividends` | 最近两年方案、每 10 股派息、送转比例、股息率、进度 |
| 限售解禁 | `unlock_events`、`GET /api/market/unlocks` | 未来 365 天解禁日、股数、市值、占总股本比例 |
| 股权质押 | `pledge_snapshots`、`GET /api/market/pledges` | 最新披露日质押比例、质押市值、质押笔数 |
| ETF | `etf_snapshots`、`GET /api/market/etfs` | 1,700+ 只 ETF 行情、成交额、规模、类型 |
| REITs | `reit_snapshots`、`GET /api/market/reits` | 沪深公募 REITs 行情、资产类型、基金规模 |
| 可转债 | `convertible_bond_snapshots`、`GET /api/market/convertible-bonds` | 可转债行情、转股溢价、正股、评级、发行规模 |
| 交易品种页 | 前端 `/instruments` | ETF / REITs / 可转债切换查看 |
| 行业资金流 | `industry_fund_flows`、`GET /api/market/industry-fund-flow` | 48 个传统行业 + 154 个细分行业的净流入、净占比、领涨股 |
| 常驻数据流 | `python -m app.etl.data_flow` | 盘中定时刷新全市场、收盘建日终快照、定时公告、每周财务；带进程锁和滚动日志 |
| 健康检查 | `GET /api/health`、`/api/health/ready` | 检查数据库、模型配置；核心数据异常时 readiness 返回 503 |
| 数据健康 | `GET /api/health/data`、`python -m app.etl.healthcheck` | 各数据集新鲜度、行数、字段覆盖、最近任务 |
| 生产安全 | 中间件 | CSRF、Redis 限流、安全响应头、TrustedHost；生产环境禁用固定验证码 |
| 开发登录 | `POST /api/auth/login` | 手机号 + 固定验证码；写 HttpOnly Cookie |
| 当前用户/额度 | `GET /api/auth/me`、`GET /api/usage/summary` | 返回套餐、今日/本月剩余积分 |
| 对话 | `POST /api/chat` | 登录 + 扣 1 积分；SSE 返回 status/plan/table/citations/delta/done |
| 对话历史 | `GET /api/sessions`、`GET /api/sessions/{id}/messages`、`PATCH/DELETE /api/sessions/{id}` | 侧栏列出会话，可切回历史并恢复消息、表格；支持重命名和删除 |
| 榜单 | `GET /api/market/rankings` | 涨幅/成交额/换手率/市值；默认排除 ST |
| 市场概览 | `GET /api/market/overview` | 三大指数真实行情 + 全市场涨跌家数；指数来自新浪，家数来自快照 |
| 条件选股 | `GET /api/screener/fields`、`POST /api/screener/query` | 多条件组合、排序、分页；默认排除 ST |
| 表格导出 | `POST /api/screener/export` | 按当前条件导出全部命中为 CSV；带 BOM，Excel 打开中文不乱码 |
| 跨股比较 | `GET /api/stocks/compare` | 2–6 只股票按同一基准归一化为 100，比较多日走势与估值/财务指标 |
| 市场板块 | `GET /api/market/sectors` | 主板/创业板/科创板涨跌分布、成交额和板块领涨股 |
| 行情提醒 | `GET/POST/PATCH/DELETE /api/alerts` | 价格/涨跌幅阈值提醒，分钟轮询时检查并记录触发 |
| 个股 | `GET /api/stocks/search`、`GET /api/stocks/{symbol}` | 行情、K 线、财务优先读数据库 |
| K 线图 | 个股页 | 日 K + 分钟 K，lightweight-charts 蜡烛图 + 成交量；日 K 支持前复权/后复权 |
| 分钟行情 | `GET /api/stocks/{symbol}/kline?period=1m` | 1 分钟 K 线，按需拉取并缓存，页面每分钟自动刷新 |
| 财务数据 | `GET /api/stocks/{symbol}/financials` | 报告期、披露时间、ROE、营收/净利润同比 |
| 财务趋势 | `GET /api/stocks/{symbol}/financials/history` | 最近 8 个报告期营收、净利润、ROE、单季度环比 |
| 品种详情 | 前端 `/instruments/{symbol}` | ETF/REITs/可转债详情 + 120 日 K 线 |
| 公告 | `GET /api/stocks/{symbol}/announcements` | 巨潮公告标题、时间、原文链接 |
| 公告搜索 | `GET /api/announcements/search` | 关键词/证券代码/日期范围检索，分页，原文链接 |
| 数据查看 | 前端 `/data`、`GET /api/market/data-status` | 表数量、最新日期、数据源、涨幅榜 |
| 自选 | `GET/POST/DELETE /api/watchlists...` | 登录后添加/移除自选，显示最新价与涨跌幅 |
| 保存问句 | `GET/POST/PATCH/DELETE /api/saved-queries...` | 保存条件、重跑最新快照、删除 |
| 用量流水 | `GET /api/usage/ledger`、前端 `/usage` | 套餐、剩余额度、模型 token/积分/成本流水 |
| 浏览器通知 | 前端 `/alerts` | 开启后新价格提醒触发时弹出系统通知 |

## 对话历史

- `/chat` 左侧是会话历史侧栏，支持“新对话”；
- 点击历史会话会加载该会话的全部消息，包含当时的表格；
- 会话按最后活跃时间倒序；
- 会话可内联重命名（回车保存、Esc 取消）；
- 每条会话可删除；删除当前会话会回到新对话；
- 消息和表格数据按用户隔离。

## 自选与保存问句

登录后：

- `/watchlist` 添加/移除自选股，显示最新价、涨跌幅；
- 选股页查询后可输入名称保存当前条件；
- `/watchlist` 可重跑保存问句，结果直接在当前页展示；
- 所有自选、保存问句按用户隔离，重复添加同一证券只保留一条。

## 数据落库（ETL）

### 免费真实数据：新浪公开接口（当前已用）

不需要 token，适合先把真实数据跑通。

**全市场最新快照 + 前 200 只历史**：

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.run --sina --limit 6000 --history-limit 200 --history-days 120
```

当前已灌入：

- **5,224 只沪深证券**（全市场最新快照）
- **625,009 条日线**（全市场约 120 个交易日）
- 5,224 条每日估值、5,224 条盘中最新快照、5,224 条日终选股快照
- **5,224 家公司的行业/主营/省份画像**（东财数据中心）
- **4,493 条融资融券明细**（2026-12-10）
- **3,953 条北向持股**（2026-09-30 披露）
- **60 个交易日的沪深港通成交数据**
- **60 条龙虎榜记录、510 条买卖席位**（2026-12-11）
- **4,255 笔大宗交易**（最近 60 个交易日）
- **5,181 条股东户数**（最近披露）
- **14,026 条分红送转方案**（最近两年）
- **1,284 条未来一年解禁事件**
- **2,260 条股权质押**（2026-12-04 披露）
- **1,746 只 ETF** 最新行情
- **100 只公募 REITs** 最新行情
- **303 只可转债** 行情与发行要素
- **202 条行业资金流**（48 个传统行业 + 154 个细分行业）
- **25,649 条财务报告**（最近 8 个报告期）
- **1,392 条公告**（巨潮资讯，最近 7 天）
- **3 条指数行情**（上证、深证、沪深 300）
- **3,600 条 1 分钟 K 线**（600519、000001、002594 各 1200 根，其他按需拉取）

参数：

- `--limit`：拉多少只证券，`6000` 基本覆盖沪深全市场
- `--history-limit`：预拉多少只股票的历史 K 线，默认 200；其余股票打开个股页时按需拉取
- `--history-days`：历史交易日数量，默认 120
- 默认只拉沪深；`--include-bj` 才包含北交所
- 数据来自新浪公开行情接口，仅用于开发/原型；正式生产请换成有授权的数据源

**按需 K 线**：打开某只股票时，如果数据库里只有最新一条，会从新浪拉 120 天历史并写入数据库；
第二次访问直接读库。

### 数据放在哪里、怎么查看

数据库：**PostgreSQL 18**，`127.0.0.1:5432`，库名 `astock`。

PostgreSQL 数据目录：`D:\software\PostgreSQL\data`。

核心表：

| 表 | 内容 |
| --- | --- |
| `securities` | 证券主表 |
| `daily_quotes` | 日线行情 |
| `daily_basic` | 每日估值 |
| `financial_reports` | 财务报告（报告期/披露时间/ROE/同比） |
| `announcements` | 公告元数据 + 原文链接 |
| `minute_quotes` | 1 分钟 K 线（按需缓存） |
| `intraday_snapshot` | 盘中最新快照 |
| `stock_daily_snapshot` | 日终选股快照 |
| `margin_details` | 融资融券个股明细 |
| `northbound_flows` | 沪深港通每日成交 |
| `northbound_holdings` | 北向持股披露 |
| `dragon_tiger_details` | 龙虎榜个股汇总 |
| `dragon_tiger_seats` | 龙虎榜买卖前五席位 |
| `block_trades` | 大宗交易明细 |
| `shareholder_counts` | 股东户数 |
| `dividend_plans` | 分红送转方案 |
| `unlock_events` | 限售解禁 |
| `pledge_snapshots` | 股权质押 |
| `etf_snapshots` | ETF 行情 |
| `reit_snapshots` | REITs 行情 |
| `convertible_bond_snapshots` | 可转债行情与要素 |
| `industry_fund_flows` | 行业资金流 |
| `usage_ledger` | 模型积分流水 |

查看方式：

1. 前端页面：http://localhost:3000/data
2. 命令行概况：

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.status
```

3. 接口：`GET http://localhost:8001/api/market/data-status`
4. pgAdmin 4：`D:\software\PostgreSQL\pgsql\pgAdmin 4`
5. psql：

```powershell
$env:PGPASSFILE = "D:\software\PostgreSQL\pgpass.conf"
& "D:\software\PostgreSQL\pgsql\bin\psql.exe" -h 127.0.0.1 -U postgres -d astock
```

连接密码在 `backend/.env` 里，`.env` 不会提交到代码仓库。

### 财务数据：东方财富数据中心

一次拉某个报告期的全市场财务数据（营收、净利润、ROE、同比），或回填最近多个报告期：

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.financials --report-date 2026-09-30
..\.venv\Scripts\python.exe -m app.etl.financials --history --periods 8
```

### 行业与公司画像：东方财富数据中心

拉取全市场公司基本信息，只补充本地已有证券，不新增退市/非 A 股标的：

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.industry
..\.venv\Scripts\python.exe -m app.etl.industry --no-rebuild
```

更新 `securities.industry`、`industry_detail`、`main_business`、`province`，并重建最新快照。
data_flow 默认每 7 天自动跑一次。

### 融资融券与北向资金：东方财富数据中心

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.capital
..\.venv\Scripts\python.exe -m app.etl.capital --days 120 --no-rebuild
```

- 融资融券：最近一个披露日的个股融资余额、融券余额、融资买入/偿还、融资净买入；
- 北向持股：最近披露日的持股数量、市值、持股比例；
- 沪深港通：最近 60 个交易日的北向/南向成交额与南向净买入；
- 北向每日净买入自 2024 年后不再公开披露，页面不编造该字段。

### 龙虎榜、大宗交易、股东户数：东方财富数据中心

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.events
..\.venv\Scripts\python.exe -m app.etl.events --block-days 120 --no-rebuild
```

- 龙虎榜：最新披露日的上榜个股、买卖额、净额、上榜原因，以及买卖前五营业部席位；
- 大宗交易：最近 N 个交易日的逐笔成交、成交价、折溢价、买卖方；
- 股东户数：每只股票最近一次披露的户数、较上期变化、户均市值；
- 同步后只保留本地已有 A 股，自动过滤可转债等非股票标的。

### 分红、解禁、股权质押：东方财富数据中心

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.corporate
..\.venv\Scripts\python.exe -m app.etl.corporate --dividend-years 3 --unlock-days 180
```

- 分红送转：最近 N 年方案，含每 10 股派息、送转比例、股息率、实施进度、除权日；
- 限售解禁：未来 N 天解禁批次，含解禁股数、解禁市值、占总股本比例、股份类型；
- 股权质押：最新披露日个股质押比例、质押市值、质押笔数和行业；
- 同步后重建快照，把股息率、质押比例和下次解禁占比写入选股字段。

### ETF、REITs、可转债

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.instruments
```

- ETF：新浪基金节点，保存价格、涨跌幅、成交额、换手率、规模，并按名称推断货币/债券/商品/跨境/股票型；
- REITs：上交所 REITs 代码 JS + 深交所产品列表 API 取代码，新浪批量报价，按名称推断产业园/仓储物流/高速/能源/租赁住房/消费等资产类型；
- 可转债：东方财富可转债列表取发行要素，新浪批量报价；按初始转股价和正股价格计算转股溢价；
- 三类品种独立成表，不混入 A 股选股快照。

### 行业资金流：新浪财经

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.industry_flow
```

- 传统行业（broad）：约 48 个板块；
- 细分行业（detail）：约 154 个板块；
- 保存净流入、流入/流出额、净占比、平均涨跌幅、领涨股；
- 金额单位统一为元，比例转百分比；
- 行业页 `/sectors` 的“资金流”标签展示 broad 口径，接口可切换 `flow_type=detail`。

### 公告：巨潮资讯

拉最近 N 天的公告标题、披露时间与原文链接，不镜像全文：

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.run --announcements --announcement-days 7 --announcement-max-pages 50
```

### 分钟 K 线：新浪公开接口

按需预拉指定股票最近 5 个交易日的 1 分钟 K 线：

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.run --minute --symbols 600519.SH,000001.SZ --minute-days 5
```

不指定 `--symbols` 时取市值前 20 只。个股页打开分钟 K 时也会自动按需拉取并缓存；
盘中每 60 秒刷新一次。

### 后端分钟轮询 worker

常驻进程，交易时段每 60 秒更新分钟 K 和 `intraday_snapshot`：

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.minute_poll --interval 60
```

默认轮询范围：

- 所有用户自选股；
- 再补市值前 20 只；
- 单轮最多 50 只，可用 `--max-symbols` 调整；
- 有交易日历时按日历判断，没有则按工作日 + 交易时段判断。

测试一轮（非交易时段也执行）：

```bash
..\.venv\Scripts\python.exe -m app.etl.minute_poll --symbols 600519.SH,000001.SZ --once --force
```

轮询会更新：

- `minute_quotes`：最新 3 根 1 分钟 K；
- `intraday_snapshot`：最新价、时间、成交额、涨跌幅（按昨收计算）；
- 检查已启用的价格/涨跌幅提醒，触发后写入 `triggered_at`。

开机自启：

```text
backend/scripts/run_minute_poll.cmd          # 直接运行
backend/scripts/install_minute_poll_task.ps1 # 管理员 PowerShell 注册计划任务
```

计划任务名：`AStockMinutePoll`，登录时启动，失败自动重试。

### 常驻数据流调度器

`data_flow` 把“让数据流动起来”的几件事合成一个常驻进程：

- 交易时段每 60 秒用新浪批量报价接口刷新全市场，只发约 11 个请求，写 `daily_quotes` / `intraday_snapshot`；
- 行情日期取新浪实时报价里的日期，避免盘中日 K 接口还没有当天 bar 时把价格写到上一交易日；
- 当天首次刷新会带上上一交易日的估值字段并构建当日快照，之后只回写价格、涨跌幅、成交额，看板、榜单和选股结果跟着盘中变化；
- 每个交易日 15:10 后走完整同步，补齐当日 PE/PB/市值/换手率并重建完整日终快照（5/20 日收益、财务指标一次算齐）；
- 每 6 小时同步最近 2 天公告；每周一 10:00 后同步财务、09:00 后同步行业/公司画像；
- 每个交易日 19:00 后同步融资融券、北向持股和沪深港通成交；
- 每个交易日 19:30 后同步龙虎榜、大宗交易和股东户数；
- 每个交易日 19:40 后同步分红、解禁和股权质押，并重建快照；
- 每个交易日 19:50 后同步 ETF、REITs 和可转债行情；
- 每个交易日 20:00 后同步行业资金流；
- 用 PostgreSQL advisory lock 防止多个实例重复跑；日志同时写控制台和 `backend/data_flow.log`（5MB 滚动，保留 5 份）。

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.data_flow

# 测试一轮：强制执行全部任务，跳过财务
..\.venv\Scripts\python.exe -m app.etl.data_flow --once --force --no-financials
```

常用参数：

- `--spot-interval 60`：盘中行情刷新间隔（秒），新浪接口限流时可调回 120/300
- `--eod-time 15:10`：日终快照时间
- `--announcement-interval 360`：公告同步间隔（分钟）
- `--announcement-days 2`：每次同步最近几天
- `--no-financials`：不跑财务同步
- `--log-file data_flow.log`：日志路径

开机自启：

```text
backend/scripts/run_data_flow.cmd          # 直接运行
backend/scripts/install_data_flow_task.ps1 # 管理员 PowerShell 注册计划任务
```

计划任务名：`AStockDataFlow`，登录时启动，失败自动重试。

### 全市场历史 K 线回填

可断点续传：已有足够日线（默认 ≥60 根）的股票自动跳过，缺口逐只补，失败下次重试。

```bash
cd backend

# 先补一批验证
..\.venv\Scripts\python.exe -m app.etl.history_backfill --limit 200

# 补完剩余全部（约 5000 只，预计 40–60 分钟）
..\.venv\Scripts\python.exe -m app.etl.history_backfill
```

参数：

- `--history-days 120`：每只拉多少交易日
- `--min-bars 60`：已有多少根就跳过
- `--sleep 0.15`：请求间隔
- `--no-rebuild`：补完不重建快照

补完后会重建最新 `stock_daily_snapshot`，全市场 5 日/20 日收益和 PE/ROE 筛选都会更完整。

### 离线/演示：灌 mock 数据

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.run --demo
```

### 有 Tushare token：同步生产数据

Tushare 是什么：一个面向量化的 A 股数据 API 平台。注册后在个人中心拿到 token，
不同接口按“积分”开放：基础日线门槛较低，财务/每日估值通常要 2000 积分左右，
分钟/实时接口通常要 5000 积分并单独开通权限。积分可通过完善资料、分享、赞助/充值获得。

在 `backend/.env` 写入：

```env
TUSHARE_TOKEN=你的token
```

同步最近一段时间（内部会按交易日循环，并构建最新快照）：

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.run --sync --start 2026-11-01 --end 2026-12-10
```

注意：没有对应积分/权限时，`daily_basic`、`adj_factor`、分钟接口可能失败；先用 `--sina` 或 `--demo` 跑通链路。

常见错误：

```text
抱歉，您没有接口(daily)的访问权限
```

这说明 token 有效，但账号积分不够/未开通该接口。到 Tushare 个人中心查看积分；`stock_basic`/`daily` 通常要 120 分，`daily_basic`/`fina_indicator`/`adj_factor` 通常要 2000 分，分钟接口通常要 5000 分。权限说明见 https://tushare.pro/document/1?doc_id=108 。

### 数据源怎么选

| 来源 | 费用 | 需要 token | 适合 |
| --- | --- | --- | --- |
| 新浪公开接口 | 免费 | 否 | 开发/原型，当前已接 |
| AKShare | 免费 | 否 | 开发/原型，另一种封装 |
| Tushare Pro | 免费额度 + 积分/付费 | 是 | 生产候选，按交易日批量拉取 |
| Wind / iFinD | 付费授权 | 是（账号） | 正式商业产品 |
| 巨潮 / 交易所 | 公开披露 | 部分需要 | 公告原文与元数据 |

### 关于爬虫

- 公开页面可以低频采集做个人研究，但要遵守 `robots` 和服务条款；
- 不要绕过登录、验证码、付费墙，不要高频请求，不要把抓到的数据批量转发/转售；
- “能爬”不等于“能商用”：行情、公告的展示和再分发可能涉及授权；
- 生产环境建议用 Tushare / Wind / iFinD / 交易所授权数据；公告优先用巨潮/交易所原文链接；
- 当前新浪接口仅用于原型，后续应替换为有授权的数据源。

### 实时变化的数据怎么存

| 数据 | 表 | 写入方式 | 用途 |
| --- | --- | --- | --- |
| 证券主数据 | `securities` | 每日 upsert | 名称、板块、ST、上市状态 |
| 交易日历 | `trading_calendar` | 每年/增量 upsert | 相对日期、区间收益 |
| 日线行情 | `daily_quotes` | 收盘后按 `(symbol, trade_date)` upsert | 历史事实、K 线、区间收益 |
| 每日估值 | `daily_basic` | 收盘后 upsert | 市值、PE、PB、换手 |
| 日终选股快照 | `stock_daily_snapshot` | 收盘后整日重建 | 榜单、选股、个股概览 |
| 盘中最新状态 | `intraday_snapshot` | 盘中每分钟 upsert | “当前最新价/今日涨幅” |
| 分钟历史 | `minute_quotes`（P1） | 分钟闭合后追加 | 分钟 K 线 |

原则：

1. **历史事实不原地改**：日线、分钟线按业务主键幂等写入；只有数据修正才覆盖。
2. **最新状态单独存**：盘中查询只读 `intraday_snapshot`，不扫历史；每个证券每天一条。
3. **查询读快照**：选股/榜单读预计算宽表，不临时 join 财务和估值。
4. **高频数据不落 PG**：不把每个 tick 写进 PostgreSQL；分钟线按分钟聚合后写入，tick 级后续用 TimescaleDB/ClickHouse。
5. **热数据放 Redis**：最新快照、榜单结果、字段字典可缓存；Redis 当前未接入，下一步补。

## PostgreSQL / Redis

本机已检测到并正在使用：

- PostgreSQL 18：`127.0.0.1:5432`，数据库 `astock`
- Memurai（Redis 兼容）：`127.0.0.1:6379`

`backend/.env` 已由本机 pgpass 生成，指向 `astock`。换机器时：

```bash
cp backend/.env.example backend/.env
# 修改 DATABASE_URL
```

如果没有本机 PostgreSQL，可以用 `docker compose up -d` 起 PostgreSQL 16 + Redis 7，
再把 `DATABASE_URL` 改成：

```env
DATABASE_URL=postgresql+asyncpg://astock:astock@localhost:5432/astock
```

### Alembic 迁移

Alembic 已接入，配置在 `backend/alembic.ini` 和 `backend/alembic/`，数据库地址自动读取 `backend/.env`。

新数据库：

```bash
cd backend
..\.venv\Scripts\alembic.exe upgrade head
```

已有数据库（当前 `astock` 已执行）：

```bash
..\.venv\Scripts\alembic.exe stamp head
```

以后改表：

```bash
..\.venv\Scripts\alembic.exe revision --autogenerate -m "add xxx"
..\.venv\Scripts\alembic.exe upgrade head
```

当前基线是 `0001_baseline`，按 SQLAlchemy metadata 建全部表；JSONB、分区等 PostgreSQL 专属优化后续用新迁移加。

## DeepSeek

`backend/.env` 中填入：

```env
LLM_PROVIDER=deepseek
LLM_API_KEY=sk-...
LLM_MODEL=deepseek-flash
LLM_BASE_URL=https://api.deepseek.com
```

未配置密钥时，对话接口不会发起外部请求，会走规则兜底（涨幅/成交额/PE 等常见问法）。

已实现的对话链路：

```text
用户问句
→ DeepSeek 解析 QueryPlan（意图/条件/排序/数量）
→ 后端字段、运算符白名单校验
→ 查 PostgreSQL（榜单/选股/个股/财务/公告）
→ 表格和数字由后端查询直接产生
→ DeepSeek 基于结构化结果写自然中文回答
→ SSE 返回 plan/table/citations/delta/done
```

- SSE 首包：`/api/chat` 由 `src/app/api/chat/route.ts` 流式透传，绕过 Next rewrite 的缓冲；
  连接建立后先发 `status` 事件（“正在理解你的问题…”），解析/查库期间用户也能立即看到反馈；
- 解析和查库拆开：解析完成立即发 `plan`，再查库、出表格，最后流式写回答；
- 普通问候、闲聊、术语解释直接用模型回答，并带最近几轮对话上下文；
- 数据回答只允许引用结构化结果里的数字，避免模型编造；
- 模型返回非法 JSON 或调用失败时，自动回退到规则解析；
- 对话不再是固定话术，回答会更自然，不再机械复述；
- 生产用 Nginx 反代时需设置 `proxy_buffering off`，否则 SSE 仍会被缓冲。

### Plan 缓存

- 同一问句 + 同一交易日 + 同一上一轮上下文，直接复用 `QueryPlan`；
- 进程内 LRU：最多 500 条，TTL 1 小时；
- 实测第二次“今日涨幅最多的股票”，plan 从约 1.9 秒降到 **41ms**；
- `GET /api/health` 的 `plan_cache` 字段可看 `size / hits / misses / hit_rate`；
- 多 worker 时每个进程各有一份缓存，需要跨进程共享时再换 Redis。

实测延迟（经前端代理）：

| 场景 | 首包 status | plan | 正文首字 |
| --- | ---: | ---: | ---: |
| “你好” | 24ms | 25ms | 326ms |
| “今日涨幅最多的股票” | 26ms | 929ms | 1.99 秒 |

K 线图交互：

- 榜单、选股、对话结果里的股票代码/名称都可以点击进入个股页；
- 个股页支持日 K/分钟 K 切换；
- 鼠标悬停会显示该根 K 线的开高低收和成交量；
- 图表支持滚轮缩放和拖拽平移。

## 首页看板

打开 http://localhost:3000/dashboard ，页面汇总：

- 上证指数、深证成指、沪深 300 的最新价、涨跌幅和成交额；
- 全市场上涨/下跌/平盘家数与比例条；
- 今日领涨前 8 名，可直接点进个股 K 线；
- 最新 5 条公告，点击跳转巨潮原文；
- 登录后展示自选股前 5 只及涨跌幅。

看板读取现有 `/api/market/overview`、`/api/market/rankings`、`/api/announcements/search` 和 `/api/watchlists`。
看板每 60 秒自动刷新一次；配合 `data_flow` 时，盘中行情约每 60 秒更新。

## 数据分层与整合

数据不是“散”，而是按变化频率分层存储，再由快照和研究档案整合：

| 层次 | 表 | 作用 |
| --- | --- | --- |
| 主数据 | `securities` | 代码、名称、板块、行业、主营、省份等低频信息 |
| 事实行情 | `daily_quotes`、`minute_quotes`、`index_quotes` | 日线、分钟线、指数，保留历史 |
| 每日估值 | `daily_basic` | PE/PB/市值/换手率，收盘后更新 |
| 财务与公告 | `financial_reports`、`announcements` | 按时点保留披露信息 |
| 资金面 | `margin_details`、`northbound_flows`、`northbound_holdings` | 两融、北向成交与持股，按披露日保存 |
| 事件 | `dragon_tiger_details`、`block_trades`、`shareholder_counts` | 龙虎榜、大宗交易、股东户数 |
| 公司行动 | `dividend_plans`、`unlock_events`、`pledge_snapshots` | 分红送转、限售解禁、股权质押 |
| 交易品种 | `etf_snapshots`、`reit_snapshots`、`convertible_bond_snapshots` | ETF、REITs、可转债最新行情 |
| 行业资金 | `industry_fund_flows` | 行业净流入、净占比、领涨股 |
| 服务快照 | `stock_daily_snapshot`、`intraday_snapshot` | 把跨表数据算成一行一只股票，查询只读快照 |
| 聚合接口 | `/api/stocks/{symbol}/profile`、`/api/market/industries` | 把行情、财务、公告、行业样本组合成页面需要的结构 |

原始表负责“可追溯”，快照负责“查得快”，聚合接口负责“页面只请求一次”。
新增指标（5/20/60 日收益、振幅、量比、120 日高低）由日线在快照构建时计算，不再额外抓数据。
行业来自东方财富公司基本信息，每周同步；盘中价格仍由新浪批量报价刷新。

## 生产化

### 安全配置

生产环境至少设置：

```env
APP_ENV=prod
JWT_SECRET=至少32字节的随机字符串
CORS_ORIGINS=https://你的域名
TRUSTED_HOSTS=你的域名,localhost
CSRF_ENABLED=true
RATE_LIMIT_ENABLED=true
REDIS_URL=redis://127.0.0.1:6379/0
```

- Cookie 登录使用双提交 CSRF：登录下发 `csrf_token`，前端在 POST/PATCH/DELETE 带 `X-CSRF-Token`；
- 限流优先用 Redis，多 worker 一致；Redis 不可用时退回单进程内存；
- 生产环境未接短信服务商时，登录接口返回 501，不会使用固定验证码；
- 安全响应头：`X-Content-Type-Options`、`X-Frame-Options`、`Referrer-Policy`、HSTS（生产）。

### 健康检查

```bash
curl http://127.0.0.1:8001/api/health
curl http://127.0.0.1:8001/api/health/ready   # 数据库 + 核心数据异常时 503
curl http://127.0.0.1:8001/api/health/data    # 各数据集新鲜度、行数、最近任务
curl http://127.0.0.1:8001/api/metrics        # Prometheus 指标

cd backend
..\.venv\Scripts\python.exe -m app.etl.healthcheck
..\.venv\Scripts\python.exe -m app.etl.healthcheck --strict
```

`/data` 页面新增“数据健康”面板，展示各数据集是否延迟、快照字段缺失和最近任务状态。
data_flow 每次任务会写入 `data_sync_batches`，失败会写日志；每 30 分钟自动跑一次数据健康检查，
配置 `ALERT_WEBHOOK_URL` 后可推送任务失败、数据异常和价格提醒触发告警。Prometheus 可抓取 `/api/metrics`。

### 性能优化

- 市场/榜单/行业/资金面/公告/个股档案接口接入 Redis JSON 缓存：
  - 行情类 TTL 15–30 秒
  - 财务/事件/品种类 TTL 30–300 秒
  - Redis 不可用时自动退回进程内缓存
- data_flow 任务成功后主动清理相关缓存，避免长时间脏读
- 启用 GZip，榜单接口 18.5KB → 4.3KB
- PostgreSQL 连接池可配置：`DB_POOL_SIZE`、`DB_MAX_OVERFLOW`、`DB_POOL_RECYCLE`
- `/api/health` 暴露 `api_cache` 命中率

压测脚本：

```bash
cd backend
..\.venv\Scripts\python.exe scripts/bench_api.py --requests 30 --concurrency 10
```

本机缓存命中后（10 并发、每接口 30 次）：

| 接口 | p50 | p95 |
| --- | ---: | ---: |
| overview | 15ms | 20ms |
| rankings | 28ms | 35ms |
| sectors | 14ms | 27ms |
| industries | 30ms | 44ms |
| capital | 19ms | 39ms |
| announcements | 24ms | 38ms |

这是本机结果，不代表生产容量；上线前应在目标机器上重新压测。

### 备份

```bash
cd backend
..\.venv\Scripts\python.exe -m app.ops.backup
..\.venv\Scripts\python.exe -m app.ops.backup --keep-days 14
```

默认写入 `backend/backups/`，PostgreSQL 使用 `pg_dump -Fc`，保留 7 天。
开机任务脚本：`backend/scripts/run_backup.cmd`、`backend/scripts/install_backup_task.ps1`（每天 02:00）。

### Docker 部署

```bash
# 在项目根目录创建 .env，设置 POSTGRES_PASSWORD 和 JWT_SECRET
docker compose -f docker-compose.prod.yml up -d --build
```

包含 PostgreSQL、Redis、API、data_flow 调度器、Next.js standalone 前端。
API：`http://服务器:8001`，前端：`http://服务器:3000`。

### CI

`.github/workflows/ci.yml` 在 push/PR 时执行：

- Ruff + Pytest；
- 临时 PostgreSQL 上执行 `alembic upgrade head` 和 `alembic check`；
- 前端 TypeScript + `next build`。

## 测试

```bash
cd backend
..\.venv\Scripts\python.exe -m pytest -q
```

覆盖：健康检查、数据健康、开发登录、CSRF、未登录 401、对话 SSE、榜单排序与 ST 过滤、额度扣减与流水、研究/资金/事件/品种数据。

QueryPlan 评测：

```bash
cd backend
..\.venv\Scripts\python.exe -m app.etl.eval_plans
```

固定 20 条问句，检查意图、过滤字段、排序字段和枚举值；当前通过 19/20（一条模糊问句模型返回非法 JSON，已加入重试但仍作为已知限制）。

## 下一步

1. 财务历史扩到 10 年，并补单季度环比；
2. 补用量明细页与公告全文检索；
3. 接入申万/中信行业分类和行业指数；
4. 补 ETF 份额变化、可转债强赎/下修事件、龙虎榜游资席位；
5. 用新 Alembic 迁移加 JSONB、分区和索引；
6. 看板支持自定义卡片布局与自选排序；
7. 提醒触发后增加站内信/邮件/浏览器通知。
