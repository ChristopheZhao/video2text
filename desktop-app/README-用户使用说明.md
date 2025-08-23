# VideoToText 桌面应用使用说明

## 🚀 快速开始

### 方式一：一键启动（推荐）
1. 双击运行 `start-app.bat`
2. 等待应用自动启动
3. 开始使用视频转文字功能

### 方式二：手动启动
1. **启动后端服务**：
   - 打开命令行，进入项目根目录
   - 运行：`uv run python server_sse.py`
   - 看到 "Uvicorn running on http://127.0.0.1:8003" 表示启动成功

2. **启动桌面应用**：
   - 双击 `VideoToText.exe`

## 📋 系统要求

- **操作系统**：Windows 10/11
- **Python**：3.8+ （需要安装 uv 包管理器）
- **网络**：需要访问 ASR 服务（百度、阿里云、腾讯云）

## ⚙️ 配置说明

### 应用配置
修改 `app-config.json` 文件：

```json
{
  "backend_url": "http://127.0.0.1:8003",
  "app_name": "VideoToText", 
  "debug": false
}
```

**切换环境**：
- **本地测试**: `"backend_url": "http://127.0.0.1:8003"`
- **云端部署**: `"backend_url": "https://your-domain.com/api"`
- **开启调试**: `"debug": true`

### 后端服务配置
在项目根目录复制 `env.example` → `.env` 文件，配置 API 密钥：

```env
# 百度 ASR
BAIDU_API_KEY=your_baidu_api_key
BAIDU_SECRET_KEY=your_baidu_secret_key

# 阿里云 OSS
OSS_ACCESS_KEY_ID=your_oss_access_key_id
OSS_ACCESS_KEY_SECRET=your_oss_access_key_secret
OSS_BUCKET_NAME=your_bucket_name
OSS_ENDPOINT=your_oss_endpoint

# 阿里云 ASR（可选）
ALIYUN_ACCESS_KEY_ID=your_aliyun_access_key_id
ALIYUN_ACCESS_KEY_SECRET=your_aliyun_access_key_secret

# 腾讯云 ASR（可选）
TENCENT_SECRET_ID=your_tencent_secret_id
TENCENT_SECRET_KEY=your_tencent_secret_key
```

## 🎯 功能特性

- ✅ 支持多种视频格式（MP4、AVI、MOV 等）
- ✅ 支持多种音频格式（MP3、WAV、M4A 等）
- ✅ 多个 ASR 提供商（百度、阿里云、腾讯云）
- ✅ 实时转写进度显示
- ✅ 多种导出格式（TXT、SRT、JSON）
- ✅ 转写历史记录管理
- ✅ 话者分离功能

## 🔧 故障排除

### 后端服务启动失败
- 检查 Python 和 uv 是否正确安装
- 检查 `.env` 文件配置是否正确
- 查看控制台错误信息

### 桌面应用无法连接后端
- 确认后端服务正在运行（http://127.0.0.1:8003）
- 检查防火墙设置
- 尝试重启应用

### 转写失败
- 检查网络连接
- 验证 API 密钥是否有效
- 确认 OSS 配置正确

## 📞 技术支持

如遇问题，请检查：
1. 后端服务日志
2. 浏览器开发者工具（F12）
3. 网络连接状态
4. API 配额使用情况
