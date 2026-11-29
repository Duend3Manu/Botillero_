"use strict";

const sharp = require("sharp");
const { downloadMediaMessage } = require("@whiskeysockets/baileys");

function getQuotedTarget(msg) {
  const ctx = msg.message?.extendedTextMessage?.contextInfo;
  if (!ctx?.quotedMessage) return null;
  return {
    key: {
      remoteJid: msg.key.remoteJid,
      id: ctx.stanzaId,
      participant: ctx.participant,
    },
    message: ctx.quotedMessage,
  };
}

/**
 * Convierte una imagen (directa o citada) en sticker WebP 512x512.
 */
async function handleStickerCommand(sock, msg) {
  const chatId = msg.key.remoteJid;
  const quoted = getQuotedTarget(msg);
  const target = msg.message?.imageMessage
    ? msg
    : quoted?.message?.imageMessage
      ? quoted
      : null;

  if (!target) {
    await sock.sendMessage(
      chatId,
      { text: "🎨 Envía una imagen o responde a una con *!s* para crear un sticker." },
      { quoted: msg }
    );
    return;
  }

  try {
    const buffer = await downloadMediaMessage(target, "buffer", {});
    const webpBuffer = await sharp(buffer)
      .resize(512, 512, { fit: "contain", background: { r: 0, g: 0, b: 0, alpha: 0 } })
      .webp({ quality: 80 })
      .toBuffer();

    await sock.sendMessage(chatId, { sticker: webpBuffer }, { quoted: msg });
  } catch (err) {
    console.error("[Stickers] Error creando sticker:", err.message);
    await sock.sendMessage(
      chatId,
      { text: "❌ No pude convertir esa imagen en sticker." },
      { quoted: msg }
    );
  }
}

/**
 * Convierte un sticker citado en imagen PNG.
 */
async function handleToImgCommand(sock, msg) {
  const chatId = msg.key.remoteJid;
  const quoted = getQuotedTarget(msg);

  if (!quoted?.message?.stickerMessage) {
    await sock.sendMessage(
      chatId,
      { text: "🖼️ Debes responder a un sticker con *!toimg* para convertirlo en imagen." },
      { quoted: msg }
    );
    return;
  }

  try {
    const buffer = await downloadMediaMessage(quoted, "buffer", {});
    const pngBuffer = await sharp(buffer).png().toBuffer();

    await sock.sendMessage(
      chatId,
      { image: pngBuffer, caption: "🖼️ ¡Aquí tienes tu sticker como imagen!" },
      { quoted: msg }
    );
  } catch (err) {
    console.error("[Stickers] Error convirtiendo sticker a imagen:", err.message);
    await sock.sendMessage(
      chatId,
      { text: "❌ No pude convertir el sticker a imagen." },
      { quoted: msg }
    );
  }
}

module.exports = { handleStickerCommand, handleToImgCommand };
