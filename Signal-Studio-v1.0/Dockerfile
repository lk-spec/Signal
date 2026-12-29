FROM node:22-bookworm-slim AS build
WORKDIR /src
ENV NEXT_TELEMETRY_DISABLED=1
COPY models/package*.json ./models/
COPY web/package*.json ./web/
RUN npm --prefix models ci --ignore-scripts && npm --prefix web ci
COPY web ./web
RUN npm --prefix web run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m signal && mkdir /state && chown signal /state
COPY server ./server
COPY data ./data
COPY product.py .
COPY --from=build /src/models ./models
COPY --from=build /src/web/out ./web/out
USER signal
ENV SIGNAL_FILE=/state/studio.db
EXPOSE 8000
CMD ["python","-m","uvicorn","server.api:app","--host","0.0.0.0","--port","8000"]
