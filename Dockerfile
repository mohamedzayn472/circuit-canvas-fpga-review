FROM node:22-bookworm-slim

ENV NODE_ENV=production \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    AICHD_PUBLIC_DEMO=1 \
    PATH="/opt/venv/bin:${PATH}"

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv build-essential yosys iverilog \
    && yosys -V \
    && iverilog -V \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install only the runtime Python dependencies used by predict.py and review validation.
COPY requirements.runtime.txt ./
RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/python -m pip install --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.runtime.txt

# Install the dashboard dependencies with the lockfile before copying source.
COPY dashboard/package.json dashboard/package-lock.json ./dashboard/
WORKDIR /app/dashboard
RUN npm ci --include=dev --no-audit --no-fund

# Copy only the dashboard, backend runtime, curated public review bundles, and README.
WORKDIR /app
COPY dashboard ./dashboard
COPY rtl_gate_estimator ./rtl_gate_estimator
COPY examples/streaming_daq/reviews/fifo16_to_fifo512_pass/review.json ./examples/streaming_daq/reviews/fifo16_to_fifo512_pass/review.json
COPY examples/streaming_daq/reviews/fifo16_to_oversized_reserve_fail/review.json ./examples/streaming_daq/reviews/fifo16_to_oversized_reserve_fail/review.json
COPY README.md ./README.md

WORKDIR /app/dashboard
RUN npm run build

WORKDIR /app/rtl_gate_estimator
RUN /opt/venv/bin/python scripts/verify_deployment_readiness.py

WORKDIR /app/dashboard
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:'+(process.env.PORT||3000)+'/api/health').then(r=>process.exit(r.status===200?0:1)).catch(()=>process.exit(1))"

CMD ["sh", "-c", "npm run start -- --hostname 0.0.0.0 --port ${PORT:-3000}"]
