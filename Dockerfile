ARG PYTHON_BASE
FROM ${PYTHON_BASE}

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.lock.txt requirements-enterprise.lock.txt ./
ARG PLATFORM_REQUIREMENTS=requirements.txt
RUN case "$PLATFORM_REQUIREMENTS" in \
      requirements.txt|requirements.lock.txt) lock=requirements.lock.txt ;; \
      requirements-enterprise.txt|requirements-enterprise.lock.txt) lock=requirements-enterprise.lock.txt ;; \
      *) echo 'Unknown gateway dependency profile' >&2; exit 1 ;; \
    esac && python -m pip install --no-cache-dir --require-hashes -r "$lock"
COPY platform_local ./platform_local
COPY rehearsal ./rehearsal
COPY evaluation ./evaluation
COPY evidence/rtx3080-workstation-2026-12-04.json ./evidence/
COPY deploy/render.py ./deploy/render.py
RUN install -d -m 0700 -o 10001 -g 10001 /var/lib/private-inference
USER 10001:10001
EXPOSE 8000
ENTRYPOINT ["python", "-m", "uvicorn", "platform_local.vllm_backend:create_vllm_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
