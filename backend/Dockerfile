FROM python:3.12-slim

WORKDIR /app

# 依赖层单独缓存，代码改动不重装包
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# data 目录挂载卷时 SQLite 文件落在宿主机
RUN mkdir -p data

# 非 root 运行，降低容器逃逸风险
RUN adduser --disabled-password --gecos "" appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
