"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { generateMessageFromData } = require("../src/utils/secService");

test("!sec genera reporte nacional por regiones", () => {
    const report = generateMessageFromData([
        { NOMBRE_REGION: "Metropolitana", NOMBRE_COMUNA: "Santiago", CLIENTES_AFECTADOS: 1200 },
        { NOMBRE_REGION: "Valparaíso", NOMBRE_COMUNA: "Viña del Mar", CLIENTES_AFECTADOS: 300 }
    ]);

    assert.match(report, /Total Nacional:\s*\*1\.500\* afectados/);
    assert.match(report, /Metropolitana/);
    assert.match(report, /Valparaíso/);
});

test("!secrm filtra comunas de la Región Metropolitana", () => {
    const report = generateMessageFromData([
        { NOMBRE_REGION: "Metropolitana", NOMBRE_COMUNA: "Santiago", CLIENTES_AFECTADOS: 1200 },
        { NOMBRE_REGION: "Metropolitana", NOMBRE_COMUNA: "Puente Alto", CLIENTES_AFECTADOS: 800 },
        { NOMBRE_REGION: "Valparaíso", NOMBRE_COMUNA: "Viña del Mar", CLIENTES_AFECTADOS: 300 }
    ], "Metropolitana");

    assert.match(report, /Detalle para la Región Metropolitana/);
    assert.match(report, /Santiago/);
    assert.match(report, /Puente Alto/);
    assert.doesNotMatch(report, /Viña del Mar/);
});
