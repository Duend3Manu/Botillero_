"use strict";

const FLOOD_WINDOW_MS = 60 * 1000;
const FLOOD_COMMAND_LIMIT = 3;
const FAST_ACTIVITY_INTERVAL_MS = 1000;
const BLACKLIST_DURATION_MS = 30 * 60 * 1000;

const commandWindows = new Map();
const rapidActivityWindows = new Map();
const blacklist = new Map();

function removeExpiredEntries(now) {
  for (const [senderId, window] of commandWindows) {
    if (now - window.startedAt >= FLOOD_WINDOW_MS) {
      commandWindows.delete(senderId);
    }
  }
  for (const [senderId, window] of rapidActivityWindows) {
    if (now - window.lastActivityAt >= FAST_ACTIVITY_INTERVAL_MS) {
      rapidActivityWindows.delete(senderId);
    }
  }
  for (const [senderId, blockedUntil] of blacklist) {
    if (blockedUntil <= now) blacklist.delete(senderId);
  }
}

function isBlacklisted(senderId, now = Date.now()) {
  removeExpiredEntries(now);
  return blacklist.has(senderId);
}

function recordCommand(senderId, now = Date.now()) {
  if (!senderId) throw new Error("Se requiere el ID del remitente para controlar flood.");

  if (isBlacklisted(senderId, now)) {
    return { status: "blacklisted", blockedUntil: blacklist.get(senderId) };
  }

  let window = commandWindows.get(senderId);
  if (!window || now - window.startedAt >= FLOOD_WINDOW_MS) {
    window = { startedAt: now, count: 0, warned: false };
  }

  window.count += 1;
  if (window.warned) {
    const blockedUntil = now + BLACKLIST_DURATION_MS;
    blacklist.set(senderId, blockedUntil);
    commandWindows.delete(senderId);
    return { status: "blacklisted", blockedUntil };
  }

  commandWindows.set(senderId, window);
  if (window.count >= FLOOD_COMMAND_LIMIT) {
    window.warned = true;
    return { status: "warning" };
  }

  return { status: "allowed" };
}

function recordRapidActivity(senderId, now = Date.now()) {
  if (!senderId) throw new Error("Se requiere el ID del remitente para controlar flood.");

  if (isBlacklisted(senderId, now)) {
    return { status: "blacklisted", blockedUntil: blacklist.get(senderId) };
  }

  const previous = rapidActivityWindows.get(senderId);
  if (!previous || now - previous.lastActivityAt >= FAST_ACTIVITY_INTERVAL_MS) {
    rapidActivityWindows.set(senderId, { lastActivityAt: now, warned: false });
    return { status: "allowed" };
  }

  if (previous.warned) {
    const blockedUntil = now + BLACKLIST_DURATION_MS;
    blacklist.set(senderId, blockedUntil);
    rapidActivityWindows.delete(senderId);
    commandWindows.delete(senderId);
    return { status: "blacklisted", blockedUntil };
  }

  rapidActivityWindows.set(senderId, { lastActivityAt: now, warned: true });
  return { status: "warning" };
}

function resetBlacklist(senderId) {
  if (senderId) {
    blacklist.delete(senderId);
    commandWindows.delete(senderId);
    rapidActivityWindows.delete(senderId);
    return 1;
  }
  const removed = blacklist.size;
  blacklist.clear();
  commandWindows.clear();
  rapidActivityWindows.clear();
  return removed;
}

module.exports = {
  BLACKLIST_DURATION_MS,
  FAST_ACTIVITY_INTERVAL_MS,
  FLOOD_COMMAND_LIMIT,
  FLOOD_WINDOW_MS,
  isBlacklisted,
  recordCommand,
  recordRapidActivity,
  resetBlacklist,
};
