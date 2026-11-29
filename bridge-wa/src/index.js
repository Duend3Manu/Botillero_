"use strict";

const path = require("path");
require("dotenv").config({ path: path.resolve(__dirname, "..", "..", ".env") });

const pino = require("pino");
const qrcode = require("qrcode-terminal");
const {
  default: makeWASocket,
  useMultiFileAuthState,
  DisconnectReason,
  fetchLatestBaileysVersion,
} = require("@whiskeysockets/baileys");

const { sendEventToBrain } = require("./brain-client");
const { startBridgeServer } = require("./server");
const { handleStickerCommand, handleToImgCommand } = require("./media-stickers");

const AUTH_DIR = path.resolve(__dirname, "..", "auth_info");

let currentSocket = null;
let currentQr = null;
let connected = false;
let reconnectAttempts = 0;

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

async function connectToWhatsApp() {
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
      const text = extractText(msg.message).trim();
      if (!text) continue;

      const chatId = msg.key.remoteJid;
      const isGroup = Boolean(chatId && chatId.endsWith("@g.us"));
      const senderId = msg.key.participant || chatId;

      if (msg.key.fromMe && !/^[!/]/.test(text)) continue;

      const lowerCmd = text.toLowerCase().split(/\s+/)[0];
      if (lowerCmd === "!s" || lowerCmd === "/s") {
        await handleStickerCommand(sock, msg);
        continue;
      }
      if (lowerCmd === "!toimg" || lowerCmd === "/toimg") {
        await handleToImgCommand(sock, msg);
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
        has_media: Boolean(msg.message.imageMessage || msg.message.videoMessage || msg.message.audioMessage || msg.message.stickerMessage),
        mentioned_ids: mentionedIds,
      });

      if (brainReply?.ok && brainReply.data?.media_type === "image" && brainReply.data?.media_path) {
        await sock.sendMessage(
          chatId,
          { image: { url: brainReply.data.media_path }, caption: brainReply.data.reply_text || "" },
          { quoted: msg }
        );
      } else if (brainReply?.ok && brainReply.data?.media_type === "audio" && brainReply.data?.media_path) {
        await sock.sendMessage(
          chatId,
          { audio: { url: brainReply.data.media_path }, mimetype: "audio/mpeg", ptt: true },
          { quoted: msg }
        );
      } else if (brainReply?.ok && brainReply.data?.action === "tag_all" && isGroup) {
        const meta = await sock.groupMetadata(chatId);
        const mentions = (meta.participants || []).map((p) => p.id);
        await sock.sendMessage(chatId, { text: brainReply.data.reply_text, mentions }, { quoted: msg });
      } else if (
        brainReply?.ok &&
        ["kick", "add_participant", "ban_temp"].includes(brainReply.data?.action) &&
        isGroup
      ) {
        const meta = await sock.groupMetadata(chatId);
        const senderEntry = (meta.participants || []).find((p) => p.id === senderId);
        const isAdmin = Boolean(senderEntry?.admin);
        if (!isAdmin) {
          await sock.sendMessage(chatId, { text: "⛔ Solo los administradores pueden usar este comando." }, { quoted: msg });
          continue;
        }
        const ctx = msg.message?.extendedTextMessage?.contextInfo;
        const target =
          brainReply.data.action_payload?.participant ||
          ctx?.mentionedJid?.[0] ||
          ctx?.participant;
        if (!target) {
          await sock.sendMessage(chatId, { text: "Debes mencionar o responder al usuario." }, { quoted: msg });
          continue;
        }
        if (brainReply.data.action === "add_participant") {
          await sock.groupParticipantsUpdate(chatId, [target], "add");
          await sock.sendMessage(chatId, { text: `✅ Se intentó agregar a @${target.split("@")[0]}.`, mentions: [target] });
        } else if (brainReply.data.action === "kick") {
          await sock.groupParticipantsUpdate(chatId, [target], "remove");
          await sock.sendMessage(chatId, { text: `👢 @${target.split("@")[0]} fue expulsado del grupo.`, mentions: [target] });
        } else if (brainReply.data.action === "ban_temp") {
          const minutes = brainReply.data.action_payload?.minutes || 5;
          await sock.groupParticipantsUpdate(chatId, [target], "remove");
          await sock.sendMessage(
            chatId,
            { text: `⏳ @${target.split("@")[0]} fue baneado por *${minutes} min*.`, mentions: [target] }
          );
          setTimeout(async () => {
            try {
              await sock.groupParticipantsUpdate(chatId, [target], "add");
              await sock.sendMessage(
                chatId,
                { text: `⏳ ¡El tiempo de ban expiró! @${target.split("@")[0]} ha vuelto al grupo.`, mentions: [target] }
              );
            } catch (e) {
              console.error("[Bridge] Error en desbaneo:", e.message);
            }
          }, minutes * 60 * 1000);
        }
      } else if (brainReply?.ok && brainReply.data?.reply_text) {
        await sock.sendMessage(chatId, { text: brainReply.data.reply_text }, { quoted: msg });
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
          await sock.sendMessage(chatId, { text: res.data.reply_text });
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
