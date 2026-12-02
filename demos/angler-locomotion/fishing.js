import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { installAnimatedSkinBounds } from '../../assets/characters/angler-minnow-fishing/runtime/three/animated-skin-bounds.js';
import { landing } from './river-field.js';
import { makeFishingEffects } from './fishing-effects.js';

const url = new URL('../../assets/characters/angler-minnow-fishing/export/runtime-v2/angler-minnow-fishing.glb', import.meta.url);
const rodMaterial = /^Minnow v1 \| (illustrated pigments|guide graphite|warm hardware|opaque filament)$/;
const keyLight = new THREE.Vector3(-.49, .73, .52).normalize();
const releaseTime = 1.25;
const biteWindow = 5.5;
const tapsNeeded = 4;
const reelWindow = 11;
const goal = 3;

function applyRodShading(model) {
  const replacements = new Map();
  const replace = (base) => {
    if (!rodMaterial.test(base.name)) return base; // Character is KHR_materials_unlit.
    if (replacements.has(base)) return replacements.get(base);
    const material = base.clone();
    material.onBeforeCompile = (shader) => {
      const marker = '#include <opaque_fragment>';
      shader.uniforms.minnowWorldKey = { value: keyLight };
      shader.fragmentShader = 'uniform vec3 minnowWorldKey;\n' + shader.fragmentShader.replace(marker, `
        float minnowD = clamp(dot(inverseTransformDirection(normal, viewMatrix), minnowWorldKey), 0.0, 1.0);
        vec3 minnowTint = minnowD >= 1.0 ? vec3(1.0) :
          (minnowD >= 0.65 ? vec3(1.06, 1.045, 1.015) : vec3(0.61, 0.63, 0.67));
        outgoingLight = diffuseColor.rgb * minnowTint;
        ${marker}`);
    };
    material.customProgramCacheKey = () => 'minnow-eevee-two-bands';
    replacements.set(base, material);
    return material;
  };
  model.traverse((mesh) => {
    if (!mesh.isMesh) return;
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(replace) : replace(mesh.material);
  });
  if (replacements.size !== 4) throw new Error('Expected four Minnow material groups.');
}

export function createFishing({ scene, root, locomotion, clearInput }) {
  const $ = (id) => document.getElementById(id);
  const hud = $('fishing-hud'), action = $('fish-action'), cancel = $('fish-cancel');
  const progress = $('fish-progress'), beacon = $('fish-beacon'), controls = $('fishing-actions');
  const effects = makeFishingEffects(scene);
  const spot = new THREE.Vector3(landing.x, 1, landing.z - 1.65);
  const projected = new THREE.Vector3(), tip = new THREE.Vector3();
  let model, mixer, clips, bounds, tipNode, runningClip, sampler, sampledTime;
  let state = 'idle', age = 0, clipTime = 0, score = 0, taps = 0, reelPose = 0;
  let ready = false, failed = false, result = '', lastMode = '';
  const planted = () => state !== 'idle';
  const near = () => Math.hypot(root.position.x - landing.x, root.position.z - landing.z) <= landing.radius;

  function show() {
    const mode = planted() ? state : failed ? 'offline' : !ready ? 'loading' : near() ? 'ready' : 'away';
    const content = {
      offline: ['Rod unavailable', 'You can still walk, run and sprint along the bank.', ''],
      loading: ['Getting the rod ready…', 'Catch three fish from the marked landing.', ''],
      away: ['Find the landing', 'Follow the riverbank to the painted circle by the dock.', 'Cast'],
      ready: [result || 'At the casting mark', result
        ? 'Cast again or walk away to explore.' : 'Cast here to face the river and send out your float.', score ? 'Cast again' : 'Cast'],
      cast: ['Casting', 'Watch the float fly out beyond the dock.', 'Casting…'],
      flight: ['Casting', 'Watch the float fly out beyond the dock.', 'Casting…'],
      waiting: ['Watch the float', 'Wait for the bite, then pull when the float dips.', 'Waiting…'],
      bite: ['Bite!', 'Pull now to set the hook.', 'Pull!'],
      pull: ['Hooked!', 'Get ready to reel in your catch.', 'Setting hook…'],
      reel: ['Reel it in', 'Four taps bring it ashore. You can tap ahead.', 'Reel'],
      landing: ['Coming ashore', 'Here comes your catch!', 'Landing…'],
    }[mode];
    if (mode !== lastMode || $('fish-state').textContent !== content[0]) {
      lastMode = mode;
      hud.dataset.state = mode;
      document.querySelector('main').toggleAttribute('data-fishing', planted());
      ['fish-state', 'fish-instruction', 'fish-action-label'].forEach((id, index) => {
        const label = $(id);
        if (label.textContent !== content[index]) label.textContent = content[index];
      });
      controls.hidden = !ready;
      action.setAttribute('aria-disabled', String(!['ready', 'bite', 'reel'].includes(mode)));
      cancel.hidden = !planted();
      progress.hidden = mode !== 'reel' && mode !== 'landing';
    }
    const total = score >= goal ? `${score} fish · Goal met` : `${score} / ${goal} fish`;
    if ($('fish-score').textContent !== total) $('fish-score').textContent = total;
    if (!progress.hidden) progress.value = reelPose / clips.Reel.duration * tapsNeeded;
  }

  function selectClip(name) {
    mixer.stopAllAction(); // Approved reset/switch; clears channels not shared by the next clip.
    runningClip = clips[name];
    sampler = mixer.clipAction(runningClip).reset()
      .setLoop(name === 'Reel' ? THREE.LoopRepeat : THREE.LoopOnce, name === 'Reel' ? Infinity : 1).play();
    sampler.paused = true;
    clipTime = 0;
    sampledTime = -1;
  }

  function pose(time) {
    if (sampledTime !== time) {
      sampledTime = time;
      sampler.time = time;
      mixer.update(0);
      bounds.update();
      // The animated departure node is the center at the final guide, not the hidden lure.
      tip.setFromMatrixPosition(tipNode.matrixWorld);
    }
  }

  function enter(next) {
    state = next;
    age = 0;
  }

  function leave(text = '') {
    if (planted()) {
      mixer.stopAllAction();
      model.visible = false;
      locomotion.visible = true;
      clearInput();
    }
    result = text;
    enter('idle');
    show();
  }

  function act() {
    if (document.hidden || !ready) return;
    if (!planted() && near()) {
      clearInput();
      root.position.set(landing.x, 0, landing.z);
      root.rotation.y = -Math.PI / 2;
      effects.clear();
      result = '';
      taps = reelPose = 0;
      locomotion.visible = false;
      model.visible = true;
      selectClip('Cast');
      pose(0);
      enter('cast');
    } else if (state === 'bite') {
      selectClip('Pull');
      enter('pull');
    } else if (state === 'reel') {
      taps = Math.min(taps + 1, tapsNeeded);
    }
    show();
  }

  function abort() {
    if (planted()) leave('Cast cancelled');
  }
  action.addEventListener('click', act);
  cancel.addEventListener('click', () => { abort(); action.focus({ preventScroll: true }); });

  show();
  new GLTFLoader().loadAsync(url.href).then((gltf) => {
    model = gltf.scene;
    clips = Object.fromEntries(gltf.animations.map((clip) => [clip.name, clip]));
    if (!clips.Cast || !clips.Pull || !clips.Reel) throw new Error('The Minnow export needs Cast, Pull and Reel.');
    // Use glTF node associations: Three.js sanitizes and uniquifies loaded names.
    model.traverse((node) => {
      const index = gltf.parser.associations.get(node)?.nodes;
      if (gltf.parser.json.nodes[index]?.name === 'Hanging set | tip departure.001') tipNode = node;
    });
    if (!tipNode) throw new Error('Missing Minnow tip departure node.');
    applyRodShading(model);
    mixer = new THREE.AnimationMixer(model);
    bounds = installAnimatedSkinBounds(model);
    model.visible = false;
    root.add(model);
    ready = true;
    show();
  }).catch((error) => {
    console.warn('The bank fishing asset could not load.', error);
    failed = true;
    show();
  });

  return {
    planted, near, act, abort, action, cancel,
    reset() {
      score = 0;
      effects.clear();
      leave();
    },
    update(dt) {
      age += dt;
      effects.tick(dt);
      if (state === 'cast' && clipTime + dt >= releaseTime) {
        // Sample f31 itself even if a rendered frame straddles the STEP handoff.
        clipTime = releaseTime;
        pose(clipTime);
        effects.release(tip);
        enter('flight');
      } else if (state === 'pull' && clipTime === runningClip.duration) {
        selectClip('Reel');
        pose(0);
        enter('reel');
      } else if (state === 'cast' || state === 'flight' || state === 'waiting' || state === 'bite' || state === 'pull') {
        clipTime = Math.min(clipTime + dt, runningClip.duration);
        pose(clipTime);
        if (state === 'flight' && age >= .85) enter('waiting');
        else if (state === 'waiting' && age >= 2.55 + (score % 3) * .32) enter('bite');
        else if (state === 'bite' && age >= biteWindow) leave('The bite slipped away');
      } else if (state === 'reel') {
        const duration = runningClip.duration;
        reelPose = Math.min(taps * duration / tapsNeeded, reelPose + dt * .95);
        // Seek in [0, duration); the equivalent duplicate endpoint is never held.
        pose(reelPose % duration);
        if (reelPose === duration) enter('landing');
        else if (age > reelWindow && taps < tapsNeeded) leave('The fish broke free');
      } else if (state === 'landing' && age >= .74) {
        score++;
        effects.celebrate();
        leave(score === goal ? 'Goal met — three fish!' : 'Fish landed!');
      }
      effects.update({ state, age, tip, reel: reelPose / (clips?.Reel.duration ?? 1) });
      show();
    },
    positionBeacon(camera) {
      const bite = state === 'bite';
      beacon.hidden = true;
      if (!bite && (!ready || planted() || near())) return;
      projected.copy(bite ? effects.floatPosition : spot);
      if (bite) projected.y += .95;
      projected.project(camera);
      if (Math.abs(projected.x) > .86 || Math.abs(projected.y) > .82 || projected.z > 1 || projected.z < -1) return;
      const label = bite ? '!' : 'Casting mark';
      if (beacon.textContent !== label) beacon.textContent = label;
      beacon.toggleAttribute('data-bite', bite);
      beacon.style.left = `${(projected.x + 1) * 50}%`;
      beacon.style.top = `${(1 - projected.y) * 50}%`;
      beacon.hidden = false;
    },
  };
}
