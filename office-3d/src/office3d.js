import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const STATUS_COLORS = {
  idle: 0x3b82f6,
  working: 0x10b981,
  waiting_approval: 0xf59e0b,
  error: 0xef4444,
};

// Orden y estilo de los agentes (BoTillero es el Director General)
const AGENTS = [
  { id: "director", name: "BoTillero", role: "Director General", color: 0xf59e0b, pos: [0, 0, -4.6], director: true },
  { id: "dev", name: "Agente Desarrollador", role: "Dev", color: 0x10b981, pos: [4.8, 0, -3.8] },
  { id: "monitor", name: "Agente de Monitoreo", role: "Monitor", color: 0x06b6d4, pos: [4.8, 0, 0] },
  { id: "projects", name: "Agente de Proyectos", role: "Projects", color: 0x8b5cf6, pos: [4.8, 0, 3.8] },
  { id: "automation", name: "Agente de Automatización", role: "Automation", color: 0xec4899, pos: [-4.8, 0, 3.8] },
  { id: "supervisor", name: "Agente Supervisor", role: "Supervisor", color: 0xef4444, pos: [-4.8, 0, 0] },
];

const CHATTER = {
  director: ["¿Todo en orden?", "Revisando el tablero...", "Buen trabajo equipo.", "Apunten eso.", "¿Y mi café?"],
  dev: ["Compilando...", "Ese bug no era mío 😅", "git push --force 😈", "Probando scripts...", "¿Vieron el log?"],
  monitor: ["Vigilando servicios...", "Todo verde ✅", "Ping... pong.", "Sin incidentes.", "Revisando alertas..."],
  projects: ["Tablero al día.", "Ajustando el plan.", "¿Prioridad alta?", "Enfocando tareas..."],
  automation: ["Esperando a n8n...", "Workflow listo.", "Cron a las 03:00.", "Disparando tareas..."],
  supervisor: ["Revisando reportes.", "Hmm, interesante.", "Aprobado ✅", "Falta revisar esto."],
};

const viewportWrap = document.getElementById("viewport-wrap");
const canvas = document.getElementById("office-canvas");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;

const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0x0b101c, 18, 34);

const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
camera.position.set(13, 13, 14);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.target.set(0, 0.6, 0);
controls.maxPolarAngle = Math.PI / 2.2;
controls.minDistance = 8;
controls.maxDistance = 30;

// Iluminación
scene.add(new THREE.AmbientLight(0xdbeafe, 0.6));
const dirLight = new THREE.DirectionalLight(0xffffff, 1.15);
dirLight.position.set(10, 18, 10);
dirLight.castShadow = true;
dirLight.shadow.mapSize.set(1024, 1024);
scene.add(dirLight);
const rimLight = new THREE.PointLight(0x38bdf8, 0.6, 30);
rimLight.position.set(-8, 6, -8);
scene.add(rimLight);

// Piso
const floor = new THREE.Mesh(
  new THREE.BoxGeometry(17, 0.3, 15),
  new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.85 })
);
floor.position.y = -0.15;
floor.receiveShadow = true;
scene.add(floor);

const grid = new THREE.GridHelper(16, 16, 0x334155, 0x263248);
grid.position.y = 0.01;
scene.add(grid);

// Mesa central
const meetingTable = new THREE.Mesh(
  new THREE.CylinderGeometry(1.6, 1.6, 0.14, 32),
  new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.5 })
);
meetingTable.position.set(0, 0.74, 0);
meetingTable.castShadow = true;
scene.add(meetingTable);

const tableLeg = new THREE.Mesh(
  new THREE.CylinderGeometry(0.22, 0.4, 0.72, 12),
  new THREE.MeshStandardMaterial({ color: 0x334155 })
);
tableLeg.position.set(0, 0.36, 0);
scene.add(tableLeg);

// Escritorios alrededor de la mesa
function buildDesk([x, z]) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const top = new THREE.Mesh(
    new THREE.BoxGeometry(1.7, 0.1, 0.9),
    new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.6 })
  );
  top.position.y = 0.72;
  top.castShadow = true;
  g.add(top);
  const legMat = new THREE.MeshStandardMaterial({ color: 0x1e293b });
  for (const dx of [-0.7, 0.7]) {
    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.72, 0.1), legMat);
    leg.position.set(dx, 0.36, 0);
    g.add(leg);
  }
  const screen = new THREE.Mesh(
    new THREE.BoxGeometry(0.7, 0.42, 0.05),
    new THREE.MeshStandardMaterial({ color: 0x0f172a, emissive: STATUS_COLORS.idle, emissiveIntensity: 0.25 })
  );
  screen.position.set(0, 0.98, -0.28);
  g.add(screen);
  scene.add(g);
}

for (const cfg of AGENTS) {
  if (!cfg.director) buildDesk([cfg.pos[0], cfg.pos[2]]);
}

// --- Ambientación ---
function buildRug(x, z) {
  const rug = new THREE.Mesh(
    new THREE.CircleGeometry(2.4, 40),
    new THREE.MeshStandardMaterial({ color: 0x1e3a5f, roughness: 0.95 })
  );
  rug.rotation.x = -Math.PI / 2;
  rug.position.set(x, 0.02, z);
  rug.receiveShadow = true;
  scene.add(rug);
}

function buildPlant(x, z) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const pot = new THREE.Mesh(
    new THREE.CylinderGeometry(0.18, 0.14, 0.3, 10),
    new THREE.MeshStandardMaterial({ color: 0x9a3412, roughness: 0.8 })
  );
  pot.position.y = 0.15;
  pot.castShadow = true;
  g.add(pot);
  const leafMat = new THREE.MeshStandardMaterial({ color: 0x16a34a, roughness: 0.7 });
  for (let i = 0; i < 5; i++) {
    const leaf = new THREE.Mesh(new THREE.ConeGeometry(0.1, 0.5, 6), leafMat);
    const angle = (i / 5) * Math.PI * 2;
    leaf.position.set(Math.cos(angle) * 0.08, 0.55, Math.sin(angle) * 0.08);
    leaf.rotation.z = Math.cos(angle) * 0.4;
    leaf.rotation.x = Math.sin(angle) * 0.4;
    g.add(leaf);
  }
  scene.add(g);
}

function buildWaterCooler(x, z) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(0.4, 0.9, 0.4),
    new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.6 })
  );
  body.position.y = 0.45;
  body.castShadow = true;
  g.add(body);
  const jug = new THREE.Mesh(
    new THREE.CylinderGeometry(0.16, 0.16, 0.34, 12),
    new THREE.MeshStandardMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.6 })
  );
  jug.position.y = 1.05;
  g.add(jug);
  scene.add(g);
}

function buildShelf(x, z) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const wood = new THREE.MeshStandardMaterial({ color: 0x44403c, roughness: 0.8 });
  const bookColors = [0xef4444, 0x22c55e, 0x3b82f6];
  for (const y of [0.4, 0.9, 1.4]) {
    const board = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.06, 0.35), wood);
    board.position.y = y;
    board.castShadow = true;
    g.add(board);
    for (let i = 0; i < 3; i++) {
      const book = new THREE.Mesh(
        new THREE.BoxGeometry(0.1, 0.3, 0.24),
        new THREE.MeshStandardMaterial({ color: bookColors[i], roughness: 0.7 })
      );
      book.position.set(-0.4 + i * 0.14, y + 0.18, 0);
      g.add(book);
    }
  }
  scene.add(g);
}

buildRug(0, 0);
buildPlant(-7, -5.6);
buildPlant(7, -5.6);
buildPlant(-7, 5.6);
buildPlant(7, 5.6);
buildWaterCooler(-7, 2.6);
buildShelf(0, 6.0);

// --- Avatares robot-humanito ---
function buildAvatar(config) {
  const g = new THREE.Group();
  const bodyMat = new THREE.MeshStandardMaterial({
    color: config.color,
    roughness: 0.45,
    metalness: 0.18,
  });
  const darkMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.8 });
  const skinMat = new THREE.MeshStandardMaterial({ color: 0xf1f5f9, roughness: 0.6 });

  for (const dx of [-0.11, 0.11]) {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.085, 0.5, 8), darkMat);
    leg.position.set(dx, 0.25, 0);
    leg.castShadow = true;
    g.add(leg);
  }

  const torso = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.44, 0.24), bodyMat);
  torso.position.set(0, 0.72, 0);
  torso.castShadow = true;
  g.add(torso);

  for (const dx of [-0.24, 0.24]) {
    const arm = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.06, 0.4, 8), bodyMat);
    arm.position.set(dx, 0.72, 0);
    arm.rotation.z = dx < 0 ? 0.18 : -0.18;
    arm.castShadow = true;
    g.add(arm);
  }

  const head = new THREE.Mesh(new THREE.SphereGeometry(0.18, 16, 16), skinMat);
  head.position.set(0, 1.12, 0);
  head.castShadow = true;
  g.add(head);

  const eyeMat = new THREE.MeshBasicMaterial({ color: 0x0f172a });
  for (const dx of [-0.06, 0.06]) {
    const eye = new THREE.Mesh(new THREE.SphereGeometry(0.032, 8, 8), eyeMat);
    eye.position.set(dx, 1.14, 0.16);
    g.add(eye);
  }

  const antenna = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.22, 6), darkMat);
  antenna.position.set(0, 1.36, 0);
  g.add(antenna);

  const beaconMat = new THREE.MeshBasicMaterial({ color: STATUS_COLORS.idle });
  const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.055, 10, 10), beaconMat);
  beacon.position.set(0, 1.49, 0);
  g.add(beacon);

  if (config.director) {
    const crownMat = new THREE.MeshStandardMaterial({ color: 0xfbbf24, metalness: 0.7, roughness: 0.3 });
    const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.15, 0.11, 8, 1, true), crownMat);
    crown.position.set(0, 1.29, 0);
    g.add(crown);
    const tie = new THREE.Mesh(
      new THREE.BoxGeometry(0.06, 0.16, 0.02),
      new THREE.MeshStandardMaterial({ color: 0xdc2626 })
    );
    tie.position.set(0, 0.72, 0.13);
    g.add(tie);
    g.scale.setScalar(1.2);
  }

  g.userData = { beaconMat, bodyMat, agentId: config.id };
  return g;
}

// --- Rastro de cada agente ---
class Trail {
  constructor(color, max = 40) {
    this.max = max;
    this.positions = [];
    this.geometry = new THREE.BufferGeometry();
    this.geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(max * 3), 3));
    this.geometry.setDrawRange(0, 0);
    this.line = new THREE.Line(
      this.geometry,
      new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.45 })
    );
    scene.add(this.line);
  }

  push(pos) {
    this.positions.push(new THREE.Vector3(pos.x, 0.06, pos.z));
    if (this.positions.length > this.max) this.positions.shift();
    const arr = this.geometry.attributes.position.array;
    for (let i = 0; i < this.positions.length; i++) {
      arr[i * 3] = this.positions[i].x;
      arr[i * 3 + 1] = this.positions[i].y;
      arr[i * 3 + 2] = this.positions[i].z;
    }
    this.geometry.attributes.position.needsUpdate = true;
    this.geometry.setDrawRange(0, this.positions.length);
  }
}

// --- Estado por agente ---
const agents = new Map();
for (const cfg of AGENTS) {
  const group = buildAvatar(cfg);
  group.position.set(cfg.pos[0], 0, cfg.pos[2]);
  scene.add(group);

  const bubble = document.createElement("div");
  bubble.className = "speech-bubble";
  bubble.style.opacity = "0";
  viewportWrap.appendChild(bubble);

  agents.set(cfg.id, {
    cfg,
    group,
    bubble,
    data: null,
    state: "idle",
    idleUntil: performance.now() / 1000 + Math.random() * 2,
    target: new THREE.Vector3(cfg.pos[0], 0, cfg.pos[2]),
    trail: new Trail(cfg.color),
    lastTrailAt: 0,
    lastPos: group.position.clone(),
    message: "",
    nextChatAt: performance.now() / 1000 + 1.5 + Math.random() * 4,
    statusColor: STATUS_COLORS.idle,
  });
}

// --- Mascotas de la oficina ---
function buildDog() {
  const g = new THREE.Group();
  const fur = new THREE.MeshStandardMaterial({ color: 0xb45309, roughness: 0.8 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x1f2937, roughness: 0.8 });
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.26, 0.22), fur);
  body.position.y = 0.36;
  body.castShadow = true;
  g.add(body);
  const head = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.22, 0.2), fur);
  head.position.set(0, 0.48, 0.2);
  head.castShadow = true;
  g.add(head);
  const snout = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.1, 0.12), dark);
  snout.position.set(0, 0.44, 0.33);
  g.add(snout);
  for (const dx of [-0.07, 0.07]) {
    const ear = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.12, 6), fur);
    ear.position.set(dx, 0.6, 0.18);
    g.add(ear);
  }
  for (const dx of [-0.14, 0.14]) {
    for (const dz of [-0.08, 0.08]) {
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.24, 6), dark);
      leg.position.set(dx, 0.12, dz);
      g.add(leg);
    }
  }
  const tail = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.02, 0.2, 6), fur);
  tail.position.set(0, 0.46, -0.2);
  tail.rotation.x = 0.6;
  g.add(tail);
  return g;
}

function buildCat() {
  const g = new THREE.Group();
  const fur = new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.85 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.8 });
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.2, 0.18), fur);
  body.position.y = 0.28;
  body.castShadow = true;
  g.add(body);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.12, 12, 12), fur);
  head.position.set(0, 0.4, 0.15);
  head.castShadow = true;
  g.add(head);
  for (const dx of [-0.06, 0.06]) {
    const ear = new THREE.Mesh(new THREE.ConeGeometry(0.05, 0.1, 5), fur);
    ear.position.set(dx, 0.5, 0.13);
    g.add(ear);
  }
  const eyeMat = new THREE.MeshBasicMaterial({ color: 0xfacc15 });
  for (const dx of [-0.04, 0.04]) {
    const eye = new THREE.Mesh(new THREE.SphereGeometry(0.02, 6, 6), eyeMat);
    eye.position.set(dx, 0.42, 0.25);
    g.add(eye);
  }
  for (const dx of [-0.1, 0.1]) {
    for (const dz of [-0.06, 0.06]) {
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.16, 6), dark);
      leg.position.set(dx, 0.08, dz);
      g.add(leg);
    }
  }
  const tail = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.015, 0.26, 6), fur);
  tail.position.set(0, 0.36, -0.15);
  tail.rotation.x = -0.4;
  g.add(tail);
  return g;
}

const PET_CONFIGS = [
  { id: "dog", color: 0xb45309, pos: [-2.4, 0, -2.2], radius: 2.6, speed: 0.9, build: buildDog },
  { id: "cat", color: 0x94a3b8, pos: [2.6, 0, 2.4], radius: 2.6, speed: 1.0, build: buildCat },
];

const pets = [];
for (const cfg of PET_CONFIGS) {
  const group = cfg.build();
  group.position.set(cfg.pos[0], 0, cfg.pos[2]);
  scene.add(group);
  pets.push({
    cfg,
    group,
    state: "idle",
    idleUntil: performance.now() / 1000 + Math.random() * 2,
    target: new THREE.Vector3(cfg.pos[0], 0, cfg.pos[2]),
    trail: new Trail(cfg.color),
    lastTrailAt: 0,
    lastPos: group.position.clone(),
  });
}

// --- Animación ---
const clock = new THREE.Clock();

function pickTarget(a) {
  const [x, , z] = a.cfg.pos;
  const radius = a.cfg.director ? 1.0 : 1.7;
  a.target.set(
    x + (Math.random() * 2 - 1) * radius,
    0,
    z + (Math.random() * 2 - 1) * radius
  );
}

function updateAgents(dt, now) {
  for (const a of agents.values()) {
    const g = a.group;

    if (a.state === "idle") {
      if (now > a.idleUntil) {
        pickTarget(a);
        a.state = "walk";
      }
    } else {
      const dist = g.position.distanceTo(a.target);
      if (dist < 0.1) {
        a.state = "idle";
        a.idleUntil = now + 700 + Math.random() * 2000;
      } else {
        const dir = a.target.clone().sub(g.position).normalize();
        g.position.addScaledVector(dir, dt * 1.1);
        g.rotation.y = Math.atan2(dir.x, dir.z);
        // paso animado
        g.position.y = Math.abs(Math.sin(now * 9)) * 0.04;
      }
    }

    g.position.x = THREE.MathUtils.clamp(g.position.x, -7.2, 7.2);
    g.position.z = THREE.MathUtils.clamp(g.position.z, -6.4, 6.4);

    // rastro
    if (now - a.lastTrailAt > 0.16 && g.position.distanceTo(a.lastPos) > 0.02) {
      a.trail.push(g.position);
      a.lastTrailAt = now;
      a.lastPos.copy(g.position);
    }

    g.userData.beaconMat.color.setHex(a.statusColor);
    a.bubble.dataset.status = a.data?.status || "idle";
  }
}

function updatePets(dt, now) {
  for (const p of pets) {
    const g = p.group;

    if (p.state === "idle") {
      if (now > p.idleUntil) {
        const [x, , z] = p.cfg.pos;
        p.target.set(
          x + (Math.random() * 2 - 1) * p.cfg.radius,
          0,
          z + (Math.random() * 2 - 1) * p.cfg.radius
        );
        p.state = "walk";
      }
    } else {
      const dist = g.position.distanceTo(p.target);
      if (dist < 0.1) {
        p.state = "idle";
        p.idleUntil = now + 500 + Math.random() * 1800;
      } else {
        const dir = p.target.clone().sub(g.position).normalize();
        g.position.addScaledVector(dir, dt * p.cfg.speed);
        g.rotation.y = Math.atan2(dir.x, dir.z);
        g.position.y = Math.abs(Math.sin(now * 7)) * 0.02;
      }
    }

    g.position.x = THREE.MathUtils.clamp(g.position.x, -7.2, 7.2);
    g.position.z = THREE.MathUtils.clamp(g.position.z, -6.4, 6.4);

    if (now - p.lastTrailAt > 0.2 && g.position.distanceTo(p.lastPos) > 0.02) {
      p.trail.push(g.position);
      p.lastTrailAt = now;
      p.lastPos.copy(g.position);
    }
  }
}

function updateBubbleText(a, now) {
  const task = a.data?.current_task;
  if (task && task !== a.message) {
    a.message = task;
    a.nextChatAt = now + 8000 + Math.random() * 6000;
  } else if (now > a.nextChatAt) {
    const pool = CHATTER[a.cfg.id] || ["..."];
    a.message = pool[Math.floor(Math.random() * pool.length)];
    a.nextChatAt = now + 6000 + Math.random() * 6000;
  }
  a.bubble.textContent = a.message;
}

const ndc = new THREE.Vector3();
function positionBubble(a) {
  const world = a.group.position.clone();
  world.y += a.cfg.director ? 2.1 : 1.85;
  ndc.copy(world).project(camera);
  const rect = canvas.getBoundingClientRect();
  const x = (ndc.x * 0.5 + 0.5) * rect.width;
  const y = (-ndc.y * 0.5 + 0.5) * rect.height;
  const visible = ndc.z < 1 && x > -60 && x < rect.width + 60 && y > -60 && y < rect.height + 60;
  a.bubble.style.transform = `translate(${x}px, ${y}px) translate(-50%, -100%)`;
  a.bubble.style.opacity = visible ? "1" : "0";
}

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);
  const now = performance.now() / 1000;

  updateAgents(dt, now);
  updatePets(dt, now);
  for (const a of agents.values()) {
    updateBubbleText(a, now);
    positionBubble(a);
  }

  controls.update();
  renderer.render(scene, camera);
}
animate();

// Resize
function resize() {
  const w = viewportWrap.clientWidth;
  const h = viewportWrap.clientHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener("resize", resize);
resize();

// Selección de agente (clic en 3D)
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
const tooltip = document.getElementById("agent-tooltip");
const pickMeshes = [];
for (const a of agents.values()) a.group.traverse((o) => { if (o.isMesh) pickMeshes.push(o); });

canvas.addEventListener("click", (ev) => {
  const rect = canvas.getBoundingClientRect();
  pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(pickMeshes, false);
  if (!hits.length) {
    tooltip.classList.add("hidden");
    return;
  }
  let obj = hits[0].object;
  while (obj && !obj.userData?.agentId) obj = obj.parent;
  const id = obj?.userData?.agentId;
  const a = id && agents.get(id);
  if (!a) {
    tooltip.classList.add("hidden");
    return;
  }
  tooltip.innerHTML = `<strong>${a.cfg.name}</strong> <span class="badge ${a.data?.status || "idle"}">${a.data?.status || "idle"}</span><br>${a.cfg.role}<br>${a.data?.current_task || "Sin tarea"}`;
  tooltip.classList.remove("hidden");
});

// --- Conexión con la API de FastAPI ---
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
  if (!resp.ok || !body.ok) throw new Error(body.error || `HTTP ${resp.status}`);
  return body.data;
}

function renderDashboard(officeData, incidents) {
  document.getElementById("kpi-active").textContent = officeData.summary.active_agents;
  document.getElementById("kpi-pending").textContent = officeData.summary.pending_tickets;
  document.getElementById("kpi-done").textContent = officeData.summary.completed_tickets;
  document.getElementById("kpi-errors").textContent = officeData.summary.open_incidents;

  for (const agent of officeData.agents) {
    const a = agents.get(agent.agent_id);
    if (!a) continue;
    a.data = agent;
    a.statusColor = STATUS_COLORS[agent.status] || STATUS_COLORS.idle;
    a.bubble.dataset.status = agent.status;
  }

  const agentsList = document.getElementById("agents-list");
  agentsList.innerHTML = "";
  for (const agent of officeData.agents) {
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
