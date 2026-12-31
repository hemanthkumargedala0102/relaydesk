FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY relaydesk ./relaydesk
RUN pip install --no-cache-dir .
RUN useradd -m relaydesk && mkdir /app/.local && chown relaydesk:relaydesk /app/.local
USER relaydesk
EXPOSE 8000
CMD ["uvicorn", "relaydesk.api:app", "--host", "0.0.0.0", "--port", "8000"]
