FROM pytorch/pytorch:1.12.1-cuda11.3-cudnn8-runtime

ENV PYTHONUNBUFFERED=1
WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN apt-get update && apt-get install -y \
    libglib2.0-0 \
    libsm6 \
    libxrender1 \
    libxext6 \
    libgl1 \
    libxcb1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple \
    anyio==3.7.1 \
    click==8.1.8 \
    easydict==1.13 \
    fastapi==0.103.2 \
    matplotlib==3.5.3 \
    numpy==1.21.6 \
    opencv-python-headless==4.12.0.88 \
    Pillow==9.5.0 \
    prettytable==3.7.0 \
    protobuf==4.24.4 \
    pydantic==2.5.3 \
    python-multipart==0.0.8 \
    PyYAML==6.0.1 \
    scikit-learn==1.0.2 \
    scipy==1.7.3 \
    tensorboardX==2.6.2.2 \
    timm==0.4.9 \
    tqdm==4.67.1 \
    uvicorn==0.22.0 \
    yacs==0.1.8 \
    gdown \
    mat4py

    
COPY . /app
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple hexhamming==1.0 progressbar2


EXPOSE 6001

CMD ["python3", "api/identification_api.py", "--host", "0.0.0.0", "--port", "6001"]
