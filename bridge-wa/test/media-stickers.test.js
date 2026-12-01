"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const sharp = require("sharp");
const { detectKind, imageToSticker } = require("../src/media-stickers");

test("detects image, video and gif messages", () => {
  assert.equal(detectKind({ imageMessage: {} }).kind, "image");
  assert.equal(detectKind({ videoMessage: {} }).kind, "video");
  assert.equal(detectKind({ documentMessage: { mimetype: "image/gif" } }).kind, "gif");
  assert.equal(detectKind({}), null);
});

test("converts an image into a 512x512 webp sticker", async () => {
  const png = await sharp({
    create: {
      width: 100,
      height: 100,
      channels: 4,
      background: { r: 1, g: 2, b: 3, alpha: 1 },
    },
  })
    .png()
    .toBuffer();

  const webp = await imageToSticker(png);
  const meta = await sharp(webp).metadata();
  assert.equal(meta.format, "webp");
  assert.equal(meta.width, 512);
});

test("injects the BoTillero pack watermark into stickers", async () => {
  const png = await sharp({
    create: {
      width: 64,
      height: 64,
      channels: 4,
      background: { r: 1, g: 2, b: 3, alpha: 1 },
    },
  })
    .png()
    .toBuffer();

  const webp = await imageToSticker(png);
  const text = webp.toString("latin1");
  assert.equal(webp.slice(0, 4).toString(), "RIFF");
  assert.ok(text.includes("sticker-pack-name"));
  assert.ok(text.includes("sticker-pack-publisher"));
  assert.ok(text.includes("BoTillero"));
});
