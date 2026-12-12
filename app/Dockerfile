FROM python:3.11-slim

WORKDIR /code

RUN pip install --no-cache-dir \
    fastapi \
    uvicorn[standard] \
    pydantic \
    pydantic-settings \
    qdrant-client \
    httpx \
    langgraph

COPY . /code

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]