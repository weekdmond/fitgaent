# FitAgent 系统设计文档

**日期：** 2026-03-06
**状态：** 已确认，待实现

---

## 一、产品定位

FitAgent 是一个 AI 驱动的穿搭内容生产系统，最终产出可发布在小红书或抖音的作品。核心流程：

**选品 → 风格分析 → 素材生成（图/视频）→ 文案生成 → 作品组合 → 发布 → 数据回收**

初期人工参与度高（降低成本），数据沉淀后逐步自动化。

---

## 二、技术选型

| 层 | 技术 |
|----|------|
| 后端框架 | FastAPI（Python） |
| 数据库 | PostgreSQL |
| 文件存储 | 阿里云 OSS |
| AI 选品/分析 | Anthropic Claude API |
| Web 界面 | 单页 HTML + 内联 JS（纯静态，fetch 调用 API） |
| 图片生成 | Midjourney |
| 视频生成 | Nano Banana 2、即梦 |
| Skills 运行环境 | Claude Code |

**前后端分离原则：** FastAPI 只暴露 `/api/*` 路由，静态文件 serve `index.html`。将来升级为 Vue/React 时后端零改动。

---

## 三、系统架构

```
用户浏览器 (index.html)
    │
    ├── GET  /                          → static/index.html
    └── /api/*                          → FastAPI 路由
              │
              ├── PostgreSQL（结构化数据）
              ├── 阿里云 OSS（图片/视频文件）
              └── Claude API（选品推理 + 风格分析）
```

---

## 四、完整业务流程

```
[自动] POST /api/select
    → 关键词解析 → 淘宝联盟 API × 4（串行）→ 筛选 → Claude 选品
    → 写 sessions + items 表
    → 返回 JSON

[人工] Claude Code: /generate-prompts {session_id}
    → Skill 读 DB → 分析商品主图 → 确定 style_block
    → 生成 Midjourney / Nano Banana 2 / 即梦 三份 prompt
    → 写 prompts 表

[人工] 在 Midjourney / Nano Banana 2 / 即梦 生成素材

[人工] POST /api/sessions/{id}/materials（上传素材）
    → 后端上传到阿里云 OSS
    → 写 materials 表（存 oss_url）

[人工] Claude Code: /generate-copy {session_id}
    → Skill 读选品 + 风格数据 → 生成标题 + 正文 + 标签
    → 写 works 表

[人工] 在 Web 界面组合作品，确认 status: ready

[人工] 发布到小红书 / 抖音

[人工] 每日 POST /api/works/{id}/analytics（上传数据）
    → 写 work_analytics 表
```

---

## 五、数据库 Schema

```sql
-- 每次选品会话
CREATE TABLE sessions (
    id          SERIAL PRIMARY KEY,
    theme       TEXT NOT NULL,
    style       TEXT,
    budget      INTEGER,
    season      TEXT,
    body_type   TEXT,
    total_price INTEGER,
    color_palette TEXT[],         -- 色彩组合，如 ["米白", "卡其"]
    styling_note TEXT,
    created_at  TIMESTAMPTZ DEFAULT now()
);

-- 选中的单品（每次选品 4 条）
CREATE TABLE items (
    id             SERIAL PRIMARY KEY,
    session_id     INTEGER REFERENCES sessions(id),
    category       TEXT,          -- '上装' | '下装' | '鞋子' | '配件'
    item_id        TEXT,          -- 淘宝商品 ID
    title          TEXT,
    price          NUMERIC(10,2),
    image_url      TEXT,
    affiliate_url  TEXT,
    commission     NUMERIC(10,2),
    reason         TEXT,          -- Claude 选品理由
    created_at     TIMESTAMPTZ DEFAULT now()
);

-- 生成的 Prompts
CREATE TABLE prompts (
    id                  SERIAL PRIMARY KEY,
    session_id          INTEGER REFERENCES sessions(id),
    skill_id            INTEGER REFERENCES skills(id),
    style_block         TEXT,     -- 风格核心词（三份 prompt 的统一来源）
    midjourney_prompt   TEXT,
    nano_banana_prompt  TEXT,
    jimeng_prompt       TEXT,
    created_at          TIMESTAMPTZ DEFAULT now()
);

-- 上传的素材（图片/视频）
CREATE TABLE materials (
    id          SERIAL PRIMARY KEY,
    session_id  INTEGER REFERENCES sessions(id),
    prompt_id   INTEGER REFERENCES prompts(id),
    type        TEXT,   -- 'image' | 'video'
    tool        TEXT,   -- 'midjourney' | 'nano_banana' | 'jimeng'
    oss_url     TEXT NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT now()
);

-- Skills 模板库
CREATE TABLE skills (
    id        SERIAL PRIMARY KEY,
    name      TEXT NOT NULL,
    version   TEXT,
    type      TEXT,     -- 'prompt_generator' | 'copywriter' | 'style_analyzer'
    platform  TEXT,     -- 'xiaohongshu' | 'douyin' | 'general'
    content   TEXT NOT NULL,   -- skill 文件内容（markdown）
    created_at TIMESTAMPTZ DEFAULT now()
);

-- 作品（最终交付物）
CREATE TABLE works (
    id                  SERIAL PRIMARY KEY,
    title               TEXT,
    platform            TEXT,   -- 'xiaohongshu' | 'douyin'
    session_id          INTEGER REFERENCES sessions(id),
    prompt_id           INTEGER REFERENCES prompts(id),
    skill_id            INTEGER REFERENCES skills(id),
    cover_material_id   INTEGER REFERENCES materials(id),
    body_text           TEXT,
    tags                TEXT[],
    status              TEXT DEFAULT 'draft',  -- 'draft' | 'ready'
    created_at          TIMESTAMPTZ DEFAULT now()
);

-- 作品表现数据
CREATE TABLE work_analytics (
    id           SERIAL PRIMARY KEY,
    work_id      INTEGER REFERENCES works(id),
    platform     TEXT,
    recorded_at  DATE NOT NULL,
    views        INTEGER DEFAULT 0,
    likes        INTEGER DEFAULT 0,
    comments     INTEGER DEFAULT 0,
    shares       INTEGER DEFAULT 0,
    saves        INTEGER DEFAULT 0,
    click_through INTEGER DEFAULT 0,
    created_at   TIMESTAMPTZ DEFAULT now()
);
```

---

## 六、API 设计

### 选品
```
POST /api/select                        → 触发选品流程
GET  /api/sessions                      → 历史选品列表
GET  /api/sessions/{id}                 → 选品详情（含 items）
POST /api/sessions/{id}/materials       → 上传素材文件
```

### Prompts
```
GET  /api/sessions/{id}/prompts         → 该会话的 prompts
```

### Skills
```
POST /api/skills                        → 上传 skill 文件
GET  /api/skills                        → 列出所有 skills
GET  /api/skills/{id}                   → skill 详情
```

### 作品
```
POST /api/works                         → 创建作品
GET  /api/works                         → 作品列表
GET  /api/works/{id}                    → 作品详情
PATCH /api/works/{id}                   → 更新文案/状态
POST /api/works/{id}/analytics          → 上传数据
GET  /api/works/{id}/analytics          → 数据趋势
GET  /api/analytics/summary             → 全局数据看板
```

### 通用
```
GET  /health                            → {"status": "ok"}
```

---

## 七、Web 界面页面结构

| 页面 | 功能 |
|------|------|
| 选品页 | 填写主题/风格/预算/季节/体型，触发选品，展示商品卡片（图、价、链接、理由） |
| 历史页 | 选品历史列表，点击查看详情 |
| 作品页 | 作品列表，展示封面图、文案、关联选品、状态 |
| Skills 页 | 上传/查看 skill 文件 |
| 数据看板 | 各作品表现汇总，按平台/风格/体型筛选 |

---

## 八、目录结构

```
FitAgent/
├── .env                          # 环境变量（不提交 git）
├── main.py                       # FastAPI 入口
├── database.py                   # DB 连接 + 初始化
├── models/                       # SQLAlchemy 模型
│   ├── session.py
│   ├── item.py
│   ├── prompt.py
│   ├── material.py
│   ├── skill.py
│   ├── work.py
│   └── analytics.py
├── routers/                      # FastAPI 路由
│   ├── select.py
│   ├── sessions.py
│   ├── skills.py
│   ├── works.py
│   └── analytics.py
├── agent/
│   ├── keyword_parser.py         # 主题 → 关键词（MVP 硬编码模板）
│   ├── filter.py                 # 商品筛选逻辑
│   └── selector.py               # Claude 最终选品
├── api/
│   └── taobao.py                 # 淘宝联盟 API + 签名
├── storage/
│   └── oss.py                    # 阿里云 OSS 封装
├── prompts/
│   └── selector/v1.0.md          # 选品 Agent prompt
├── static/
│   └── index.html                # 单页 Web 界面（内联 JS）
├── docs/
│   └── plans/
│       └── 2026-03-06-fitagent-design.md
└── output/                       # 本地 JSON 备份（可选）
```

---

## 九、MVP 范围（第一版）

- [x] FastAPI 服务启动，`/health` 可访问
- [x] 淘宝联盟 API 调通，能搜到商品
- [x] 基础筛选（销量 + 价格 + 有佣金）
- [x] Claude 输出选品结果 + 理由
- [x] 结果写入 PostgreSQL
- [x] Web 界面：表单输入 → loading → 商品卡片展示
- [x] 素材上传 → 阿里云 OSS → DB 存链接
- [x] Skills 上传/查看
- [x] 作品创建与管理
- [x] 数据上传与基础看板
- [ ] ~~Claude 自动解析关键词~~（硬编码模板）
- [ ] ~~并行 API 请求~~（串行）
- [ ] ~~自动发布~~（人工）
- [ ] ~~自动数据采集~~（人工上传）

---

## 十、风格一致性机制（Claude Code Skill）

Skill `/generate-prompts` 执行逻辑：

1. 读取 session 的商品主图 URL
2. Claude 分析图片 → 提取色调、风格关键词 → 生成 `style_block`
   - 示例：`warm beige tone, spring morning light, soft cinematic, minimalist`
3. 将 `style_block` 适配各平台语法：
   - **Midjourney：** `{style_block}, flat lay fashion photography, --ar 3:4 --v 6`
   - **Nano Banana 2：** 按其参数格式注入 style_block
   - **即梦：** 按其参数格式注入 style_block
4. 三份 prompt 共享同一 style_block，视觉基调统一

---

## 十一、未来扩展方向（暂不实现）

- 自动热点监控触发选品
- 基于 work_analytics 数据自动优化选品策略
- 自动发布到小红书/抖音
- 并行 API 请求
- 前端升级为 Vue/React
