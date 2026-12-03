ARG PYTHON_BASE
FROM ${PYTHON_BASE}

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY platform_local ./platform_local
COPY rehearsal/evaluate.py ./rehearsal/evaluate.py
COPY evaluation ./evaluation
RUN install -d -m 0700 -o 10001 -g 10001 /var/lib/private-inference
USER 10001:10001
EXPOSE 8000
ENTRYPOINT ["python", "-m", "uvicorn", "platform_local.vllm_backend:create_vllm_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
