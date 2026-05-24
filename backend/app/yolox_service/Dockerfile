FROM pytorch/pytorch:1.12.1-cuda11.3-cudnn8-runtime

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app
ENV CUDA_DEVICE_ORDER=PCI_BUS_ID
ENV NVIDIA_VISIBLE_DEVICES=0
ENV NVIDIA_DRIVER_CAPABILITIES=compute,utility
ENV DETECTION_DEVICE=cuda:0
WORKDIR /app

RUN apt-get update && apt-get install -y \
    libglib2.0-0 \
    libsm6 \
    libxrender1 \
    libxext6 \
    libxcb1 \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    torch==1.12.1+cu113 \
    torchvision==0.13.1+cu113 \
    --extra-index-url https://download.pytorch.org/whl/cu113

RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple   \
    fastapi \
    uvicorn \
    python-multipart \
    matplotlib \
    numpy \
    pycocotools \
    scipy \
    shapely \
    six \
    terminaltables \
    tqdm \
    openmim

RUN mim install "mmengine==0.10.6"
RUN mim install "mmcv==2.1.0"

COPY ./yolox_service /app

EXPOSE 6000

CMD ["python3", "api/detection_api.py", "--host", "0.0.0.0", "--port", "6000"]
