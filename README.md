# video2txt · 音视频转文字桌面应用

基于 Electron + React + FastAPI 的跨平台桌面应用，支持：
- 🎯 **桌面端**：Electron 应用，现代化 UI 界面
- 🚀 **后端服务**：FastAPI + SSE 实时进度推送
- ☁️ **对象存储**：阿里云 OSS（分片上传 + 签名 URL）
- 🎤 **语音转写**：百度 AASR、腾讯 ASR、阿里云 FileTrans 三家可切换
- 📄 **统一输出**：`.txt/.srt/.json` 格式导出
- 🔒 **安全设计**：密钥仅从环境变量读取

> 说明：本项目采用前后端分离架构，桌面端为纯 UI 容器，后端提供 API 服务。

---

## 1. 环境变量（必填/可选）

- 通用（对象存储：OSS）— 必填
```
OSS_ENDPOINT=
OSS_BUCKET=
OSS_ACCESS_KEY_ID=
OSS_ACCESS_KEY_SECRET=
```
- 通用（对象存储：OSS）— 可选
```
OSS_AUDIO_DIR=audio  # 音频文件在 OSS 中的存储目录
VIDEO2TXT_TMP=.tmp   # 服务保存上传临时文件的本地目录
```

- 百度 AASR（当 provider=baidu 时必填）
```
BAIDU_API_KEY=
BAIDU_SECRET_KEY=
```

- 腾讯云 ASR（当 provider=tencent 时必填）
```
TENCENT_SECRET_ID=
TENCENT_SECRET_KEY=
TENCENT_REGION=ap-guangzhou   # 可选，默认 ap-guangzhou
```

- 阿里云 FileTrans（当 provider=aliyun 时必填）
```
ALIYUN_APP_KEY=your_app_key                    # 必填
ALIYUN_ACCESS_TOKEN=your_access_token          # 必填
ALIYUN_FILETRANS_ENDPOINT=https://nls-filetrans.cn-shanghai.aliyuncs.com  # 可选，默认值
```

提示：复制 `env.example` → `.env` 并填写实际值（`.env` 已加入 `.gitignore`）。

---

## 2. 快速开始

### 2.1 后端服务部署

**本地开发环境**：
```bash
# 1. 安装 uv（Python 包管理器）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. 安装依赖
uv sync

# 3. 配置环境变量（创建 .env 文件）
cp env.example .env  # 然后编辑 .env 填写密钥

# 4. 启动后端服务（SSE版本，支持实时进度）
uv run python server_sse.py
```

**云服务器部署**：
```bash
# 在云服务器上
uv run python server_sse.py --host 0.0.0.0 --port 8003
```

启动后：
- 健康检查：`GET http://127.0.0.1:8003/health`
- SSE 进度推送：`GET http://127.0.0.1:8003/progress/{task_id}`

### 2.2 桌面端应用

**开发模式**：
```bash
# 1. 构建前端
cd frontend
npm install
npm run build

# 2. 启动桌面应用
cd ../desktop-app
npm install
npm run dev
```

**生产打包**：
```bash
cd desktop-app
npm run build
# 生成的安装包在 dist-electron/ 目录
```

---

## 3. 小团队部署方案

### 3.1 云服务器 + 桌面端分发

**步骤 1：云服务器部署后端**
```bash
# 在云服务器上（假设IP: 123.45.67.89）
uv run python server_sse.py --host 0.0.0.0 --port 8003
```

**步骤 2：配置桌面端**
编辑 `desktop-app/app-config.json`：
```json
{
  "backend_url": "http://123.45.67.89:8003",
  "app_name": "VideoToText",
  "debug": false
}
```

**步骤 3：打包分发**
```bash
cd desktop-app
npm run build
# 将 dist-electron/ 中的安装包分发给团队成员
```

### 3.2 API 接口说明

**异步转写**（推荐，支持实时进度）：
```bash
# 1. 启动转写任务
curl -X POST http://127.0.0.1:8003/transcribe-async \
  -F "file=@video.mp4" \
  -F "provider=baidu" \
  -F "diarization=true"

# 返回: {"task_id": "abc123"}

# 2. 监听进度（SSE）
curl http://127.0.0.1:8003/progress/abc123
```

**同步转写**（兼容旧版）：
```bash
curl -X POST http://127.0.0.1:8003/transcribe \
  -F "file=@audio.mp3" \
  -F "provider=baidu"
```

---

## 4. 项目结构

```
video2txt/
├── 📁 frontend/              # React 前端
│   ├── src/
│   │   ├── App.tsx          # 主应用组件
│   │   ├── api.ts           # API 客户端（含SSE）
│   │   ├── config.ts        # 配置管理
│   │   └── history.ts       # 历史记录管理
│   └── dist/                # 构建输出
├── 📁 desktop-app/          # Electron 桌面端
│   ├── main.js              # Electron 主进程
│   ├── app-config.json      # 应用配置
│   └── package.json         # 打包配置
├── 📁 providers/            # 服务提供商
│   ├── storage/oss.py       # 阿里云 OSS
│   └── asr/                 # 语音识别
│       ├── baidu.py         # 百度 AASR
│       ├── tencent.py       # 腾讯 ASR
│       └── aliyun.py        # 阿里云 FileTrans
├── 📁 services/             # 业务服务
│   ├── asr_runner.py        # ASR 编排
│   └── output.py            # 结果输出
├── server_sse.py            # SSE 后端服务（推荐）
├── server.py                # 同步后端服务（兼容）
└── pyproject.toml           # uv 项目配置
```

---

## 5. 技术特性

### 5.1 架构优势
- 🔄 **前后端分离**：Electron 纯 UI 容器 + FastAPI 独立服务
- 📡 **实时进度**：SSE 推送转写进度，用户体验流畅
- 🎯 **跨平台**：Windows/macOS/Linux 桌面应用
- 🔧 **配置灵活**：JSON 配置文件，支持多环境部署

### 5.2 ASR 选型建议
- **话者分离**：优先百度或腾讯；阿里云不支持混合单声道的自动话者分离
- **音频格式**：
  - mp3 单声道 64–96 kbps（体积小，长音频稳定）
  - wav 16kHz 单声道（精度高但体积大）
- **处理策略**：默认整段异步识别，如遇平台上限可考虑切分

### 5.3 部署模式
- **本地开发**：前后端都在本机，适合开发调试
- **云端部署**：后端部署到云服务器，桌面端连接云端 API
- **混合部署**：多个后端实例负载均衡，桌面端配置切换

## 6. OSS 存储组织结构
文件按任务ID组织存储，便于管理和后续扩展：
```
OSS Bucket/
├── {OSS_AUDIO_DIR}/         # 默认为 "audio"，可通过环境变量配置
│   ├── {task_id_1}/
│   │   ├── original_audio.mp3
│   │   ├── segment_001.mp3    # 预留：切分音频
│   │   └── segment_002.mp3    # 预留：切分音频
│   ├── {task_id_2}/
│   │   └── video_audio.wav
│   └── ...
```
- 每个转写任务分配唯一的 task_id（8位短UUID）
- 存储目录可通过 `OSS_AUDIO_DIR` 环境变量配置（默认：`audio`）
- 支持将来扩展音频切分功能（长音频→多段并行转写）

---

## 7. 开发指南

### 7.1 本地开发
```bash
# 1. 启动后端（终端1）
uv run python server_sse.py

# 2. 启动前端开发服务器（终端2）
cd frontend
npm run dev

# 3. 启动 Electron（终端3）
cd desktop-app
npm run dev
```

### 7.2 代码结构
- **后端入口**：`server_sse.py`（SSE版本）/ `server.py`（同步版本）
- **存储服务**：`providers/storage/oss.py`
- **ASR 提供商**：`providers/asr/` 目录下各厂商实现
- **业务编排**：`services/asr_runner.py`
- **结果输出**：`services/output.py`
- **前端组件**：`frontend/src/App.tsx`
- **桌面端**：`desktop-app/main.js`

### 7.3 添加新的 ASR 提供商
1. 在 `providers/asr/` 下创建新文件
2. 实现 `transcribe_audio` 接口
3. 在 `services/asr_runner.py` 中注册

---

## 8. 安全与合规
- 🔒 **密钥管理**：仅从环境变量读取，不在代码中硬编码
- 🌐 **网络安全**：建议全程 HTTPS，对象存储使用签名 URL
- 📁 **文件安全**：临时文件自动清理，私有桶存储
- 🔐 **权限控制**：OSS 签名 URL 有效期建议 12-24 小时


