"use strict";

const path = require("path");

const COMMAND_PATTERN = /^\s*([!/])([a-zA-Z0-9_áéíóúñÁÉÍÓÚÑ18]+)(?=\s|$)/;
const BOT_MENTION_PATTERN = /\b(bot|boot|bott|bbot)\b/i;

function getExplicitCommand(text) {
  const match = COMMAND_PATTERN.exec(text);
  return match ? { prefix: match[1], name: match[2].toLowerCase() } : null;
}

function isBotMention(text) {
  return BOT_MENTION_PATTERN.test(text);
}

async function reactToMessage(sock, msg, reaction) {
  try {
    await sock.sendMessage(msg.key.remoteJid, {
      react: { text: reaction, key: msg.key },
    });
  } catch (err) {
    console.warn("[Bridge] No se pudo reaccionar al mensaje:", err.message);
  }
}

async function acknowledgeCommand(sock, msg, command) {
  try {
    await sock.sendMessage(
      msg.key.remoteJid,
      { text: `Ya, voy al tiro con *${command.prefix}${command.name}*... 🫡` },
      { quoted: msg }
    );
  } catch (err) {
    console.warn("[Bridge] No se pudo confirmar el comando:", err.message);
  }
}

async function sendAudioReply(sock, msg, mediaPath) {
  const mimetype = path.extname(mediaPath).toLowerCase() === ".ogg"
    ? "audio/ogg"
    : "audio/mpeg";

  return sock.sendMessage(
    msg.key.remoteJid,
    { audio: { url: mediaPath }, mimetype, ptt: false },
    { quoted: msg }
  );
}

module.exports = {
  acknowledgeCommand,
  getExplicitCommand,
  isBotMention,
  reactToMessage,
  sendAudioReply,
};
