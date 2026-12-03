import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { addRiverField, bounds, landing } from './river-field.js';
import { createFishing } from './fishing.js';

const $ = (id) => document.getElementById(id);
const view = $('view');
const message = $('message');
const resetButton = $('reset');
const touchControls = document.querySelector('.touch');
const sprintControl = document.querySelector('.sprint-control');
const sprintButton = $('sprint');
const sprintStatus = $('sprint-status');
const sprintCountdown = $('sprint-countdown');
const stick = $('stick');
const thumb = $('thumb');

// Walk uses the accepted planted-foot check. Run and Sprint are measured Blender
// sole-travel fits (not equivalent to the formal Walk check).
const pace = { Walk: 1.782, Run: 4.2, Sprint: 8.478 };
const gaitNames = Object.keys(pace);
const deadzone = .27;
const walkTilt = .5; // Half of usable stick travel reaches the full Walk speed.
const sprintDuration = 1250;
const sprintCooldown = 3000;
const glbUrl = new URL('../../assets/characters/angler-locomotion/export/boot-flex-02/angler-boot-flex-02.glb', import.meta.url);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xbad6c8);
scene.fog = new THREE.Fog(0xbad6c8, 26, 91);
const camera = new THREE.PerspectiveCamera(41, 1, .1, 155);
const offset = new THREE.Vector3(6, 6.8, 9.7);
const forward = new THREE.Vector3(-offset.x, 0, -offset.z).normalize();
const right = new THREE.Vector3(-forward.z, 0, forward.x);
const target = new THREE.Vector3();
const cameraGoal = new THREE.Vector3();
const cameraOffset = offset.clone();
const bankOffset = new THREE.Vector3();
const motionRoot = new THREE.Group();
const faceHome = -Math.PI / 2; // GLB local +Z is the Angler's forward axis.
scene.add(motionRoot);

const keys = new Set();
const moveKeys = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowLeft', 'ArrowDown', 'ArrowRight']);
const modifiers = new Set(['ShiftLeft', 'ShiftRight']);
const stickVector = new THREE.Vector2();
const direction = new THREE.Vector3();
let stickPointer = null;
let stickTilt = 0;
let sprintPointer = null;
let sprintUntil = 0;
let sprintReadyAt = 0;
let sprintTimer = 0;
let sprintDeadline = 0;
let renderer, mixer, cycles, rest, fishing;
let phase = 0;
let movingWeight = 0;
const weights = [1, 0, 0];
const desiredWeights = [1, 0, 0];
let currentGait = '';
let currentSpeed = '';
const restPhase = 17 / 32; // Blender frame 18: both boots in Walk support, arms down.

function setHud(gait, speed) {
  const rounded = speed.toFixed(2);
  if (gait !== currentGait) {
    $('gait').textContent = currentGait = gait;
    $('gait').toggleAttribute('data-blend', gait === 'Walk → Run');
  }
  if (rounded !== currentSpeed) $('speed').textContent = currentSpeed = rounded;
}

const has = (...codes) => codes.some((code) => keys.has(code));

function readMovement() {
  const dx = Number(has('KeyD', 'ArrowRight')) - Number(has('KeyA', 'ArrowLeft'));
  const dy = Number(has('KeyW', 'ArrowUp')) - Number(has('KeyS', 'ArrowDown'));
  const keyboard = dx !== 0 || dy !== 0;
  direction.copy(right).multiplyScalar(keyboard ? dx : stickVector.x)
    .addScaledVector(forward, keyboard ? dy : stickVector.y).normalize();
  const tilt = keyboard ? 1 : stickTilt;
  return {
    tilt,
    run: keyboard ? Number(has('ShiftLeft', 'ShiftRight')) : THREE.MathUtils.clamp((tilt - walkTilt) / (1 - walkTilt), 0, 1),
  };
}

function canMove() {
  if (fishing?.planted()) return false;
  const { x, z } = motionRoot.position;
  return (direction.x < 0 && x > -bounds.x) || (direction.x > 0 && x < bounds.x)
    || (direction.z < 0 && z > -bounds.z) || (direction.z > 0 && z < bounds.z);
}

function syncSprint(now, moving) {
  if (sprintUntil && (now >= sprintUntil || !moving)) {
    // Expiry uses the scheduled end; interruption consumes the charge immediately.
    sprintReadyAt = Math.min(now, sprintUntil) + sprintCooldown;
    sprintUntil = 0;
  }
  const active = sprintUntil > now;
  const cooling = sprintReadyAt > now;
  const deadline = active ? sprintUntil : cooling ? sprintReadyAt : 0;
  if (deadline !== sprintDeadline) {
    clearTimeout(sprintTimer);
    sprintDeadline = deadline;
    if (deadline) {
      // Keep state transitions on wall time even when rendering is throttled.
      sprintTimer = setTimeout(() => {
        sprintDeadline = 0;
        inputChanged();
      }, Math.ceil(deadline - now));
    }
  }
  const state = active ? 'active' : cooling ? 'cooldown' : moving ? 'ready' : 'standing';
  if (state !== 'ready') clearSprintPointer();
  if (state !== sprintControl.dataset.state) {
    sprintControl.dataset.state = state;
    sprintButton.setAttribute('aria-disabled', String(state !== 'ready'));
    sprintStatus.textContent = { active: 'Burst', cooldown: 'Cooldown', ready: 'Ready', standing: 'Move to sprint' }[state];
  }
  // Do not announce the ticking number on every update.
  const remaining = deadline ? deadline - now : 0;
  const countdown = remaining ? `${(Math.ceil(remaining / 100) / 10).toFixed(1)} s` : '';
  if (sprintCountdown.textContent !== countdown) sprintCountdown.textContent = countdown;
}

function inputChanged() {
  readMovement();
  syncSprint(performance.now(), canMove());
}

function startSprint() {
  if (document.hidden) return;
  const now = performance.now();
  readMovement();
  const moving = canMove();
  syncSprint(now, moving);
  if (!moving || sprintUntil || now < sprintReadyAt) return;
  sprintUntil = now + sprintDuration;
  syncSprint(now, moving);
}

function centerStick() {
  const heldPointer = stickPointer;
  stickPointer = null;
  if (heldPointer !== null && stick.hasPointerCapture(heldPointer)) stick.releasePointerCapture(heldPointer);
  stickVector.set(0, 0);
  stickTilt = 0;
  thumb.style.transform = '';
}

function clearSprintPointer() {
  const heldPointer = sprintPointer;
  sprintPointer = null;
  if (heldPointer !== null && sprintButton.hasPointerCapture(heldPointer)) sprintButton.releasePointerCapture(heldPointer);
}

function clearInput() {
  keys.clear();
  centerStick();
  clearSprintPointer();
  syncSprint(performance.now(), false);
}

function follow(dt, snap = false) {
  const distance = Math.hypot(motionRoot.position.x - landing.x, motionRoot.position.z - landing.z);
  const bankView = 1 - THREE.MathUtils.smoothstep(distance, 1.35, 5.3);
  const mix = snap ? 1 : -Math.expm1(-8 * dt);
  const portrait = THREE.MathUtils.clamp((1.21 - camera.aspect) / .66, 0, 1);
  bankOffset.set(5.2 + portrait * 4.7, 7 + portrait * 2.6, 11 + portrait * 1.7);
  cameraGoal.copy(motionRoot.position);
  cameraGoal.x -= (4.4 - portrait * .5) * bankView;
  cameraGoal.y = THREE.MathUtils.lerp(1.96, .64, bankView);
  target.lerp(cameraGoal, mix);
  cameraGoal.copy(offset).lerp(bankOffset, bankView);
  cameraOffset.lerp(cameraGoal, mix);
  camera.position.copy(target).add(cameraOffset);
  // The legacy offset was measured from the boots, not from the look target.
  camera.position.y -= (1 - bankView) * 1.96;
  const fov = THREE.MathUtils.lerp(camera.aspect < .75 ? 48 : 41, 41 + portrait * 14, bankView);
  if (camera.fov !== fov) {
    camera.fov = fov;
    camera.updateProjectionMatrix();
  }
  camera.lookAt(target);
  camera.updateMatrixWorld();
}

function pose() {
  for (let i = 0; i < cycles.length; i++) {
    cycles[i].time = phase * cycles[i].getClip().duration;
    cycles[i].setEffectiveWeight(weights[i] * movingWeight);
  }
  rest.time = restPhase * rest.getClip().duration;
  rest.setEffectiveWeight(1 - movingWeight);
  mixer.update(0);
}

function reset() {
  if (!mixer) return;
  fishing?.reset();
  clearInput();
  sprintUntil = sprintReadyAt = 0;
  syncSprint(performance.now(), false);
  motionRoot.position.set(landing.x, 0, landing.z);
  motionRoot.rotation.y = faceHome;
  phase = restPhase;
  movingWeight = 0;
  weights[0] = 1; weights[1] = weights[2] = 0;
  pose();
  follow(0, true);
  fishing?.update(0);
  setHud('Standing', 0);
}

function update(dt) {
  fishing.update(dt);
  if (fishing.planted()) {
    follow(dt);
    setHud('Planted', 0);
    return;
  }
  const { tilt, run } = readMovement();
  syncSprint(performance.now(), canMove());
  const sprinting = sprintUntil !== 0;
  // At low tilt, keep the Walk pose cycle but slow its cadence with distance.
  const gaitPace = sprinting ? pace.Sprint : THREE.MathUtils.lerp(pace.Walk, pace.Run, run);
  const speed = sprinting ? gaitPace : gaitPace * Math.min(tilt / walkTilt, 1);
  const requested = sprinting ? 'Sprint' : run >= 1 ? 'Run' : run > 0 ? 'Walk → Run' : 'Walk';
  desiredWeights[0] = sprinting ? 0 : 1 - run;
  desiredWeights[1] = sprinting ? 0 : run;
  desiredWeights[2] = Number(sprinting);
  const x0 = motionRoot.position.x;
  const z0 = motionRoot.position.z;
  const x = THREE.MathUtils.clamp(x0 + direction.x * speed * dt, -bounds.x, bounds.x);
  const z = THREE.MathUtils.clamp(z0 + direction.z * speed * dt, -bounds.z, bounds.z);
  const distance = Math.hypot(x - x0, z - z0);
  const moving = distance > 1e-6;

  if (moving) {
    if (movingWeight < .001) {
      // All clips start on a left contact; normalized phase preserves foot order.
      phase = restPhase;
      for (let i = 0; i < weights.length; i++) weights[i] = desiredWeights[i];
    }
    const mix = -Math.expm1(-18 * dt);
    let cadence = 0;
    for (let i = 0; i < weights.length; i++) {
      weights[i] += (desiredWeights[i] - weights[i]) * mix;
      cadence += weights[i] / cycles[i].getClip().duration;
    }
    phase = (phase + cadence * distance / gaitPace) % 1;
    motionRoot.position.set(x, 0, z);
    const yaw = Math.atan2(x - x0, z - z0);
    const turn = yaw - motionRoot.rotation.y;
    motionRoot.rotation.y += Math.atan2(Math.sin(turn), Math.cos(turn)) * -Math.expm1(-25 * dt);
  }
  movingWeight += (Number(moving) - movingWeight) * -Math.expm1(-(moving ? 19 : 25) * dt);
  if (!moving && movingWeight < .001) movingWeight = 0;
  pose();
  follow(dt);
  setHud(moving ? requested : 'Standing', moving ? distance / dt : 0);
}

function bindInput() {
  window.addEventListener('keydown', (event) => {
    const { code } = event;
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    if (code === 'KeyR') {
      if (!event.repeat) reset();
      return;
    }
    if (code === 'KeyF' || code === 'Escape') {
      if (code === 'KeyF' || fishing.planted()) event.preventDefault();
      if (!event.repeat) (code === 'KeyF' ? fishing.act : fishing.abort)();
      return;
    }
    if (code === 'Space' || (code === 'Enter' && event.target === sprintButton)) {
      // Keep native Space for Reset, but suppress the Sprint button's native
      // keyboard click when taking the shortcut ourselves.
      if (code === 'Space' && (event.target === resetButton || event.target === fishing.cancel
        || (event.target === fishing.action && fishing.planted()))) return;
      event.preventDefault();
      if (!event.repeat) startSprint();
      return;
    }
    if (!moveKeys.has(code) && !modifiers.has(code)) return;
    if (moveKeys.has(code)) event.preventDefault();
    if (!event.repeat && !fishing.planted()) {
      keys.add(code);
      inputChanged();
    }
  });
  window.addEventListener('keyup', ({ code }) => {
    if (keys.delete(code)) inputChanged();
  });
  window.addEventListener('blur', clearInput);
  window.addEventListener('pagehide', clearInput);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) clearInput();
  });
  resetButton.addEventListener('click', reset);

  // Pointer activation also works for a non-primary finger alongside the
  // captured stick. Leave click for non-pointer activation (e.g. assistive tech).
  sprintButton.addEventListener('pointerdown', (event) => {
    if (sprintPointer !== null || event.button !== 0) return;
    inputChanged();
    if (sprintControl.dataset.state !== 'ready') return;
    sprintPointer = event.pointerId;
    sprintButton.setPointerCapture(sprintPointer);
  });
  sprintButton.addEventListener('pointerup', (event) => {
    if (event.pointerId !== sprintPointer) return;
    sprintPointer = null;
    if (sprintButton.contains(document.elementFromPoint(event.clientX, event.clientY))) startSprint();
  });
  for (const type of ['pointercancel', 'lostpointercapture']) {
    sprintButton.addEventListener(type, (event) => {
      if (event.pointerId === sprintPointer) sprintPointer = null;
    });
  }
  sprintButton.addEventListener('click', (event) => {
    if (event.detail === 0) startSprint();
  });

  function aimStick(event) {
    const rect = stick.getBoundingClientRect();
    const x = event.clientX - rect.left - rect.width / 2;
    const y = event.clientY - rect.top - rect.height / 2;
    const range = rect.width * .28;
    const length = Math.hypot(x, y);
    const scale = range / Math.max(range, length);
    thumb.style.transform = `translate(${x * scale}px, ${y * scale}px)`;
    stickTilt = (THREE.MathUtils.clamp(length / range, deadzone, 1) - deadzone) / (1 - deadzone);
    if (stickTilt === 0) stickVector.set(0, 0);
    else stickVector.set(x / length, -y / length);
    inputChanged();
  }
  stick.addEventListener('pointerdown', (event) => {
    if (stickPointer !== null || event.button !== 0 || fishing.planted()) return;
    event.preventDefault();
    stickPointer = event.pointerId;
    stick.setPointerCapture(stickPointer);
    aimStick(event);
  });
  stick.addEventListener('pointermove', (event) => {
    if (event.pointerId === stickPointer) aimStick(event);
  });
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) {
    stick.addEventListener(type, (event) => {
      if (event.pointerId !== stickPointer) return;
      centerStick();
      inputChanged();
    });
  }
  stick.addEventListener('contextmenu', (event) => event.preventDefault());
}

function fit() {
  const width = view.clientWidth;
  const height = view.clientHeight;
  camera.aspect = width / Math.max(1, height);
  camera.updateProjectionMatrix();
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  renderer.setSize(width, height, false);
}

function unlitAsset(model) {
  const materials = new Map();
  const convert = (source) => {
    if (!materials.has(source)) materials.set(source, new THREE.MeshBasicMaterial({
      name: source.name,
      color: source.color,
      map: source.map,
      alphaMap: source.alphaMap ?? null,
      side: source.side,
      vertexColors: source.vertexColors,
      opacity: source.opacity,
      transparent: source.transparent,
      alphaTest: source.alphaTest,
      depthTest: source.depthTest,
      depthWrite: source.depthWrite,
      fog: false,
      toneMapped: false,
    }));
    return materials.get(source);
  };
  model.traverse((mesh) => {
    if (!mesh.isMesh) return;
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(convert) : convert(mesh.material);
    // Animated outlines/arms can extend outside the bind-pose culling volume.
    if (mesh.isSkinnedMesh) mesh.frustumCulled = false;
  });
}

async function start() {
  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  view.append(renderer.domElement);
  addRiverField(scene);
  const shadowGeometry = new THREE.CircleGeometry(1, 32).rotateX(-Math.PI / 2);
  for (const [w, h, opacity] of [[.96, .65, .11], [.81, .53, .16], [.62, .40, .2]]) {
    const shadow = new THREE.Mesh(shadowGeometry, new THREE.MeshBasicMaterial({
      color: 0x594e37, transparent: true, opacity, depthWrite: false,
    }));
    shadow.position.y = .019;
    shadow.scale.set(w, 1, h);
    motionRoot.add(shadow);
  }
  fit();
  follow(0, true);
  renderer.render(scene, camera);

  const { scene: model, animations } = await new GLTFLoader().loadAsync(glbUrl.href);
  const clips = gaitNames.map((name) => animations.find((clip) => clip.name === name));
  if (clips.some((clip) => !clip)) throw new Error('Locomotion GLB must contain Walk, Run and Sprint.');
  unlitAsset(model);
  motionRoot.add(model);
  mixer = new THREE.AnimationMixer(model);
  const sample = (clip) => {
    const action = mixer.clipAction(clip).play();
    action.paused = true;
    return action;
  };
  cycles = clips.map(sample);
  // Keep the existing Walk support pose instead of switching to authored Idle.
  rest = sample(clips[0].clone());
  fishing = createFishing({ scene, root: motionRoot, locomotion: model, clearInput });
  reset();
  bindInput();
  window.addEventListener('resize', fit);
  touchControls.hidden = false;
  sprintControl.hidden = false;
  resetButton.disabled = false;
  message.hidden = true;
  let previous = performance.now();
  renderer.setAnimationLoop((now) => {
    const dt = Math.max(0, Math.min((now - previous) / 1000, .08));
    previous = now;
    update(dt);
    fishing.positionBeacon(camera);
    renderer.render(scene, camera);
  });
}

start().catch((error) => {
  console.error(error);
  message.dataset.error = '';
  message.setAttribute('role', 'alert');
  message.textContent = 'The field trial could not load. Check that WebGL is enabled, then reload to try again.';
});
