# video2txt · 音视频转文字（OSS + 百度/阿里云/腾讯）

跨平台桌面端可用的后端服务与模块，支持：
- 对象存储使用阿里云 OSS（分片上传 + 签名 URL）
- 语音转写支持三家可切换对比：百度 AASR、腾讯 ASR、阿里云 FileTrans
- 统一输出 `.txt/.srt/.json`
- 密钥仅从环境变量读取（本地可用 .env 注入，生产用系统环境/密钥服务）

> 说明：本项目中的 `.env` 仅在开发环境通过 `python-dotenv` 载入，代码不会从配置文件读取密钥。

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
ALIYUN_APP_KEY=
ALIYUN_ACCESS_TOKEN=
ALIYUN_FILETRANS_ENDPOINT=https://nls-filetrans.cn-shanghai.aliyuncs.com  # 可选
```

提示：本仓库已提供 `env.example`，可复制为 `.env` 后填写实际值（`.env` 已加入 `.gitignore`）。

---

## 2. 安装与启动后端

- 安装依赖（Python 3.9+）
```
pip install -U \
  moviepy imageio-ffmpeg faster-whisper \
  oss2 requests tencentcloud-sdk-python \
  fastapi uvicorn python-multipart python-dotenv
```

- 配置环境变量
  - 本地开发：复制 `env.example` → `.env` 并填写
  - 或直接在终端导出环境变量

- 启动服务
```
python server.py
```
启动后：
- 健康检查：`GET http://127.0.0.1:8000/health`
- 简易 Web 预览：浏览器打开 `http://127.0.0.1:8000/web/`

---

## 3. API 使用

- 上传并转写
```
POST /transcribe
Content-Type: multipart/form-data
fields:
  file: <音频文件>
  provider: baidu | tencent | aliyun   # 默认 baidu
  diarization: true|false              # 话者分离（百度/腾讯支持；阿里云忽略）
  format_hint: mp3|wav                 # 可选，给 ASR 的格式提示
  sample_rate: 16000                   # 可选，建议 wav=16000
```

- curl 示例
```
curl -X POST http://127.0.0.1:8000/transcribe \
  -F "file=@D:/path/audio.mp3" \
  -F "provider=baidu" \
  -F "diarization=true" \
  -F "format_hint=mp3" \
  -F "sample_rate=16000"
```

返回：
```
{
  "meta": { ... },
  "segments": [ {"index":1, "start":0.00, "end":1.23, "text":"...", "speaker":"0"}, ... ]
}
```
同时在音频同目录生成 `.txt/.srt/.json`。

---

## 4. 桌面端集成（前后端分离）
- 先启动本地后端（如上）。
- 桌面端建议 Tauri/Electron，前端直接请求 `http://127.0.0.1:8000`。
- 本仓库 `web/` 提供最小预览页面，可直接复用为桌面端 UI 原型。

---

## 5. 选型与注意事项
- 对象存储用 OSS 即可，ASR 端可跨云通过 HTTPS 签名 URL 拉取。
- 需要话者分离：优先百度或腾讯；阿里云不支持混合单声道的自动话者分离。
- 音频建议：
  - mp3 单声道 64–96 kbps（体积小，长音频稳定）
  - 或 wav 16kHz 单声道（精度稳但体积大）
- 默认整段异步识别，不做预切分；如遇平台上限或并行吞吐需求，再考虑切分。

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

## 7. 代码入口与主要模块
- 后端服务：`server.py`
- 存储：`providers/storage/oss.py`
- ASR Provider：
  - 百度：`providers/asr/baidu.py`
  - 腾讯：`providers/asr/tencent.py`
  - 阿里：`providers/asr/aliyun.py`
- 编排：`services/asr_runner.py`（`run_oss_transcription`）
- 输出：`services/output.py`

---

## 8. 安全与合规
- 切记不要提交 `.env`。密钥仅通过环境变量注入，代码不会读取 YAML/JSON 中的密钥。
- 全程 HTTPS；对象存储私有桶 + 有效期签名 URL（建议 12–24 小时）。


