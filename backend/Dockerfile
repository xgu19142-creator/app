FROM python:3.12-slim

WORKDIR /app

# 依赖层单独缓存，代码改动不重装包
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# data 目录挂载卷时 SQLite 文件落在宿主机
RUN mkdir -p data

EXPOSE 8000

# 生产模式：关闭 --reload，worker 数量按需调整
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
