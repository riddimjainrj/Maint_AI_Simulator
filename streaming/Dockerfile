FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY simulator_bridge.py ./
RUN useradd --create-home --uid 1001 bridge \
    && mkdir -p /var/lib/maintai \
    && chown -R bridge:bridge /var/lib/maintai /app

USER bridge
VOLUME ["/var/lib/maintai"]
CMD ["python", "-u", "simulator_bridge.py"]
