"use strict";

const http = require("http");
const crypto = require("crypto");
const QRCode = require("qrcode");

const BRIDGE_HOST = process.env.BOTILLERO_BRIDGE_HOST || "127.0.0.1";
const BRIDGE_PORT = Number(process.env.BOTILLERO_BRIDGE_PORT || 3001);
const INTERNAL_TOKEN = process.env.BOTILLERO_INTERNAL_TOKEN || "dev-change-me";

const QR_PAGE = `<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="referrer" content="no-referrer">
  <title>Vincular WhatsApp - BoTillero</title>
  <style>
    body { font-family: system-ui, sans-serif; text-align: center; margin: 2rem auto; padding: 0 1rem; max-width: 32rem; color: #17202a; }
    img { width: min(80vw, 400px); height: auto; image-rendering: pixelated; }
    #status { min-height: 1.5em; }
  </style>
</head>
<body>
  <h1>Vincular WhatsApp</h1>
  <p id="status">Esperando el código QR...</p>
  <img id="qr" alt="Código QR de vinculación de WhatsApp" hidden>
  <p>En WhatsApp, abre <strong>Dispositivos vinculados</strong> y selecciona <strong>Vincular dispositivo</strong>.</p>
  <script>
    const status = document.getElementById("status");
    const image = document.getElementById("qr");
    async function refreshQr() {
      try {
        const [qrResponse, healthResponse] = await Promise.all([
          fetch("/qr.png?t=" + Date.now(), { cache: "no-store" }),
          fetch("/health", { cache: "no-store" })
        ]);
        if (healthResponse.ok && (await healthResponse.json()).connected) {
          image.hidden = true;
          status.textContent = "WhatsApp ya está conectado.";
          return;
        }
        if (qrResponse.status === 404) {
          image.hidden = true;
          status.textContent = "Esperando el código QR...";
          return;
        }
        if (!qrResponse.ok) throw new Error("No se pudo cargar el QR");
        const url = URL.createObjectURL(await qrResponse.blob());
        const previousUrl = image.dataset.url;
        image.src = url;
        image.dataset.url = url;
        image.hidden = false;
        status.textContent = "Escanea este código desde WhatsApp.";
        if (previousUrl) URL.revokeObjectURL(previousUrl);
      } catch {
        image.hidden = true;
        status.textContent = "No se pudo conectar con el puente de WhatsApp.";
      }
    }
    refreshQr();
    setInterval(refreshQr, 2000);
  </script>
</body>
</html>`;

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
function startBridgeServer({ getSocket, getQr, isConnected }) {
  const server = http.createServer(async (req, res) => {
    const pathname = (req.url || "").split("?")[0];

    if (req.method === "GET" && pathname === "/health") {
      return sendJson(res, 200, { ok: true, connected: isConnected() });
    }

    if (req.method === "GET" && pathname === "/qr") {
      res.writeHead(200, {
        "Content-Type": "text/html; charset=utf-8",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      });
      return res.end(QR_PAGE);
    }

    if (req.method === "GET" && pathname === "/qr.png") {
      const qr = getQr();
      if (!qr) {
        res.writeHead(404, {
          "Content-Type": "text/plain; charset=utf-8",
          "Cache-Control": "no-store",
        });
        return res.end("No hay un QR pendiente.");
      }

      try {
        const image = await QRCode.toBuffer(qr, {
          type: "png",
          width: 400,
          margin: 4,
          errorCorrectionLevel: "L",
        });
        res.writeHead(200, {
          "Content-Type": "image/png",
          "Cache-Control": "no-store",
          "X-Content-Type-Options": "nosniff",
        });
        return res.end(image);
      } catch (err) {
        console.error("[Bridge] No se pudo generar la imagen del QR:", err.message);
        return sendJson(res, 500, { ok: false, error: "No se pudo generar el QR" });
      }
    }

    if (!verifyToken(req)) {
      return sendJson(res, 401, { ok: false, error: "Token interno inválido" });
    }

    if (req.method === "POST" && pathname === "/send") {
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
