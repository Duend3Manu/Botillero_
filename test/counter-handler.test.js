"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const messageCounter = require("../src/services/message-counter.service");
const { handleContador } = require("../src/handlers/counter.handler");

test("limita !contador a una ejecución cada cinco minutos por grupo", async () => {
    const originalGetCounters = messageCounter.getCounters;
    messageCounter.getCounters = () => [{
        userId: "56912345678@c.us",
        count: 1
    }];

    const groupId = `cooldown-test-${Date.now()}@g.us`;
    const replies = [];
    const createMessage = () => ({
        from: groupId,
        react: async () => {},
        reply: async (...args) => replies.push(args)
    });

    try {
        assert.equal(await handleContador(null, createMessage()), null);
        const cooldownReply = await handleContador(null, createMessage());

        assert.match(cooldownReply, /cada 5 minutos/);
        assert.equal(replies.length, 1);
    } finally {
        messageCounter.getCounters = originalGetCounters;
    }
});
