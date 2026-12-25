FROM python:3.11.11-slim-bookworm AS foundation
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /work
COPY stack/requirements-core.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements-core.txt
COPY rl_research rl_research
COPY stack stack
COPY tests tests
CMD ["python","-m","pytest","-q","tests/test_rl_foundation.py","tests/test_protocol.py"]
FROM foundation AS training
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY stack/requirements-training.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements-training.txt
