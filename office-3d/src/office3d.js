import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const STATUS_COLORS = {
  idle: 0x3b82f6,
  working: 0x10b981,
  waiting_approval: 0xf59e0b,
  error: 0xef4444,
};

const AGENT_POSITIONS = {
  director: [-4.5, 0, -4.0],
  dev: [4.5, 0, -4.0],
  monitor: [-4.5, 0, 0.2],
  projects: [4.5, 0, 0.2],
  automation: [-4.5, 0, 4.2],
  supervisor: [4.5, 0, 4.2],
};

const canvas = document.getElementById("office-canvas");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;

const scene = new THREE.Scene();

const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
camera.position.set(13, 12, 13);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.target.set(0, 0.5, 0);
controls.maxPolarAngle = Math.PI / 2.2;

// Iluminación
scene.add(new THREE.AmbientLight(0xdbeafe, 0.65));
const dirLight = new THREE.DirectionalLight(0xffffff, 1.1);
dirLight.position.set(10, 18, 10);
dirLight.castShadow = true;
scene.add(dirLight);

// Piso de la oficina
const floor = new THREE.Mesh(
  new THREE.BoxGeometry(15, 0.3, 13),
  new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.85 })
);
floor.position.y = -0.15;
floor.receiveShadow = true;
scene.add(floor);

const grid = new THREE.GridHelper(14, 14, 0x334155, 0x263248);
grid.position.y = 0.01;
scene.add(grid);

// Mesa de reuniones central
const meetingTable = new THREE.Mesh(
  new THREE.CylinderGeometry(1.5, 1.5, 0.12, 24),
  new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.5 })
);
meetingTable.position.set(0, 0.72, 0);
meetingTable.castShadow = true;
scene.add(meetingTable);

const tableLeg = new THREE.Mesh(
  new THREE.CylinderGeometry(0.2, 0.35, 0.7, 12),
  new THREE.MeshStandardMaterial({ color: 0x334155 })
);
tableLeg.position.set(0, 0.35, 0);
scene.add(tableLeg);

// Construcción de escritorios y avatares de agentes
const agentMeshes = new Map();
const clickableMeshes = [];

function createAgentStation(agentId, [x, y, z]) {
  const group = new THREE.Group();
  group.position.set(x, y, z);

  // Escritorio
  const desk = new THREE.Mesh(
    new THREE.BoxGeometry(2.2, 0.12, 1.1),
    new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.6 })
  );
  desk.position.set(0, 0.7, 0);
  desk.castShadow = true;
  group.add(desk);

  // Monitor
  const screenMat = new THREE.MeshStandardMaterial({
    color: 0x0f172a,
    emissive: STATUS_COLORS.idle,
    emissiveIntensity: 0.35,
  });
  const monitor = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.55, 0.06), screenMat);
  monitor.position.set(0, 1.08, -0.25);
  group.add(monitor);

  // Avatar del agente
  const bodyMat = new THREE.MeshStandardMaterial({ color: STATUS_COLORS.idle, roughness: 0.4 });
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.32, 0.75, 16), bodyMat);
  body.position.set(0, 0.52, 0.75);
  body.castShadow = true;
  body.userData = { agentId };
  group.add(body);
  clickableMeshes.push(body);

  const head = new THREE.Mesh(
    new THREE.SphereGeometry(0.22, 16, 16),
    new THREE.MeshStandardMaterial({ color: 0xf1f5f9, roughness: 0.5 })
  );
  head.position.set(0, 1.08, 0.75);
  head.castShadow = true;
  head.userData = { agentId };
  group.add(head);
  clickableMeshes.push(head);

  // Indicador flotante sobre el agente
  const beaconMat = new THREE.MeshBasicMaterial({ color: STATUS_COLORS.idle });
  const beacon = new THREE.Mesh(new THREE.OctahedronGeometry(0.14), beaconMat);
  beacon.position.set(0, 1.65, 0.75);
  group.add(beacon);

  scene.add(group);
  agentMeshes.set(agentId, { body, head, beacon, beaconMat, bodyMat, screenMat, data: null });
}

for (const [agentId, pos] of Object.entries(AGENT_POSITIONS)) {
  createAgentStation(agentId, pos);
}

// Resize
function resize() {
  const wrap = document.getElementById("viewport-wrap");
  const w = wrap.clientWidth;
  const h = wrap.clientHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener("resize", resize);
resize();

// Raycasting para seleccionar un agente en 3D
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
const tooltip = document.getElementById("agent-tooltip");

canvas.addEventListener("click", (ev) => {
  const rect = canvas.getBoundingClientRect();
  pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(clickableMeshes);
  if (!hits.length) {
    tooltip.classList.add("hidden");
    return;
  }
  const agentId = hits[0].object.userData.agentId;
  const entry = agentMeshes.get(agentId);
  if (!entry?.data) return;
  tooltip.innerHTML = `<strong>${entry.data.display_name}</strong><br>Estado: <code>${entry.data.status}</code><br>${entry.data.current_task || "Sin tarea"}`;
  tooltip.classList.remove("hidden");
});

// Animación en vivo según el estado real
const clock = new THREE.Clock();
function animate() {
  requestAnimationFrame(animate);
  const t = clock.getElapsedTime();

  for (const [agentId, entry] of agentMeshes.entries()) {
    const status = entry.data?.status || "idle";
    entry.beacon.rotation.y = t * (status === "working" ? 3.2 : 1.0);
    if (status === "working") {
      entry.beacon.position.y = 1.65 + Math.sin(t * 5) * 0.1;
      entry.head.position.y = 1.08 + Math.sin(t * 6) * 0.03;
    } else if (status === "error") {
      entry.beacon.position.y = 1.7 + Math.abs(Math.sin(t * 7)) * 0.15;
    } else {
      entry.beacon.position.y = 1.65 + Math.sin(t * 2 + agentId.length) * 0.04;
      entry.head.position.y = 1.08;
    }
  }

  controls.update();
  renderer.render(scene, camera);
}
animate();

// --- Conexión con la API real de FastAPI ---
const tokenInput = document.getElementById("token-input");
const connDot = document.getElementById("conn-dot");
tokenInput.value = localStorage.getItem("botillero_token") || "";

function getToken() {
  return tokenInput.value.trim();
}

async function apiFetch(path, options = {}) {
  const token = getToken();
  if (!token) throw new Error("Ingresa el token interno");
  const resp = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-Botillero-Token": token,
      ...(options.headers || {}),
    },
  });
  const body = await resp.json();
  if (!resp.ok || !body.ok) {
    throw new Error(body.error || `HTTP ${resp.status}`);
  }
  return body.data;
}

function renderDashboard(officeData, incidents) {
  document.getElementById("kpi-active").textContent = officeData.summary.active_agents;
  document.getElementById("kpi-pending").textContent = officeData.summary.pending_tickets;
  document.getElementById("kpi-done").textContent = officeData.summary.completed_tickets;
  document.getElementById("kpi-errors").textContent = officeData.summary.open_incidents;

  const agentsList = document.getElementById("agents-list");
  agentsList.innerHTML = "";
  for (const agent of officeData.agents) {
    const meshEntry = agentMeshes.get(agent.agent_id);
    if (meshEntry) {
      meshEntry.data = agent;
      const color = STATUS_COLORS[agent.status] || STATUS_COLORS.idle;
      meshEntry.bodyMat.color.setHex(color);
      meshEntry.beaconMat.color.setHex(color);
      meshEntry.screenMat.emissive.setHex(color);
    }

    const li = document.createElement("li");
    li.innerHTML = `
      <div class="row-top">
        <strong>${agent.display_name}</strong>
        <span class="badge ${agent.status}">${agent.status}</span>
      </div>
      <div class="task-text">${agent.current_task || "Sin tarea asignada"}</div>
    `;
    agentsList.appendChild(li);
  }

  const incList = document.getElementById("incidents-list");
  incList.innerHTML = "";
  const openOnes = incidents.filter((i) => i.status === "open");
  if (!openOnes.length) {
    incList.innerHTML = "<li>✅ Sin incidentes abiertos</li>";
  } else {
    for (const inc of openOnes) {
      const li = document.createElement("li");
      li.innerHTML = `
        <div class="row-top">
          <strong>${inc.error_key} (x${inc.count})</strong>
          <button class="mini-btn" data-resolve="${inc.id}">Resolver</button>
        </div>
        <div class="task-text">${inc.message}</div>
      `;
      incList.appendChild(li);
    }
  }

  const eventsList = document.getElementById("events-list");
  eventsList.innerHTML = "";
  for (const ev of officeData.events.slice(0, 8)) {
    const li = document.createElement("li");
    const hour = new Date(ev.created_at).toLocaleTimeString();
    li.textContent = `[${hour}] ${ev.agent_id}: ${ev.summary}`;
    eventsList.appendChild(li);
  }
}

async function refreshAll() {
  if (!getToken()) {
    connDot.classList.remove("ok");
    return;
  }
  try {
    const [officeData, incidents] = await Promise.all([
      apiFetch("/api/v1/office/state"),
      apiFetch("/api/v1/monitor/incidents"),
    ]);
    connDot.classList.add("ok");
    renderDashboard(officeData, incidents);
  } catch (err) {
    connDot.classList.remove("ok");
  }
}

document.getElementById("save-token-btn").addEventListener("click", () => {
  localStorage.setItem("botillero_token", getToken());
  refreshAll();
});

document.getElementById("refresh-btn").addEventListener("click", refreshAll);

document.getElementById("run-backup-btn").addEventListener("click", async () => {
  await apiFetch("/api/v1/tasks/run/daily_backup", { method: "POST" });
  await refreshAll();
});

document.getElementById("incidents-list").addEventListener("click", async (ev) => {
  const id = ev.target?.dataset?.resolve;
  if (!id) return;
  await apiFetch(`/api/v1/office/incidents/${id}/resolve`, { method: "POST" });
  await refreshAll();
});

refreshAll();
setInterval(refreshAll, 4000);
