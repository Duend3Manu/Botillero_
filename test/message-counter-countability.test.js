"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { isCountableMessage } = require("../src/services/message-counter.service");

test("ignora comandos y mensajes sin contenido conversacional", () => {
    assert.equal(isCountableMessage("!contador"), false);
    assert.equal(isCountableMessage("/ayuda"), false);
    assert.equal(isCountableMessage("a"), false);
    assert.equal(isCountableMessage("xy"), false);
    assert.equal(isCountableMessage("a\nb"), false);
    assert.equal(isCountableMessage("a\nb\nc"), false);
    assert.equal(isCountableMessage("   "), false);
});

test("cuenta frases y respuestas breves comunes", () => {
    assert.equal(isCountableMessage("Wena cabros"), true);
    assert.equal(isCountableMessage("sí"), true);
    assert.equal(isCountableMessage("ok"), true);
    assert.equal(isCountableMessage("no", "image"), true);
});
