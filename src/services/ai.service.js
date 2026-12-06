"use strict";

const { GoogleGenerativeAI } = require("@google/generative-ai");
const config = require("../config");
const rateLimiter = require("./rate-limiter.service");
const taskQueue = require("./task-queue.service");

const MODEL = process.env.GEMINI_MODEL || "gemini-2.5-flash";

function getModel() {
  const apiKey = process.env.GEMINI_API_KEY || config.geminiApiKey;
  if (!apiKey) {
    throw new Error("API Key de Gemini no configurada");
  }
  return new GoogleGenerativeAI(apiKey).getGenerativeModel({ model: MODEL });
}

async function generate(prompt) {
  const permission = rateLimiter.tryAcquire();
  if (!permission.success) {
    return rateLimiter.getCooldownMessage(permission.timeLeft);
  }
  return taskQueue.enqueue(async () => {
    const result = await getModel().generateContent(prompt);
    return result.response.text().trim();
  }, "gemini");
}

async function getLocalAIResponse(prompt) {
  return generate(`Responde en español de forma útil y concisa. ${prompt}`);
}

async function generateConversationSummary(messages) {
  const transcript = messages
    .slice(-100)
    .map(({ pushname, userId, body }) => {
      const mention = /^\d+$/.test(String(userId || "")) ? ` @${userId}` : "";
      return `${pushname || "Usuario"}${mention}: ${body}`;
    })
    .join("\n");
  return generate(`Resume esta conversación de un grupo chileno de WhatsApp. Escribe como un chileno natural y buena onda: puedes usar expresiones como "wena cabros", "po", "la media..." o "carrete" cuando calcen, sin forzar modismos en cada frase. Dale un tono cercano y divertido, como el resumen de un amigo del grupo, y recoge las anécdotas y tallas importantes. Puedes incluir tallas livianas y con cariño, siempre basadas en lo que efectivamente contaron.

Al nombrar a alguien, usa su etiqueta de WhatsApp exacta en formato @número, tal como aparece en la conversación; no reemplaces esa etiqueta por su apodo. No inventes hechos, nombres ni etiquetas. Resume solo lo que se dijo, sin agregar detalles ni humillar a nadie. Sé conciso y redacta en uno o pocos párrafos.

Conversación:
${transcript}`);
}

module.exports = { getLocalAIResponse, generateConversationSummary };
