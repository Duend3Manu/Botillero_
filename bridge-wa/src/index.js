"use strict";

const path = require("path");
require("dotenv").config({ path: path.resolve(__dirname, "..", "..", ".env") });

const pino = require("pino");
const qrcode = require("qrcode-terminal");
const { getBaileys } = require("./baileys");

const { sendEventToBrain } = require("./brain-client");
const { startBridgeServer } = require("./server");
const {
  acknowledgeCommand,
  getExplicitCommand,
  reactToMessage,
  sendAudioReply,
} = require("./message-feedback");
const {
  detectKind,
  handleStickerCommand,
  handleStickerPackCommand,
  handleToImgCommand,
  initMediaStickers,
} = require("./media-stickers");
const { isBlacklisted, recordCommand, recordRapidActivity, resetBlacklist } = require("./command-flood-guard");
const { isOwner } = require("./owner");

const AUTH_DIR = path.resolve(__dirname, "..", "auth_info");

let currentSocket = null;
let currentQr = null;
let connected = false;
let reconnectAttempts = 0;

// Última imagen/video/gif recordada por chat (para /s sin responder al media).
const lastMediaByChat = new Map();

function rememberMedia(chatId, msg) {
  if (!chatId) return;
  lastMediaByChat.delete(chatId);
  lastMediaByChat.set(chatId, { key: msg.key, message: msg.message });
  if (lastMediaByChat.size > 100) {
    const oldest = lastMediaByChat.keys().next().value;
    lastMediaByChat.delete(oldest);
  }
}

function extractText(message) {
  if (!message) return "";
  return (
    message.conversation ||
    message.extendedTextMessage?.text ||
    message.imageMessage?.caption ||
    message.videoMessage?.caption ||
    ""
  );
}

// Comando oculto (no aparece en el menú), solo para el dueño.
const RESET_BLACKLIST_COMMANDS = new Set(["!reset"]);

async function connectToWhatsApp() {
  const baileys = await getBaileys();
  const makeWASocket = baileys.makeWASocket;
  const { useMultiFileAuthState, fetchLatestBaileysVersion, DisconnectReason } = baileys;
  initMediaStickers(baileys);

  const { state, saveCreds } = await useMultiFileAuthState(AUTH_DIR);
  const { version } = await fetchLatestBaileysVersion();

  const sock = makeWASocket({
    version,
    auth: state,
    logger: pino({ level: "silent" }),
    printQRInTerminal: false,
    browser: ["BoTillero 2.0", "Chrome", "1.0.0"],
  });

  currentSocket = sock;

  sock.ev.on("creds.update", saveCreds);

  sock.ev.on("connection.update", (update) => {
    const { connection, lastDisconnect, qr } = update;

    if (qr) {
      currentQr = qr;
      console.log("[Bridge] Escanea el código QR o abre http://localhost:3001/qr:");
      qrcode.generate(qr, { small: true });
    }

    if (connection === "open") {
      currentQr = null;
      connected = true;
      reconnectAttempts = 0;
      console.log("[Bridge] Conectado a WhatsApp vía Baileys.");
    } else if (connection === "close") {
      currentQr = null;
      connected = false;
      const statusCode = lastDisconnect?.error?.output?.statusCode;
      const shouldReconnect = statusCode !== DisconnectReason.loggedOut;

      console.warn(`[Bridge] Conexión cerrada (código: ${statusCode || "desconocido"}).`);
      if (shouldReconnect) {
        const delayMs = Math.min(30000, 2000 * Math.pow(2, reconnectAttempts));
        reconnectAttempts += 1;
        console.log(`[Bridge] Reconectando en ${delayMs / 1000}s...`);
        setTimeout(connectToWhatsApp, delayMs);
      } else {
        console.error("[Bridge] Sesión cerrada desde el teléfono. Borra auth_info/ y vuelve a escanear QR.");
      }
    }
  });

  sock.ev.on("messages.upsert", async ({ messages, type }) => {
    if (type !== "notify") return;

    for (const msg of messages) {
      if (!msg.message) continue;
      const chatId = msg.key.remoteJid;

      // Recuerda la última foto/video/gif del chat antes de cualquier otra cosa.
      if (detectKind(msg.message)) {
        rememberMedia(chatId, msg);
      }

      const text = extractText(msg.message).trim();
      if (!text) continue;

      const isGroup = Boolean(chatId && chatId.endsWith("@g.us"));
      const senderId = msg.key.participant || chatId;
      const command = getExplicitCommand(text);

      if (isGroup && !msg.key.participant) continue;

      const owner = isOwner(senderId);
      const lowerCmd = text.toLowerCase().split(/\s+/)[0];
      if (RESET_BLACKLIST_COMMANDS.has(lowerCmd)) {
        if (owner) {
          const removed = resetBlacklist();
          await sock.sendMessage(
            chatId,
            { text: `✅ Blacklist reseteada. Usuarios liberados: ${removed}.` },
            { quoted: msg }
          );
        }
        continue;
      }

      // El dueño nunca entra en blacklist ni cuenta para el flood.
      if (!owner && isBlacklisted(senderId)) continue;
      if (msg.key.fromMe && !/^[!/]/.test(text)) continue;

      const floodStatuses = [];
      if (command && !owner) {
        floodStatuses.push(recordRapidActivity(senderId));
        floodStatuses.push(recordCommand(senderId));
      }

      if (floodStatuses.some((status) => status.status === "blacklisted")) {
        await reactToMessage(sock, msg, "🚫");
        const mentionedUser = `@${senderId.split("@")[0]}`;
        await sock.sendMessage(
          chatId,
          {
            text: `Te lo advertí pajaron ql ${mentionedUser}, a la blacklist por flood durante 30 min.`,
            mentions: [senderId],
          },
          { quoted: msg }
        );
        continue;
      }
      if (floodStatuses.some((status) => status.status === "warning")) {
        await reactToMessage(sock, msg, "⚠️");
        await sock.sendMessage(
          chatId,
          {
            text: "te pican los dedos?,Si repites el flood, te bloqueo 30 minutos por wn, ¿tamos? o hablo chino yo.",
          },
          { quoted: msg }
        );
        continue;
      }
      if (command) {
        await reactToMessage(sock, msg, "⏳");
        await acknowledgeCommand(sock, msg, command);
      }

      if (["!s", "/s", "!sticker", "/sticker"].includes(lowerCmd)) {
        try {
          await handleStickerCommand(sock, msg, () => lastMediaByChat.get(chatId));
          if (command) await reactToMessage(sock, msg, "✅");
        } catch (err) {
          console.error("[Bridge] Error procesando el comando de sticker:", err.message);
          if (command) await reactToMessage(sock, msg, "❌");
        }
        continue;
      }
      if (["!pack", "/pack", "!paquete", "/paquete"].includes(lowerCmd)) {
        try {
          await handleStickerPackCommand(sock, msg, () => lastMediaByChat.get(chatId));
          if (command) await reactToMessage(sock, msg, "✅");
        } catch (err) {
          console.error("[Bridge] Error creando paquete de stickers:", err.message);
          if (command) await reactToMessage(sock, msg, "❌");
        }
        continue;
      }
      if (lowerCmd === "!toimg" || lowerCmd === "/toimg") {
        try {
          await handleToImgCommand(sock, msg);
          if (command) await reactToMessage(sock, msg, "✅");
        } catch (err) {
          console.error("[Bridge] Error procesando la conversión de sticker:", err.message);
          if (command) await reactToMessage(sock, msg, "❌");
        }
        continue;
      }

      const mentionedIds = msg.message?.extendedTextMessage?.contextInfo?.mentionedJid || [];

      const brainReply = await sendEventToBrain({
        event_type: "message",
        chat_id: chatId,
        sender_id: senderId,
        sender_name: msg.pushName || "Usuario",
        message_id: msg.key.id,
        text,
        is_group: isGroup,
        whatsapp_connected: connected,
        bridge_uptime_seconds: process.uptime(),
        has_media: Boolean(
          msg.message.imageMessage ||
            msg.message.videoMessage ||
            msg.message.audioMessage ||
            msg.message.stickerMessage ||
            msg.message.viewOnceMessage ||
            msg.message.viewOnceMessageV2
        ),
        mentioned_ids: mentionedIds,
      });

      if (!brainReply?.ok) {
        if (command) await reactToMessage(sock, msg, "❌");
        continue;
      }

      try {
        const data = brainReply.data || {};
        if (data.media_type === "image" && data.media_path) {
          await sock.sendMessage(
            chatId,
            { image: { url: data.media_path }, caption: data.reply_text || "" },
            { quoted: msg }
          );
        } else if (data.media_type === "audio" && data.media_path) {
          const mediaPaths = Array.isArray(data.media_paths) && data.media_paths.length
            ? data.media_paths
            : [data.media_path];
          for (const mediaPath of mediaPaths) {
            await sendAudioReply(sock, msg, mediaPath);
          }
        } else if (data.action === "tag_all" && isGroup) {
          const meta = await sock.groupMetadata(chatId);
          const mentions = (meta.participants || []).map((p) => p.id);
          await sock.sendMessage(chatId, { text: data.reply_text, mentions }, { quoted: msg });
        } else if (data.action === "add_participant" && isGroup) {
          const meta = await sock.groupMetadata(chatId);
          const senderEntry = (meta.participants || []).find((p) => p.id === senderId);
          if (!senderEntry?.admin) {
            await sock.sendMessage(
              chatId,
              { text: "⛔ Solo los administradores pueden usar este comando." },
              { quoted: msg }
            );
            if (command) await reactToMessage(sock, msg, "❌");
            continue;
          }
          const ctx = msg.message?.extendedTextMessage?.contextInfo;
          const target =
            data.action_payload?.participant ||
            ctx?.mentionedJid?.[0] ||
            ctx?.participant;
          if (!target) {
            await sock.sendMessage(
              chatId,
              { text: "Debes mencionar o responder al usuario." },
              { quoted: msg }
            );
            if (command) await reactToMessage(sock, msg, "❌");
            continue;
          }
          await sock.groupParticipantsUpdate(chatId, [target], "add");
          await sock.sendMessage(chatId, {
            text: `✅ Se intentó agregar a @${target.split("@")[0]}.`,
            mentions: [target],
          });
        } else if (data.reply_text) {
          await sock.sendMessage(chatId, { text: data.reply_text }, { quoted: msg });
        } else if (command) {
          await sock.sendMessage(
            chatId,
            { text: `No reconocí *${command.prefix}${command.name}*. Prueba con !menu.` },
            { quoted: msg }
          );
          await reactToMessage(sock, msg, "❌");
          continue;
        }
        const finalReaction = data.reaction || (command ? "✅" : null);
        if (finalReaction) await reactToMessage(sock, msg, finalReaction);
      } catch (err) {
        console.error("[Bridge] Error procesando la respuesta de FastAPI:", err.message);
        if (command) await reactToMessage(sock, msg, "❌");
      }
    }
  });

  sock.ev.on("messages.update", async (updates) => {
    for (const { key, update } of updates) {
      if (!key?.remoteJid || key.fromMe) continue;
      const chatId = key.remoteJid;
      const senderId = key.participant || chatId;
      const senderName = senderId.split("@")[0];

      const editedMsg = update?.message?.editedMessage?.message;
      if (editedMsg) {
        const newText = extractText(editedMsg).trim();
        if (!newText) continue;
        const res = await sendEventToBrain({
          event_type: "message_edit",
          chat_id: chatId,
          sender_id: senderId,
          sender_name: senderName,
          message_id: key.id,
          text: newText,
          is_group: chatId.endsWith("@g.us"),
        });
        if (res?.ok && res.data?.reply_text) {
          await sock.sendMessage(chatId, { text: res.data.reply_text });
        }
      } else if (update?.message === null || update?.messageStubType === 1) {
        const res = await sendEventToBrain({
          event_type: "message_delete",
          chat_id: chatId,
          sender_id: senderId,
          sender_name: senderName,
          message_id: key.id,
          is_group: chatId.endsWith("@g.us"),
        });
        if (res?.ok && res.data?.reply_text) {
          await sock.sendMessage(chatId, { text: res.data.reply_text, mentions: [senderId] });
        }
      }
    }
  });

  sock.ev.on("group-participants.update", async ({ id, participants, action }) => {
    if (action !== "add" || !id?.endsWith("@g.us")) return;
    try {
      const meta = await sock.groupMetadata(id);
      const desc = meta.desc || "Bienvenido(a) a nuestro grupo.";
      for (const participant of participants) {
        const mention = `@${participant.split("@")[0]}`;
        await sock.sendMessage(id, {
          text: `¡Hola ${mention}, bienvenido al grupo *${meta.subject}*! 👋\n\n📖 *Información / Reglas:*\n${desc}`,
          mentions: [participant],
        });
      }
    } catch (err) {
      console.error("[Bridge] Error en bienvenida de grupo:", err.message);
    }
  });
}

startBridgeServer({
  getSocket: () => currentSocket,
  getQr: () => currentQr,
  isConnected: () => connected,
});

connectToWhatsApp().catch((err) => {
  console.error("[Bridge] Error fatal iniciando Baileys:", err);
  process.exit(1);
});
