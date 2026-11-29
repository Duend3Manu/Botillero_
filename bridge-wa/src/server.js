"use strict";

const http = require("http");
const crypto = require("crypto");

const BRIDGE_HOST = process.env.BOTILLERO_BRIDGE_HOST || "127.0.0.1";
const BRIDGE_PORT = Number(process.env.BOTILLERO_BRIDGE_PORT || 3001);
const INTERNAL_TOKEN = process.env.BOTILLERO_INTERNAL_TOKEN || "dev-change-me";

function verifyToken(req) {
  const token = req.headers["x-botillero-token"];
  if (!token || typeof token !== "string") return false;
  const a = Buffer.from(token);
  const b = Buffer.from(INTERNAL_TOKEN);
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    let raw = "";
    req.on("data", (chunk) => {
      raw += chunk;
      if (raw.length > 5 * 1024 * 1024) {
        reject(new Error("Payload demasiado grande"));
      }
    });
    req.on("end", () => {
      try {
        resolve(raw ? JSON.parse(raw) : {});
      } catch (err) {
        reject(new Error("JSON inválido"));
      }
    });
    req.on("error", reject);
  });
}

function sendJson(res, status, data) {
  res.writeHead(status, { "Content-Type": "application/json" });
  res.end(JSON.stringify(data));
}

/**
 * Inicia el servidor HTTP local para recibir órdenes de envío desde FastAPI.
 */
function startBridgeServer({ getSocket, isConnected }) {
  const server = http.createServer(async (req, res) => {
    if (req.method === "GET" && req.url === "/health") {
      return sendJson(res, 200, { ok: true, connected: isConnected() });
    }

    if (!verifyToken(req)) {
      return sendJson(res, 401, { ok: false, error: "Token interno inválido" });
    }

    if (req.method === "POST" && req.url === "/send") {
      try {
        const sock = getSocket();
        if (!sock || !isConnected()) {
          return sendJson(res, 503, { ok: false, error: "WhatsApp no conectado" });
        }

        const body = await readJsonBody(req);
        if (!body.chat_id || !body.text) {
          return sendJson(res, 400, { ok: false, error: "Faltan chat_id o text" });
        }

        await sock.sendMessage(body.chat_id, {
          text: body.text,
          mentions: Array.isArray(body.mentions) ? body.mentions : undefined,
        });

        return sendJson(res, 200, { ok: true });
      } catch (err) {
        return sendJson(res, 500, { ok: false, error: err.message });
      }
    }

    return sendJson(res, 404, { ok: false, error: "Ruta no encontrada" });
  });

  server.listen(BRIDGE_PORT, BRIDGE_HOST, () => {
    console.log(`[Bridge] Servidor HTTP escuchando en http://${BRIDGE_HOST}:${BRIDGE_PORT}`);
  });

  return server;
}

module.exports = { startBridgeServer };
