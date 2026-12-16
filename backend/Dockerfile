FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

ARG BUNDLE_CHAT_TOKENIZERS=0
RUN if [ "$BUNDLE_CHAT_TOKENIZERS" = "1" ]; then \
      TIKTOKEN_CACHE_DIR=/opt/qs-tokenizers python -c "import tiktoken; [tiktoken.get_encoding(name) for name in ('o200k_base', 'cl100k_base')]"; \
    fi

COPY app ./app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
