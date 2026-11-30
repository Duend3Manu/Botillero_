"use strict";

/**
 * Carga Baileys. Intenta el fork @synacwave/baileys (sound stickers, ESM vía
 * import dinámico) y si falla cae al oficial @whiskeysockets/baileys.
 */

let cached = null;

function normalize(mod, isFork) {
  return {
    ...mod,
    default: mod.default || mod.makeWASocket,
    makeWASocket: mod.makeWASocket || mod.default,
    isFork,
    supportsSoundStickers: isFork,
  };
}

async function getBaileys() {
  if (cached) return cached;
  const useFork = process.env.BOTILLERO_USE_BAILEYS_FORK !== "false";
  if (useFork) {
    try {
      const mod = await import("@synacwave/baileys");
      cached = normalize(mod, true);
      console.log("[Bridge] Baileys fork (@synacwave) cargado: sound stickers disponibles.");
    } catch (err) {
      console.warn("[Bridge] No se pudo cargar @synacwave/baileys:", err.message);
    }
  }
  if (!cached) {
    cached = normalize(require("@whiskeysockets/baileys"), false);
    console.log("[Bridge] Usando Baileys oficial (sin sound stickers).");
  }
  return cached;
}

module.exports = { getBaileys };
