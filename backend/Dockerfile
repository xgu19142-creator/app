FROM python:3.12-slim

WORKDIR /app

# 依赖层单独缓存，代码改动不重装包
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# data 目录挂载卷时 SQLite 文件落在宿主机
RUN mkdir -p data

EXPOSE 8000

# Railway 通过 $PORT 动态分配端口；本地 Docker 默认 8000
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
