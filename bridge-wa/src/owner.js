"use strict";

/** Utilidades para reconocer al dueño del bot (nunca entra en blacklist). */

function digitsOf(value) {
  return String(value || "").split("@")[0].replace(/\D/g, "");
}

function isOwner(senderId) {
  const owner = digitsOf(process.env.OWNER_ID || process.env.BOTILLERO_OWNER_ID || "");
  return Boolean(owner) && digitsOf(senderId) === owner;
}

module.exports = { digitsOf, isOwner };
