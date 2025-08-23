FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 安装 uv
RUN pip install uv

# 复制项目文件
COPY pyproject.toml uv.lock ./
COPY *.py ./
COPY providers/ ./providers/
COPY services/ ./services/

# 安装Python依赖
RUN uv sync --frozen

# 创建必要的目录
RUN mkdir -p .tmp logs

# 健康检查端点
COPY deploy/health_check.py ./

# 暴露端口
EXPOSE 8003

# 启动命令
CMD ["uv", "run", "python", "server_sse.py", "--host", "0.0.0.0", "--port", "8003"]

