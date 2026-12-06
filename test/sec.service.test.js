"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { generateMessageFromData } = require("../src/utils/secService");

test("!sec genera reporte nacional por regiones", () => {
    const report = generateMessageFromData([
        { NOMBRE_REGION: "Metropolitana", NOMBRE_COMUNA: "Santiago", CLIENTES_AFECTADOS: 1200 },
        { NOMBRE_REGION: "Valparaíso", NOMBRE_COMUNA: "Viña del Mar", CLIENTES_AFECTADOS: 300 }
    ]);

    assert.match(report, /Clientes afectados:\s*\*1\.500\*/);
    assert.match(report, /🚨 \*Metropolitana:\* 1\.200 clientes afectados/);
    assert.match(report, /Valparaíso/);
});

test("!secrm filtra comunas de la Región Metropolitana", () => {
    const report = generateMessageFromData([
        { NOMBRE_REGION: "Metropolitana", NOMBRE_COMUNA: "Santiago", CLIENTES_AFECTADOS: 1200 },
        { NOMBRE_REGION: "Metropolitana", NOMBRE_COMUNA: "Puente Alto", CLIENTES_AFECTADOS: 800 },
        { NOMBRE_REGION: "Valparaíso", NOMBRE_COMUNA: "Viña del Mar", CLIENTES_AFECTADOS: 300 }
    ], "Metropolitana");

    assert.match(report, /CORTES DE ENERGÍA — REGIÓN METROPOLITANA/);
    assert.match(report, /🚨 \*Santiago:\* 1\.200 clientes afectados/);
    assert.match(report, /⚡ \*Puente Alto:\* 800 clientes afectados/);
    assert.doesNotMatch(report, /Viña del Mar/);
});
