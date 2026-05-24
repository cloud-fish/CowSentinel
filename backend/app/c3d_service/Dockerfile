FROM pytorch/pytorch:1.12.0-cuda11.3-cudnn8-runtime

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app
WORKDIR /app


RUN apt-get update && apt-get install -y \
    libglib2.0-0 \
    libsm6 \
    libxrender1 \
    libxext6 \
    libxcb1 \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple   \
    opencv-python==4.11.0.86 \
    fastapi==0.103.2 \
    python-multipart==0.0.8 \
    uvicorn==0.22.0

COPY . /app
EXPOSE 6002

CMD ["python3", "api/action_api.py", "--host", "0.0.0.0", "--port", "6002"]
