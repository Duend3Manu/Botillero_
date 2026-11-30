"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const { digitsOf, isOwner } = require("../src/owner");

test("detects the owner by digits, ignoring the JID suffix", () => {
  const previous = process.env.OWNER_ID;
  process.env.OWNER_ID = "56912345678";
  try {
    assert.equal(digitsOf("56912345678@s.whatsapp.net"), "56912345678");
    assert.equal(isOwner("56912345678@s.whatsapp.net"), true);
    assert.equal(isOwner("56912345678"), true);
    assert.equal(isOwner("56999999999@s.whatsapp.net"), false);
  } finally {
    if (previous === undefined) delete process.env.OWNER_ID;
    else process.env.OWNER_ID = previous;
  }
});

test("without OWNER_ID nobody is the owner", () => {
  const previous = process.env.OWNER_ID;
  delete process.env.OWNER_ID;
  try {
    assert.equal(isOwner("56912345678@s.whatsapp.net"), false);
  } finally {
    if (previous !== undefined) process.env.OWNER_ID = previous;
  }
});
