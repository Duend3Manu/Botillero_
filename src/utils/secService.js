// src/utils/secService.js
"use strict";

const axios = require('axios');

// Variables para caché (evita consultar a la SEC en cada mensaje)
let secDataCache = null;
let lastUpdate = 0;
const CACHE_TTL = 5 * 60 * 1000; // 5 minutos de caché

const HEADERS = {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
    'User-Agent': 'Mozilla/5.0 (compatible; Botillero/2.0)' // Identificarse para evitar bloqueos
};

// Función para obtener la fecha y hora del servidor de la SEC
async function getServerTime() {
    try {
        const response = await axios.post('https://apps.sec.cl/INTONLINEv1/ClientesAfectados/GetHoraServer', {}, {
            headers: HEADERS
        });
        const serverTime = response.data[0].FECHA;
        return parseDate(serverTime);
    } catch (error) {
        console.error('Error fetching server time from SEC:', error);
        return null;
    }
}

// Función para parsear la fecha que entrega la SEC
function parseDate(serverTime) {
    if (!serverTime) return null;
    let [date, time] = serverTime.split(' ');
    let [day, month, year] = date.split(/[-/]/);
    let [hour, minute] = time.split(':');
    return {
        anho: parseInt(year),
        mes: parseInt(month),
        dia: parseInt(day),
        hora: parseInt(hour),
        minuto: parseInt(minute)
    };
}

// Función para obtener los datos de clientes afectados
async function fetchData(timeData) {
    try {
        const { anho, mes, dia, hora } = timeData;
        const response = await axios.post('https://apps.sec.cl/INTONLINEv1/ClientesAfectados/GetPorFecha', {
            anho, mes, dia, hora
        }, {
            headers: HEADERS
        });
        return response.data;
    } catch (error) {
        console.error('Error fetching SEC data:', error);
        return null;
    }
}

// Función orquestadora con caché
async function getSecData() {
    // 1. Si tenemos datos recientes, los usamos
    if (secDataCache && (Date.now() - lastUpdate < CACHE_TTL)) {
        return secDataCache;
    }

    // 2. Si no, obtenemos hora y datos nuevos
    const timeData = await getServerTime();
    if (!timeData) return null;

    const data = await fetchData(timeData);
    if (data) {
        secDataCache = data;
        lastUpdate = Date.now();
    }
    return data;
}

function normalizeText(value) {
    return String(value || '')
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '')
        .toLowerCase()
        .trim();
}

function matchesRegion(regionName, regionFilter) {
    if (!regionFilter) return true;
    const normalizedName = normalizeText(regionName);
    const normalizedFilter = normalizeText(regionFilter);
    return normalizedName === normalizedFilter
        || normalizedName.includes(normalizedFilter)
        || normalizedFilter.includes(normalizedName);
}

// Función principal que construye el mensaje para WhatsApp
async function generateWhatsAppMessage(regionFilter = null, highImpactThreshold = 1000) {
    const data = await getSecData();
    
    if (!data) {
        // Si falla y tenemos caché antigua, podríamos usarla, pero por ahora retornamos error
        if (secDataCache) return generateMessageFromData(secDataCache, regionFilter, highImpactThreshold) + "\n\n_(⚠️ Datos no actualizados)_";
        return 'Error al obtener los datos de cortes de suministro de la SEC.';
    }

    return generateMessageFromData(data, regionFilter, highImpactThreshold);
}

function generateMessageFromData(data, regionFilter = null, highImpactThreshold = 1000) {
    if (!Array.isArray(data) || data.length === 0) {
        return '⚡ No hay datos de cortes disponibles en este momento.';
    }

    const regionData = {};
    let totalAffected = 0;
    const watermark = '*Enviado por BoTillero*\n\n';

    data.forEach(entry => {
        const regionName = entry.NOMBRE_REGION || entry.region || 'Región';
        const comunaName = entry.NOMBRE_COMUNA || entry.comuna || 'Sin comuna';
        const affected = Number(entry.CLIENTES_AFECTADOS ?? entry.afectados ?? 0);
        if (!Number.isFinite(affected)) return;
        totalAffected += affected;
        if (matchesRegion(regionName, regionFilter)) {
            if (!regionData[regionName]) {
                regionData[regionName] = { total_clients: 0, comunas: {} };
            }
            regionData[regionName].total_clients += affected;
            if (!regionData[regionName].comunas[comunaName]) {
                regionData[regionName].comunas[comunaName] = 0;
            }
            regionData[regionName].comunas[comunaName] += affected;
        }
    });

    const reportTime = new Date().toLocaleString('es-CL', { timeZone: 'America/Santiago' });
    let message = `${watermark}⚡🇨🇱 *CORTES DE ENERGÍA — REPORTE NACIONAL*\n👥 Clientes afectados: *${totalAffected.toLocaleString('es-CL')}*\n_${reportTime}_\n\n`;

    if (regionFilter && regionData[Object.keys(regionData)[0]]) {
        const regionName = Object.keys(regionData)[0];
        const regionalTotal = regionData[regionName].total_clients;
        const totalIcon = regionalTotal > highImpactThreshold ? '🚨' : '👥';
        message = `${watermark}⚡ *CORTES DE ENERGÍA — REGIÓN ${regionName.toUpperCase()}*\n${totalIcon} Total regional: *${regionalTotal.toLocaleString('es-CL')}* clientes afectados.\n\n🏘️ *Detalle por comuna:*\n`;
        const comunas = Object.entries(regionData[regionName].comunas).sort((a, b) => b[1] - a[1]);
        
        comunas.forEach(([comuna, clients]) => {
            const emoji = clients > highImpactThreshold ? '🚨' : '⚡';
            message += `${emoji} *${comuna}:* ${clients.toLocaleString('es-CL')} clientes afectados\n`;
        });

    } else if (!regionFilter) {
        const sortedRegions = Object.entries(regionData).sort((a, b) => b[1].total_clients - a[1].total_clients);
        message += "📍 *Detalle por región:*\n";
        sortedRegions.forEach(([region, details]) => {
            const emoji = details.total_clients > highImpactThreshold ? '🚨' : '⚡';
            message += `${emoji} *${region}:* ${details.total_clients.toLocaleString('es-CL')} clientes afectados\n`;
        });
    } else {
        return `ℹ️ No se encontraron cortes reportados para la región *${regionFilter}*.`;
    }
    
    return message.trim();
}

module.exports = {
    generateWhatsAppMessage,
    generateMessageFromData,
    getSecData
};