"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const {
  acknowledgeCommand,
  getExplicitCommand,
  isBotMention,
  reactToMessage,
  sendAudioReply,
} = require("../src/message-feedback");

const msg = {
  key: { remoteJid: "123@s.whatsapp.net", id: "message-id" },
};

test("parses slash commands with their original prefix", () => {
  assert.deepEqual(getExplicitCommand("/caballo"), { prefix: "/", name: "caballo" });
});

test("detects bot mentions without matching words that only contain bot", () => {
  assert.equal(isBotMention("oye BOT, estás ahí"), true);
  assert.equal(isBotMention("robot, estás ahí"), false);
  assert.equal(getExplicitCommand("hola bot"), null);
});

test("adds command feedback as a WhatsApp reaction and reply", async () => {
  const sent = [];
  const sock = { sendMessage: async (...args) => sent.push(args) };
  const command = getExplicitCommand("/caballo");

  await reactToMessage(sock, msg, "⏳");
  await acknowledgeCommand(sock, msg, command);

  assert.deepEqual(sent[0][1].react, { text: "⏳", key: msg.key });
  assert.match(sent[1][1].text, /voy al tiro con \*\/caballo\*/);
  assert.equal(sent[1][2].quoted, msg);
});

test("sends MP3 responses as regular audio, not push-to-talk voice notes", async () => {
  const sent = [];
  const sock = { sendMessage: async (...args) => sent.push(args) };

  await sendAudioReply(sock, msg, "/app/mp3/caballo.mp3");

  assert.equal(sent[0][1].audio.url, "/app/mp3/caballo.mp3");
  assert.equal(sent[0][1].mimetype, "audio/mpeg");
  assert.equal(sent[0][1].ptt, false);
  assert.equal(sent[0][2].quoted, msg);
});

test("sends each legacy audio variant through the shared media path", async () => {
  const sent = [];
  const sock = { sendMessage: async (...args) => sent.push(args) };

  for (const mediaPath of ["/app/mp3/Martes.mp3", "/app/mp3/Martes1.mp3"]) {
    await sendAudioReply(sock, msg, mediaPath);
  }

  assert.deepEqual(sent.map((entry) => entry[1].audio.url), [
    "/app/mp3/Martes.mp3",
    "/app/mp3/Martes1.mp3",
  ]);
});
