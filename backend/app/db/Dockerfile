FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY . /app

RUN pip install --no-cache-dir \
    fastapi \
    uvicorn \
    pymysql \
    cryptography \
    "pydantic>=2,<3"

EXPOSE 6003

CMD ["python", "database_api.py", "--host", "0.0.0.0", "--port", "6003"]
