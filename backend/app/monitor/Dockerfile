FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app/

# 安装系统依赖：curl（健康检查）和 ffmpeg（视频下载）
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt /app/requirements.txt

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码（构建上下文是 monitor/ 目录）
COPY . /app/monitor

# 创建下载目录
RUN mkdir -p /app/downloads

EXPOSE 6005

CMD ["python", "-m", "monitor.main", "--host", "0.0.0.0", "--port", "6005"]
