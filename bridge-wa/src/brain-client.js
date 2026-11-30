"use strict";

const DEFAULT_BRAIN_URL = process.env.BOTILLERO_BRAIN_URL || "http://127.0.0.1:8000";
const INTERNAL_TOKEN = process.env.BOTILLERO_INTERNAL_TOKEN || "dev-change-me";
const TIMEOUT_MS = Number(process.env.BRAIN_TIMEOUT_MS || 60000);

/**
 * Envía un evento de WhatsApp al cerebro central (FastAPI).
 * @param {object} payload - Datos normalizados del evento.
 * @returns {Promise<object|null>} Respuesta JSON del cerebro o null si falla.
 */
async function sendEventToBrain(payload) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);

  try {
    const response = await fetch(`${DEFAULT_BRAIN_URL}/api/v1/whatsapp/events`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Botillero-Token": INTERNAL_TOKEN,
      },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });

    if (!response.ok) {
      console.error(`[Bridge->Brain] HTTP ${response.status}`);
      return null;
    }

    return await response.json();
  } catch (err) {
    console.error(`[Bridge->Brain] Error comunicando con FastAPI: ${err.message}`);
    return null;
  } finally {
    clearTimeout(timer);
  }
}

module.exports = { sendEventToBrain };
