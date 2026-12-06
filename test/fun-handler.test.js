"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const Module = require("node:module");
const path = require("node:path");

const originalLoad = Module._load;
Module._load = function (request, parent, isMain) {
    if (
        request === "../utils/securityService" &&
        parent?.filename.endsWith(path.join("src", "handlers", "fun.handler.js"))
    ) {
        return {};
    }
    return originalLoad.call(this, request, parent, isMain);
};
const { handleAudioList, handleOnce } = require("../src/handlers/fun.handler");
Module._load = originalLoad;

test("handleAudioList muestra los comandos ordenados, uno por línea", () => {
    const listing = handleAudioList();
    const commands = listing
        .split("\n")
        .slice(2)
        .map(line => line.match(/`!([^`]+)`/)[1]);

    assert.ok(commands.length > 0);
    assert.deepEqual(commands, [...commands].sort());
    assert.ok(listing.split("\n").slice(2).every(line => (line.match(/`!/g) || []).length === 1));
});

test("handleOnce responde solo con la frase esperada", async () => {
    let response;
    await handleOnce(null, {
        reply: async text => {
            response = text;
        }
    });

    assert.equal(response, "Chupalo entonces! 😄");
});
