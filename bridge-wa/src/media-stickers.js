"use strict";

const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawn } = require("child_process");
const sharp = require("sharp");

let downloadMediaMessage = null;

function initMediaStickers(baileys) {
  downloadMediaMessage = baileys?.downloadMediaMessage || null;
}

const FFMPEG = process.env.FFMPEG_PATH || "ffmpeg";
const FFPROBE = process.env.FFPROBE_PATH || "ffprobe";
const MAX_SECONDS = 6;
const MAX_BYTES = 1024 * 1024;
const SIZE = 512;

// Marca de agua: paquete/creador que se inyecta en el EXIF de todo sticker.
const BOTILLERO_STICKER_META = {
  "sticker-pack-id": "b0b111e7-0000-4000-8000-b07e11e70000",
  "sticker-pack-name": "BoTillero",
  "sticker-pack-publisher": "BoTillero",
  "accessibility-text": "BoTillero",
  emojis: ["🤖"],
};

function buildStickerExif(metadata) {
  const json = Buffer.from(JSON.stringify(metadata), "utf-8");
  const exif = Buffer.concat([
    Buffer.from([
      0x49, 0x49, 0x2a, 0x00, 0x08, 0x00, 0x00, 0x00, 0x01, 0x00, 0x41, 0x57,
      0x07, 0x00,
    ]),
    Buffer.alloc(4),
    Buffer.from([0x16, 0x00, 0x00, 0x00]),
    json,
  ]);
  exif.writeUInt32LE(json.length, 14);
  return exif;
}

function makeChunk(type, data) {
  const typeBuffer = Buffer.from(type);
  const sizeBuffer = Buffer.alloc(4);
  sizeBuffer.writeUInt32LE(data.length, 0);
  const padding = data.length % 2 === 1 ? Buffer.from([0x00]) : Buffer.alloc(0);
  return Buffer.concat([typeBuffer, sizeBuffer, data, padding]);
}

/** Inyecta el EXIF con el paquete/creador BoTillero en un WebP. */
function setWebpExif(webpBuffer, metadata = BOTILLERO_STICKER_META) {
  if (
    webpBuffer.slice(0, 4).toString() !== "RIFF" ||
    webpBuffer.slice(8, 12).toString() !== "WEBP"
  ) {
    return webpBuffer;
  }

  const chunks = [];
  let offset = 12;
  while (offset + 8 <= webpBuffer.length) {
    const type = webpBuffer.slice(offset, offset + 4).toString();
    const size = webpBuffer.readUInt32LE(offset + 4);
    const chunkStart = offset;
    const chunkEnd = offset + 8 + size + (size % 2);
    if (chunkEnd > webpBuffer.length) break;
    if (type !== "EXIF") chunks.push(webpBuffer.slice(chunkStart, chunkEnd));
    offset = chunkEnd;
  }

  const exifChunk = makeChunk("EXIF", buildStickerExif(metadata));
  const body = Buffer.concat([...chunks, exifChunk]);
  const header = Buffer.alloc(12);
  header.write("RIFF", 0);
  header.writeUInt32LE(body.length + 4, 4);
  header.write("WEBP", 8);
  return Buffer.concat([header, body]);
}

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

function runBinary(bin, args, inputBuffer) {
  return new Promise((resolve, reject) => {
    const proc = spawn(bin, args, { stdio: ["pipe", "pipe", "pipe"] });
    const out = [];
    const err = [];
    proc.stdout.on("data", (d) => out.push(d));
    proc.stderr.on("data", (d) => err.push(d));
    proc.on("error", (e) => {
      reject(
        new Error(
          e.code === "ENOENT"
            ? `No encontré "${bin}". Instala ffmpeg o define FFMPEG_PATH.`
            : e.message
        )
      );
    });
    proc.on("close", (code) => {
      if (code === 0) resolve(Buffer.concat(out));
      else
        reject(
          new Error(
            Buffer.concat(err).toString().slice(-400) || `${bin} terminó con código ${code}`
          )
        );
    });
    if (inputBuffer) proc.stdin.end(inputBuffer);
    else proc.stdin.end();
  });
}

async function withTempDir(fn) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "botillero-sticker-"));
  try {
    return await fn(dir);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

/** Detecta el tipo de media dentro de un mensaje (o de un mensaje citado). */
function detectKind(message) {
  if (!message) return null;
  const doc =
    message.documentMessage ||
    message.documentWithCaptionMessage?.message?.documentMessage;
  if (doc) {
    const isGif =
      doc.mimetype === "image/gif" || (doc.fileName || "").toLowerCase().endsWith(".gif");
    if (isGif) return { media: doc, kind: "gif" };
    return null;
  }
  if (message.imageMessage) return { media: message.imageMessage, kind: "image" };
  if (message.videoMessage) return { media: message.videoMessage, kind: "video" };
  return null;
}

async function imageToSticker(buffer) {
  const webp = await sharp(buffer)
    .resize(SIZE, SIZE, { fit: "contain", background: { r: 0, g: 0, b: 0, alpha: 0 } })
    .webp({ quality: 80 })
    .toBuffer();
  return setWebpExif(webp);
}

async function gifToSticker(buffer) {
  const webp = await sharp(buffer, { animated: true })
    .resize(SIZE, SIZE, { fit: "inside" })
    .webp({ quality: 80 })
    .toBuffer();
  return setWebpExif(webp);
}

async function animatedToSticker(buffer) {
  return withTempDir(async (dir) => {
    const input = path.join(dir, "input.bin");
    const output = path.join(dir, "out.webp");
    fs.writeFileSync(input, buffer);

    const vf = `fps=12,scale=${SIZE}:${SIZE}:force_original_aspect_ratio=decrease`;
    const common = [
      "-y",
      "-i",
      input,
      "-t",
      String(MAX_SECONDS),
      "-vf",
      vf,
      "-loop",
      "0",
      "-q:v",
      "70",
      "-fs",
      String(MAX_BYTES),
    ];
    try {
      await runBinary(FFMPEG, [...common, "-c:v", "libwebp_anim", output]);
    } catch {
      await runBinary(FFMPEG, [...common, "-c:v", "libwebp", output]);
    }
    const result = fs.readFileSync(output);
    if (!result.length) throw new Error("ffmpeg no generó el sticker");
    return setWebpExif(result);
  });
}

async function hasAudio(buffer) {
  try {
    return await withTempDir(async (dir) => {
      const input = path.join(dir, "input.bin");
      fs.writeFileSync(input, buffer);
      const out = await runBinary(FFPROBE, [
        "-v",
        "error",
        "-select_streams",
        "a",
        "-show_entries",
        "stream=codec_type",
        "-of",
        "csv=p=0",
        input,
      ]);
      return out.toString().trim().length > 0;
    });
  } catch {
    return false;
  }
}

async function extractOpus(buffer) {
  return withTempDir(async (dir) => {
    const input = path.join(dir, "input.bin");
    const output = path.join(dir, "out.ogg");
    fs.writeFileSync(input, buffer);
    await runBinary(FFMPEG, [
      "-y",
      "-i",
      input,
      "-vn",
      "-c:a",
      "libopus",
      "-b:a",
      "48k",
      "-ac",
      "1",
      "-ar",
      "48000",
      "-t",
      String(MAX_SECONDS),
      output,
    ]);
    return fs.readFileSync(output);
  });
}

/**
 * Convierte una imagen, GIF o video (directo o citado) en sticker.
 * Si el video trae audio y el Baileys soporta sound stickers, lo envía con sonido.
 */
async function handleStickerCommand(sock, msg, getLastMedia) {
  const chatId = msg.key.remoteJid;
  const quoted = getQuotedTarget(msg);
  const direct = detectKind(msg.message);
  const cached = typeof getLastMedia === "function" ? getLastMedia() : null;
  const target = direct
    ? msg
    : quoted && detectKind(quoted.message)
      ? quoted
      : cached && detectKind(cached.message)
        ? cached
        : null;
  const detected = target ? detectKind(target.message) : null;

  if (!target || !detected) {
    await sock.sendMessage(
      chatId,
      {
        text:
          "🎨 Responde a una *imagen, GIF o video* con */s* (o */sticker*) para crear un sticker.",
      },
      { quoted: msg }
    );
    return;
  }

  try {
    if (!downloadMediaMessage) throw new Error("Baileys no inicializado");
    const buffer = await downloadMediaMessage(target, "buffer", {});
    let sticker;
    if (detected.kind === "image") sticker = await imageToSticker(buffer);
    else if (detected.kind === "gif") sticker = await gifToSticker(buffer);
    else sticker = await animatedToSticker(buffer);

    if (detected.kind !== "image" && typeof sock.sendSoundSticker === "function") {
      if (await hasAudio(buffer)) {
        const audio = await extractOpus(buffer);
        await sock.sendSoundSticker(
          chatId,
          {
            sticker,
            audio,
            mimetype: "audio/ogg; codecs=opus",
            seconds: MAX_SECONDS,
          },
          { quoted: msg }
        );
        return;
      }
    }

    await sock.sendMessage(chatId, { sticker }, { quoted: msg });
  } catch (err) {
    console.error("[Stickers] Error creando sticker:", err.message);
    const hint =
      err.message.includes("ffmpeg") || err.message.includes("No encontré")
        ? "\n\n⚠️ El servidor no tiene *ffmpeg* para animar GIF/video."
        : "";
    await sock.sendMessage(
      chatId,
      { text: `❌ No pude convertir ese archivo en sticker.${hint}` },
      { quoted: msg }
    );
  }
}

/**
 * Envía el sticker como paquete "BoTillero" (nombre + creador visibles).
 */
async function handleStickerPackCommand(sock, msg, getLastMedia) {
  const chatId = msg.key.remoteJid;
  const quoted = getQuotedTarget(msg);
  const direct = detectKind(msg.message);
  const cached = typeof getLastMedia === "function" ? getLastMedia() : null;
  const target = direct
    ? msg
    : quoted && detectKind(quoted.message)
      ? quoted
      : cached && detectKind(cached.message)
        ? cached
        : null;
  const detected = target ? detectKind(target.message) : null;

  if (!target || !detected) {
    await sock.sendMessage(
      chatId,
      {
        text:
          "📦 Responde a una *imagen, GIF o video* con */pack* para armar el paquete de stickers *BoTillero*.",
      },
      { quoted: msg }
    );
    return;
  }

  try {
    if (!downloadMediaMessage) throw new Error("Baileys no inicializado");
    const buffer = await downloadMediaMessage(target, "buffer", {});
    let sticker;
    if (detected.kind === "image") sticker = await imageToSticker(buffer);
    else if (detected.kind === "gif") sticker = await gifToSticker(buffer);
    else sticker = await animatedToSticker(buffer);

    await sock.sendMessage(
      chatId,
      {
        stickers: [{ data: sticker }],
        cover: sticker,
        name: "BoTillero",
        publisher: "BoTillero",
        description: "Stickers de BoTillero 🤖",
      },
      { quoted: msg }
    );
  } catch (err) {
    console.error("[Stickers] Error creando paquete:", err.message);
    await sock.sendMessage(
      chatId,
      { text: "❌ No pude crear el paquete de stickers." },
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
    if (!downloadMediaMessage) throw new Error("Baileys no inicializado");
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

module.exports = {
  BOTILLERO_STICKER_META,
  detectKind,
  extractOpus,
  gifToSticker,
  handleStickerCommand,
  handleStickerPackCommand,
  handleToImgCommand,
  hasAudio,
  imageToSticker,
  initMediaStickers,
  setWebpExif,
};
