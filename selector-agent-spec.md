# 选品 Agent 技术规格文档

## 一、目标

调用淘宝联盟 API，根据今日穿搭主题，自动筛选出一套完整搭配（上装+下装+鞋+配件），输出结构化选品结果，供文案 Agent 和图片拼合模块使用。

---

## 二、前置准备：注册淘宝联盟

### 2.1 注册步骤

1. 访问 [https://pub.alimama.com](https://pub.alimama.com)
2. 用淘宝/支付宝账号登录
3. 选择「我是推广者」→ 填写基本信息
4. 进入「工具中心」→「API 工具」→ 申请 App Key

### 2.2 需要拿到的三个值

```
APP_KEY=你的appKey
APP_SECRET=你的appSecret  
ADZONE_ID=你的推广位ID（在「推广管理」→「推广位管理」中创建）
```

> ADZONE_ID 是你的专属推广位标识，用户通过你的链接购买后，佣金归入该推广位。

---

## 三、核心 API

### 3.1 商品搜索接口

**接口名：** `taobao.tbk.dg.item.get`

**作用：** 根据关键词搜索淘宝客商品，返回商品信息 + 推广链接

**关键请求参数：**

| 参数 | 类型 | 说明 |
|------|------|------|
| `q` | string | 搜索关键词，如"梨形身材 阔腿裤" |
| `cat` | string | 类目 ID（可选，见下方类目表） |
| `sort` | string | 排序方式，推荐 `tk_total_sell_num_d30_desc`（30天销量降序） |
| `page_size` | number | 每页数量，最大 100 |
| `page_no` | number | 页码 |
| `material_id` | string | 固定填 `2836`（通用物料 ID） |
| `adzone_id` | string | 你的推广位 ID |

**关键响应字段：**

```json
{
  "item_id": "商品ID",
  "title": "商品标题",
  "pict_url": "主图URL",
  "small_images": ["副图URL数组"],
  "reserve_price": "原价",
  "zk_final_price": "折扣价",
  "volume": "30天销量",
  "item_url": "商品原始链接",
  "url": "推广链接（含你的佣金追踪）",
  "commission_rate": "佣金比例",
  "commission": "预估佣金"
}
```

### 3.2 生成推广链接接口（备用）

**接口名：** `taobao.tbk.dg.item.coupon.get`

**作用：** 将普通商品链接转为带佣金追踪的推广链接（当搜索接口返回的 url 字段为空时使用）

---

## 四、选品 Agent 逻辑

### 4.1 输入

```json
{
  "theme": "梨形身材春季通勤穿搭",
  "style": "简约",
  "budget": 500,
  "season": "春季",
  "body_type": "梨形"
}
```

### 4.2 处理流程

```
输入主题
    ↓
Step 1: Claude 解析主题 → 拆解为搜索关键词组
    ├── 上装关键词："梨形身材 上衣 显瘦 春季"
    ├── 下装关键词："梨形 阔腿裤 高腰 春季"
    ├── 鞋子关键词："通勤 小白鞋 女"
    └── 配件关键词："简约 包包 通勤 女"
    ↓
Step 2: 并行调用淘宝联盟 API（每个品类各搜一次）
    ↓
Step 3: 筛选逻辑（每个品类取 Top 20 → 过滤 → 留 3 个候选）
    筛选条件：
    - 30天销量 ≥ 500
    - 评分 ≥ 4.7（如接口有返回）
    - 价格在预算分配范围内
    - 有佣金（commission_rate > 0）
    ↓
Step 4: Claude 从候选中最终选 1 套
    选品原则：
    - 颜色搭配协调（不超过3个主色）
    - 风格统一
    - 价格总和 ≤ 预算
    - 说明每件单品为何适合该身型
    ↓
Step 5: 输出结构化结果
```

### 4.3 预算分配参考

| 品类 | 预算占比 | 500元总预算 |
|------|---------|------------|
| 上装 | 35% | ≤175元 |
| 下装 | 35% | ≤175元 |
| 鞋子 | 20% | ≤100元 |
| 配件 | 10% | ≤50元 |

### 4.4 输出格式

```json
{
  "theme": "梨形身材春季通勤穿搭",
  "total_price": 368,
  "color_palette": ["米白", "卡其", "棕色"],
  "items": [
    {
      "category": "上装",
      "item_id": "xxxxxx",
      "title": "春季宽松显瘦衬衫",
      "price": 89,
      "image_url": "https://...",
      "affiliate_url": "https://...",
      "commission": 8.9,
      "reason": "V领设计拉长颈部，宽松版型不强调腰部，适合梨形身材"
    },
    {
      "category": "下装",
      ...
    },
    {
      "category": "鞋子",
      ...
    },
    {
      "category": "配件",
      ...
    }
  ],
  "styling_note": "整体米白+卡其色系，高腰阔腿裤拉长下半身比例，是梨形身材的经典公式"
}
```

---

## 五、类目 ID 参考（穿搭相关）

| 类目 | ID |
|------|----|
| 女装 | 16 |
| 裤子 | 1624 |
| 半身裙 | 1622 |
| 女鞋 | 40 |
| 女包 | 50022520 |
| 配饰 | 50008083 |

---

## 六、目录结构

```
selector-agent/
├── .env                  # API Key 配置（不提交 git）
├── main.py               # 入口，接受主题输入，输出选品结果
├── api/
│   └── taobao.py         # 淘宝联盟 API 封装
├── agent/
│   ├── keyword_parser.py # Step1: 主题→关键词
│   ├── filter.py         # Step3: 商品筛选逻辑
│   └── selector.py       # Step4: 调用 Claude 最终选品
├── prompts/
│   └── selector/
│       └── v1.0.md       # 选品 Agent 的 prompt
└── output/
    └── result.json       # 每次运行的输出结果
```

---

## 七、依赖

```
# requirements.txt
requests
python-dotenv
anthropic
top-api-sdk-python  # 淘宝开放平台官方 SDK（可选）
```

> 淘宝联盟 API 也可以直接用 requests 调用，不一定需要官方 SDK。签名算法见下方。

---

## 八、API 签名算法（不用 SDK 时）

淘宝 API 需要手动签名，签名步骤：

```python
import hashlib
import hmac
import time

def sign(params: dict, app_secret: str) -> str:
    # 1. 按 key 字母序排列参数
    sorted_params = sorted(params.items())
    
    # 2. 拼接成 key+value 字符串
    param_str = "".join([f"{k}{v}" for k, v in sorted_params])
    
    # 3. 首尾加上 app_secret
    sign_str = app_secret + param_str + app_secret
    
    # 4. MD5 大写
    return hashlib.md5(sign_str.encode('utf-8')).hexdigest().upper()

# 必填公共参数
base_params = {
    "app_key": APP_KEY,
    "session": "",          # 无需用户授权，留空
    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    "format": "json",
    "v": "2.0",
    "sign_method": "md5",
    "method": "taobao.tbk.dg.item.get",
}
```

---

## 九、第一版 MVP 范围

第一版只做核心链路，不追求完美：

- [x] 手动输入主题（不需要热点监控自动触发）
- [x] 调通淘宝联盟 API，能搜到商品
- [x] 基础筛选（销量 + 价格）
- [x] Claude 输出选品理由
- [x] 结果保存为 JSON 文件
- [ ] ~~Claude 自动解析关键词~~（第一版直接硬编码关键词模板）
- [ ] ~~并行请求~~（第一版串行即可）
- [ ] ~~数据库存储~~（第一版用文件）

> 目标：跑通一次完整流程，拿到一个可以直接用于发笔记的选品结果。
