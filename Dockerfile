FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY mcp_server.py /app/mcp_server.py
COPY agent-web-readiness-auditor/src /app/agent-web-readiness-auditor/src
COPY biopharma-regulatory-intel/src /app/biopharma-regulatory-intel/src
COPY b2b-website-lead-audit-scraper/src /app/b2b-website-lead-audit-scraper/src

ENV PYTHONUNBUFFERED=1

ENTRYPOINT ["python", "/app/mcp_server.py"]
