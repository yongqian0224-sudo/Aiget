# 后端 API 和 worker 共用这个镜像（自带 Chromium 浏览器）
ARG BASE_IMAGE=mcr.microsoft.com/playwright/python:v1.49.1-noble
FROM ${BASE_IMAGE}

ENV PYTHONUNBUFFERED=1 TZ=Asia/Shanghai
# 中文字体：截图里的中文才不会变成方块
RUN apt-get update && apt-get install -y --no-install-recommends fonts-noto-cjk && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
# 国内服务器用清华镜像加速
ARG PIP_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple
RUN pip install --no-cache-dir -i ${PIP_INDEX} -r requirements.txt

COPY app ./app
COPY worker ./worker

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
