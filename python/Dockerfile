FROM python:3.12-slim
WORKDIR /app
COPY strategy ./strategy
RUN useradd --create-home strategy
USER strategy
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "strategy.runner"]
