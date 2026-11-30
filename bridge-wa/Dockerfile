FROM node:20-slim

ENV NODE_ENV=production

WORKDIR /app/bridge-wa
COPY bridge-wa/package.json bridge-wa/package-lock.json ./
RUN npm ci --omit=dev

# ffmpeg/ffprobe para convertir GIF y video en stickers animados
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY bridge-wa/src/ ./src/

EXPOSE 3001
CMD ["node", "src/index.js"]
