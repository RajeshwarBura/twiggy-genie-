FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=build_ca if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi; pip install --no-cache-dir -r requirements.txt && useradd --create-home genie && mkdir /data && chown genie /data
COPY --chmod=0644 app.py planner.py storage.py ordering.py index.html ./
COPY --chown=genie:genie data/ data/
ENV DB=/data/twiggy.db
USER genie
EXPOSE 8000
CMD ["sh","-c","exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}"]
