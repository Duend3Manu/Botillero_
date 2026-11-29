FROM node:20-slim

ENV NODE_ENV=production

WORKDIR /app/bridge-wa
COPY bridge-wa/package.json bridge-wa/package-lock.json ./
RUN npm ci --omit=dev

COPY bridge-wa/src/ ./src/

EXPOSE 3001
CMD ["node", "src/index.js"]
