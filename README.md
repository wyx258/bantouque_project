# AI Chatbot MVP

面向内部员工的轻量级 AI 对话 MVP：**多轮上下文** + **自动工具调用** + **完整 Mock 模式**，无 API Key 即可体验全部核心流程。

> 设计思路、架构取舍、完善计划见 [方案说明.md](./方案说明.md)

---

## 文档导航

| 文档 | 内容 |
|------|------|
| **README.md**（本文件） | 快速启动、项目结构、API、环境变量、演示与验证 |
| [方案说明.md](./方案说明.md) | 需求理解、架构设计、12 项笔试说明、完善计划、录屏提纲 |
| [版本说明.md](./版本说明.md) | **v1 / v2 分别做了什么、两版对比、后续 v3 规划** |
| [演示指引.md](./演示指引.md) | 录屏启动、演示话术、代码走读顺序 |
| [校验报告.md](./校验报告.md) | v2.0 全量校验结果 |
| [斑头雁全栈开发工程师--开放型笔试题.md](./斑头雁全栈开发工程师--开放型笔试题.md) | 原始题目与评分标准 |

---

## 快速启动

### 环境要求

- Python **3.11+**（推荐 3.11 / 3.12；3.14 需 `pydantic>=2.11` 预编译 wheel）
- 无需 Node.js / npm

### 启动步骤

```bash
# 1. 进入项目目录
cd bantouyan-project

# 2. 创建并激活虚拟环境（推荐）
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量
copy .env.example .env        # Windows
# cp .env.example .env        # macOS/Linux

# 5. 启动服务（任选其一）
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
# Windows 也可双击 start.bat 或执行 start.bat

# 6. 浏览器访问
# http://localhost:8000
```

启动成功后，控制台会输出当前运行模式（Mock / 真实 LLM）。交互式 API 文档：`http://localhost:8000/docs`

---

## 项目结构

```
bantouyan-project/
├── backend/
│   ├── main.py                 # FastAPI 入口、路由、静态文件
│   ├── config.py               # 环境变量配置
│   ├── models/schemas.py       # 请求/响应 Pydantic 模型
│   ├── services/
│   │   ├── chat_service.py     # 对话编排（模型选择、工具调用、降级）
│   │   ├── session_store.py    # 内存会话存储
│   │   ├── mock_llm.py         # Mock 模式意图识别与回复
│   │   └── llm_client.py       # 真实 LLM（OpenAI 兼容接口）
│   └── tools/
│       ├── registry.py         # 工具注册、意图检测、结果格式化
│       ├── time_tool.py        # 时间查询
│       └── calc_tool.py        # 安全计算器
├── frontend/
│   └── index.html              # Vue3 CDN 单页聊天界面
├── scripts/
│   └── smoke_test.py           # 核心流程冒烟测试
├── .env.example                # 环境变量模板（勿提交真实 Key）
├── requirements.txt
├── start.bat                   # Windows 一键启动
├── README.md                   # 本文件
├── 方案说明.md                  # 设计与完善计划
└── 版本说明.md                  # v1 / v2 迭代记录
```

---

## 核心能力

| 能力 | 状态 | 说明 |
|------|------|------|
| 网页多轮对话 | ✅ | Vue3 CDN 单页，`session_id` 隔离会话 |
| 多轮上下文 | ✅ | 内存 Session，支持追问与续算 |
| 自动工具调用 | ✅ | 正则意图识别，非按钮触发 |
| 时间查询 | ✅ | `time` 工具 |
| 计算器 | ✅ | `calc` 工具，支持「再乘以2」续算 |
| Mock 模式 | ✅ | 默认开启，无需 API Key |
| 真实 LLM | ✅ 可选 | OpenAI 兼容接口，失败自动降级 Mock |
| 参数校验 | ✅ | 空消息 400、表达式白名单校验 |
| 持久化 / 认证 | ❌ | MVP 范围外，见完善计划 |

---

## API 说明

### GET /api/health

健康检查，确认服务状态与 Mock 模式。

```json
{ "status": "ok", "mock_mode": true }
```

### POST /api/chat

发送消息并获取 AI 回复。

**Request**

```json
{
  "message": "现在几点？",
  "session_id": null
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| message | string | 是 | 用户消息，1–2000 字符 |
| session_id | string \| null | 否 | 首轮不传，服务端返回 UUID；后续携带同一 ID |

**Response**

```json
{
  "reply": "当前时间是 2025-06-26 10:30:00（周四）。如需其他帮助，请继续提问。",
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "tool_used": "time"
}
```

| 字段 | 说明 |
|------|------|
| reply | 助手最终回复（已包含工具结果） |
| session_id | 会话 ID，前端需持久化并在后续请求中回传 |
| tool_used | 本次调用的工具名（`time` / `calc`），无工具时为 `null` |

**错误码**

| 状态码 | 场景 |
|--------|------|
| 400 | 消息为空或参数校验失败 |
| 500 | 服务内部异常 |

---

## 环境变量

复制 `.env.example` 为 `.env` 后按需修改：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `MOCK_MODE` | `true` | `true` = Mock 模式；`false` = 尝试真实 LLM |
| `LLM_API_KEY` | 空 | 真实 LLM API Key（**勿提交到 Git**） |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | OpenAI 兼容 API 地址 |
| `LLM_MODEL` | `gpt-4o-mini` | 模型名称 |
| `HOST` | `0.0.0.0` | 监听地址 |
| `PORT` | `8000` | 监听端口 |

### Mock 模式（默认，推荐演示用）

```env
MOCK_MODE=true
```

无需配置 `LLM_API_KEY`，全程走本地 `mock_llm.py`（关键词/正则意图识别）。

### 真实 LLM 模式

```env
MOCK_MODE=false
LLM_API_KEY=your-api-key-here
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

**DeepSeek 示例：**

```env
MOCK_MODE=false
LLM_API_KEY=sk-xxx
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

真实 LLM 通过 System Prompt 输出 `[TOOL:time]` / `[TOOL:calc]` 标记触发工具；API 调用失败时自动降级 Mock，保证流程不中断。

---

## 工具调用速查

工具由 `registry.detect_tool_intent()` 自动判断，**无需用户点击按钮**。

| 工具 | 触发示例 | 返回示例 |
|------|---------|---------|
| `time` | 几点、现在时间、日期、星期几 | 当前时间是 2025-06-26 10:30:00（周四） |
| `calc` | 计算 123+456、算一下、再乘以2 | 计算完成，结果为 579（123+456 = 579） |

详细判断逻辑与多轮续算机制见 [方案说明.md §8](./方案说明.md#8-工具调用判断执行返回)。

---

## 演示与验证

### 推荐演示路径（录屏用）

1. 启动项目 → 打开 http://localhost:8000
2. **普通对话**：「你好」
3. **工具调用**：「现在几点了？」→ 观察 🔧 工具标签
4. **计算器**：「帮我计算 123+456」
5. **多轮续算**：「再乘以 2」→ 基于上一轮结果
6. **上下文追问**：「刚才说的是什么？」
7. 访问 `/api/health` 确认 `mock_mode: true`

### 冒烟测试

先启动服务，再另开终端：

```bash
python scripts/smoke_test.py
```

脚本依次验证：问候 → 查时间 → 计算 → 续算 → 上下文追问。

---

## 故障排查

| 现象 | 可能原因 | 处理 |
|------|---------|------|
| 端口被占用 | 8000 已有进程 | 换端口：`uvicorn backend.main:app --port 8001`，或结束占用进程 |
| 页面打不开 | 服务未启动 | 确认终端无报错，访问 `/api/health` |
| 真实 LLM 无响应 | Key 无效或网络问题 | 检查 `.env`；失败会自动降级 Mock |
| 计算失败 | 表达式无法识别 | 使用「计算 123+456」或「再乘以2」格式 |
| pydantic 安装失败 | Python 版本过新 | 使用 3.11/3.12，或确保 `pydantic>=2.11` |

---

## 许可证

本项目仅用于斑头雁全栈开发岗位笔试交付。
