# VideoToText 云服务器部署指南

## 🚀 部署方案

### 方案一：Docker 部署（推荐）

#### 1. 服务器准备
```bash
# 安装 Docker 和 Docker Compose
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo curl -L "https://github.com/docker/compose/releases/download/v2.20.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

#### 2. 项目部署
```bash
# 克隆项目
git clone <your-repo-url>
cd video2txt

# 配置环境变量
cp deploy/.env.example deploy/.env
vim deploy/.env  # 填入你的API密钥

# 启动服务
cd deploy
docker-compose up -d
```

#### 3. SSL 证书配置
```bash
# 使用 Let's Encrypt 获取免费SSL证书
sudo apt install certbot
sudo certbot certonly --standalone -d your-domain.com

# 复制证书到项目目录
sudo cp /etc/letsencrypt/live/your-domain.com/fullchain.pem deploy/ssl/cert.pem
sudo cp /etc/letsencrypt/live/your-domain.com/privkey.pem deploy/ssl/key.pem
```

### 方案二：传统部署

#### 1. 服务器环境
```bash
# Ubuntu/Debian
sudo apt update
sudo apt install python3.11 python3-pip ffmpeg nginx

# 安装 uv
pip install uv
```

#### 2. 项目部署
```bash
# 克隆项目
git clone <your-repo-url>
cd video2txt

# 安装依赖
uv sync

# 配置环境变量
cp .env.example .env
vim .env  # 填入API密钥

# 启动服务（使用 systemd）
sudo cp deploy/video2txt.service /etc/systemd/system/
sudo systemctl enable video2txt
sudo systemctl start video2txt
```

## 🔧 配置说明

### 环境变量 (.env)
```env
# 百度 ASR
BAIDU_API_KEY=your_baidu_api_key
BAIDU_SECRET_KEY=your_baidu_secret_key

# 阿里云 OSS
OSS_ACCESS_KEY_ID=your_oss_access_key_id
OSS_ACCESS_KEY_SECRET=your_oss_access_key_secret
OSS_BUCKET_NAME=your_bucket_name
OSS_ENDPOINT=your_oss_endpoint

# 其他配置...
```

### 域名配置
1. 购买域名并配置DNS解析到服务器IP
2. 修改 `nginx.conf` 中的 `your-domain.com`
3. 获取SSL证书

## 📊 监控和维护

### 服务状态检查
```bash
# Docker 方式
docker-compose ps
docker-compose logs -f

# 传统方式
sudo systemctl status video2txt
journalctl -u video2txt -f
```

### 性能监控
- CPU和内存使用率
- 磁盘空间（临时文件清理）
- 网络带宽
- API调用频率和成功率

## 🔒 安全建议

1. **防火墙配置**：只开放必要端口（80, 443）
2. **API限流**：防止恶意调用
3. **文件上传限制**：限制文件大小和类型
4. **日志监控**：监控异常访问
5. **定期备份**：备份配置和重要数据

## 💰 成本估算

### 服务器成本
- **小型应用**：2核4G，约50-100元/月
- **中型应用**：4核8G，约100-200元/月
- **大型应用**：8核16G，约200-500元/月

### API调用成本
- **百度ASR**：约0.02元/分钟
- **阿里云OSS**：存储+流量费用
- **带宽**：根据用户量计算

## 🎯 扩展方案

### 负载均衡
```yaml
# docker-compose.yml 扩展
video2txt-backend:
  deploy:
    replicas: 3
```

### 数据库集成
- 用户管理
- 转写历史
- 使用统计

### CDN加速
- 静态资源分发
- 全球加速

