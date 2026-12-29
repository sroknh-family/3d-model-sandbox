import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  STATES,
  ANIMATIONS,
  SEAT_ANCHORS,
  SeatRegistry,
  AvatarController,
} from './avatar_state_machine.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const conditionsPath = path.join(__dirname, 'avatar_conditions.json');
const conditions = JSON.parse(fs.readFileSync(conditionsPath, 'utf8'));

let passed = 0;
function test(name, fn) {
  fn();
  passed += 1;
  console.log(`PASS ${passed}: ${name}`);
}

function advance(controllers, totalSec, step = 0.05) {
  const list = Array.isArray(controllers) ? controllers : [controllers];
  let remaining = totalSec;
  while (remaining > 1e-9) {
    const dt = Math.min(step, remaining);
    for (const c of list) c.update(dt);
    remaining -= dt;
  }
}

// 1. Initial IDLE state & Idle animation
test('Initial state is IDLE with Idle animation', () => {
  const avatar = new AvatarController({ id: 'student_1' });
  const snap = avatar.getSnapshot();
  assert.equal(snap.state, STATES.IDLE);
  assert.equal(snap.animation, 'Idle');
  assert.equal(snap.seatId, null);
  assert.equal(snap.speed, 0);
  assert.equal(snap.timeScale, 1.0);
  assert.equal(snap.pendingCommand, null);
});

// 2. moveTo starts WALKING, scales speed, updates position & yaw, arrives cleanly at IDLE
test('moveTo transitions WALKING -> IDLE with yaw & speed-scaled timeScale', () => {
  const events = [];
  const anims = [];
  const avatar = new AvatarController({
    id: 'student_1',
    position: { x: 0, y: 0, z: 0 },
    yaw: 0,
    baseWalkSpeed: 1.4,
    walkSpeed: 2.1, // 1.5x base -> timeScale 1.5
    onStateChange: (prev, next, reason) => events.push({ prev, next, reason }),
    onAnimationChange: (anim, blend, loop, timeScale) => anims.push({ anim, blend, loop, timeScale }),
  });

  const res = avatar.moveTo({ x: 2.0, y: 0, z: 0 });
  assert.equal(res.accepted, true);
  assert.equal(avatar.getSnapshot().state, STATES.WALKING);
  assert.equal(avatar.getSnapshot().animation, 'Walk');
  assert.equal(avatar.getSnapshot().timeScale, 1.5);

  // Move partway and verify yaw turns toward +X (~PI/2)
  advance(avatar, 0.4, 0.05);
  const mid = avatar.getSnapshot();
  assert.equal(mid.state, STATES.WALKING);
  assert.ok(mid.position.x > 0.5 && mid.position.x < 1.5, `Expected mid x in (0.5,1.5), got ${mid.position.x}`);
  assert.ok(mid.yaw > 0.5, `Expected positive yaw toward +X, got ${mid.yaw}`);

  // Also check slow walk clamps timeScale to 0.6
  avatar.setWalkSpeed(0.5);
  advance(avatar, 0.1, 0.05);
  assert.equal(avatar.getSnapshot().timeScale, 0.6);

  // Finish walking to target
  avatar.setWalkSpeed(1.4);
  advance(avatar, 2.0, 0.05);
  const end = avatar.getSnapshot();
  assert.equal(end.state, STATES.IDLE);
  assert.equal(end.animation, 'Idle');
  assert.ok(Math.abs(end.position.x - 2.0) <= 0.08);
  assert.ok(Math.abs(end.position.z) <= 0.08);
  assert.equal(events[0].prev, STATES.IDLE);
  assert.equal(events[0].next, STATES.WALKING);
  assert.equal(events[events.length - 1].next, STATES.IDLE);
  assert.equal(anims[0].anim, 'Walk');
  assert.equal(anims[anims.length - 1].anim, 'Idle');

  // Calling moveTo at current position returns ALREADY_AT_TARGET
  const sameRes = avatar.moveTo({ x: 2.0, y: 0, z: 0 });
  assert.equal(sameRes.accepted, true);
  assert.equal(sameRes.reason, 'ALREADY_AT_TARGET');
});

// 3. Room bounds clamping & obstacle avoidance push-out
test('Room bounds clamping and circular obstacle push-out work', () => {
  const avatar = new AvatarController({
    id: 'student_1',
    position: { x: 0, y: 0, z: 0 },
    avatarRadius: 0.25,
    roomBounds: { minX: -2, maxX: 2, minZ: -2, maxZ: 2 },
    obstacles: [{ id: 'pillar', x: 1.0, z: 0.0, radius: 0.5 }],
  });

  // Target far outside room bounds gets clamped to maxX - radius = 1.75
  const outRes = avatar.moveTo({ x: 5.0, y: 0, z: 5.0 });
  assert.equal(outRes.accepted, true);
  assert.ok(outRes.targetPos.x <= 1.75 + 1e-6);
  assert.ok(outRes.targetPos.z <= 1.75 + 1e-6);

  // Move directly toward obstacle center (1.0, 0.0); pushed outside radius+avatarRadius (0.75)
  const obsRes = avatar.moveTo({ x: 1.0, y: 0, z: 0.0 });
  assert.equal(obsRes.accepted, true);
  const distFromObstacle = Math.hypot(obsRes.targetPos.x - 1.0, obsRes.targetPos.z - 0.0);
  assert.ok(distFromObstacle >= 0.75 - 1e-6, `Expected >= 0.75 from obstacle, got ${distFromObstacle}`);

  advance(avatar, 3.0, 0.05);
  const end = avatar.getSnapshot();
  assert.ok(end.position.x <= 1.75 + 1e-6);
  assert.ok(end.position.z <= 1.75 + 1e-6);
  assert.ok(Math.hypot(end.position.x - 1.0, end.position.z) >= 0.75 - 1e-3);
});

// 4. sitOn from far away: APPROACHING_SEAT -> SITTING_DOWN -> SITTING_IDLE with seat locked
test('sitOn from far away approaches, sits down (1.0s), then enters SITTING_IDLE', () => {
  const registry = new SeatRegistry();
  registry.registerFromFurniture({
    id: 'chair_1',
    assetId: 'student_chair',
    position: { x: 2.0, y: 0, z: 1.0 },
    yaw: 0,
  });

  const animEvents = [];
  const avatar = new AvatarController({
    id: 'student_1',
    seatRegistry: registry,
    position: { x: 0, y: 0, z: 0 },
    onAnimationChange: (anim, blend, loop) => animEvents.push({ anim, blend, loop }),
  });

  const res = avatar.sitOn('chair_1');
  assert.equal(res.accepted, true);
  assert.equal(res.reason, 'APPROACHING_SEAT');
  assert.equal(avatar.getSnapshot().state, STATES.APPROACHING_SEAT);
  assert.equal(registry.isAvailable('chair_1'), false);

  // Advance until arrived at seat approach point (starts SITTING_DOWN)
  let reachedSitDown = false;
  for (let i = 0; i < 80; i++) {
    avatar.update(0.05);
    if (avatar.getSnapshot().state === STATES.SITTING_DOWN) {
      reachedSitDown = true;
      break;
    }
  }
  assert.equal(reachedSitDown, true);
  assert.equal(avatar.getSnapshot().animation, 'Sit_Down');
  assert.equal(avatar.getSnapshot().position.x, 2.0);
  assert.equal(avatar.getSnapshot().position.z, 1.0);

  // Finish 1.0s Sit_Down transition
  advance(avatar, 1.05, 0.05);
  assert.equal(avatar.getSnapshot().state, STATES.SITTING_IDLE);
  assert.equal(avatar.getSnapshot().animation, 'Sitting_Idle');
  assert.equal(avatar.getSnapshot().seatId, 'chair_1');
  const sitIdleAnim = animEvents.find((e) => e.anim === 'Sitting_Idle');
  assert.ok(sitIdleAnim, 'Expected Sitting_Idle animation hook call');
  assert.equal(sitIdleAnim.blend, 0.25);
  assert.equal(sitIdleAnim.loop, true);
});

// 5. Seat occupancy guard: second avatar calling sitOn(sameSeat) is rejected with SEAT_OCCUPIED
test('Occupancy guard rejects second avatar with SEAT_OCCUPIED', () => {
  const registry = new SeatRegistry();
  registry.registerFromFurniture({
    id: 'chair_1',
    assetId: 'student_chair',
    position: { x: 0, y: 0, z: 0 },
    yaw: 0,
  });

  const a1 = new AvatarController({ id: 'a1', seatRegistry: registry, position: { x: 0, y: 0, z: 0.3 } });
  const a2 = new AvatarController({ id: 'a2', seatRegistry: registry, position: { x: 0.5, y: 0, z: 0.3 } });

  assert.equal(a1.sitOn('chair_1').accepted, true);
  assert.equal(a1.getSnapshot().state, STATES.SITTING_DOWN);

  const rejected = a2.sitOn('chair_1');
  assert.equal(rejected.accepted, false);
  assert.equal(rejected.reason, 'SEAT_OCCUPIED');

  const missing = a2.sitOn('no_such_seat');
  assert.equal(missing.accepted, false);
  assert.equal(missing.reason, 'SEAT_NOT_FOUND');

  // Calling sitOn same seat while already seated returns ALREADY_SEATED
  const duplicate = a1.sitOn('chair_1');
  assert.equal(duplicate.accepted, false);
  assert.equal(duplicate.reason, 'ALREADY_SEATED');
});

// 6. Multi-seat bench (cambodia_double_desk): two avatars sit side-by-side simultaneously on #0 and #1
test('Multi-seat cambodia_double_desk supports two simultaneous avatars on #0 and #1', () => {
  const registry = new SeatRegistry();
  const seats = registry.registerFromFurniture({
    id: 'kh_desk_1',
    assetId: 'cambodia_double_desk',
    position: { x: 1.0, y: 0, z: 2.0 },
    yaw: 0,
  });
  assert.equal(seats.length, 2);
  assert.equal(seats[0].seatId, 'kh_desk_1#0');
  assert.equal(seats[1].seatId, 'kh_desk_1#1');
  // In glTF frame, built-in bench is at +Z (+0.22) facing -Z (PI)
  assert.ok(Math.abs(seats[0].position.z - 2.22) < 1e-6);
  assert.ok(Math.abs(Math.abs(seats[0].facingYaw) - Math.PI) < 1e-6);
  assert.ok(Math.abs(seats[0].position.x - 0.7) < 1e-6);
  assert.ok(Math.abs(seats[1].position.x - 1.3) < 1e-6);

  const a1 = new AvatarController({ id: 's1', seatRegistry: registry, position: { x: 0.28, y: 0, z: 2.22 } });
  const a2 = new AvatarController({ id: 's2', seatRegistry: registry, position: { x: 1.72, y: 0, z: 2.22 } });

  assert.equal(a1.sitOn('kh_desk_1#0').accepted, true);
  assert.equal(a2.sitOn('kh_desk_1#1').accepted, true);

  advance([a1, a2], 1.1, 0.05);
  assert.equal(a1.getSnapshot().state, STATES.SITTING_IDLE);
  assert.equal(a2.getSnapshot().state, STATES.SITTING_IDLE);
  assert.equal(a1.getSnapshot().seatId, 'kh_desk_1#0');
  assert.equal(a2.getSnapshot().seatId, 'kh_desk_1#1');
  assert.equal(a1.startWriting().accepted, true);
  assert.equal(a2.startWriting().accepted, true);
});

// 7 & 8. startWriting() / stopWriting() desk guards (nearby desk, tablet arm, standalone chair)
test('startWriting checks desk availability and stopWriting returns to SITTING_IDLE', () => {
  const registry = new SeatRegistry();
  registry.registerFromFurniture({ id: 'standalone', assetId: 'cambodia_plastic_chair', position: { x: 0, y: 0, z: 0 } });
  registry.registerFromFurniture({ id: 'tablet', assetId: 'cambodia_tablet_arm_chair', position: { x: 3, y: 0, z: 0 } });
  registry.registerFromFurniture({ id: 'desk_chair', assetId: 'student_chair', position: { x: 6, y: 0, z: 0 } });
  registry.registerDesk({ id: 'desk_1', position: { x: 6, y: 0, z: 0.55 }, width: 1.2, depth: 0.65, yaw: 0 });

  // Standalone chair: NO_NEARBY_DESK
  const aStandalone = new AvatarController({ id: 'a1', seatRegistry: registry, position: { x: 0, y: 0, z: 0.3 } });
  aStandalone.sitOn('standalone');
  advance(aStandalone, 1.1);
  const noDesk = aStandalone.startWriting();
  assert.equal(noDesk.accepted, false);
  assert.equal(noDesk.reason, 'NO_NEARBY_DESK');

  // Tablet arm chair: hasBuiltInDesk -> succeeds
  const aTablet = new AvatarController({ id: 'a2', seatRegistry: registry, position: { x: 2.6, y: 0, z: 0.28 } });
  aTablet.sitOn('tablet');
  advance(aTablet, 1.1);
  const writeTablet = aTablet.startWriting();
  assert.equal(writeTablet.accepted, true);
  assert.equal(aTablet.getSnapshot().state, STATES.SITTING_WRITING);
  assert.equal(aTablet.getSnapshot().animation, 'Sitting_Write');

  const stopW = aTablet.stopWriting();
  assert.equal(stopW.accepted, true);
  assert.equal(aTablet.getSnapshot().state, STATES.SITTING_IDLE);
  assert.equal(aTablet.getSnapshot().animation, 'Sitting_Idle');

  // Chair paired with registered desk: succeeds
  const aDesk = new AvatarController({ id: 'a3', seatRegistry: registry, position: { x: 6, y: 0, z: 0.3 } });
  aDesk.sitOn('desk_chair');
  advance(aDesk, 1.1);
  assert.equal(aDesk.startWriting().accepted, true);
  assert.equal(aDesk.getSnapshot().state, STATES.SITTING_WRITING);
});

// 9. Queued moveTo() while SITTING_WRITING stands up, releases seat, then walks to target
test('Queued moveTo while SITTING_WRITING plays Stand_Up, releases seat, and walks to target', () => {
  const registry = new SeatRegistry();
  registry.registerFromFurniture({ id: 'tablet_1', assetId: 'cambodia_tablet_arm_chair', position: { x: 0, y: 0, z: 0 } });

  const history = [];
  const avatar = new AvatarController({
    id: 'student_q',
    seatRegistry: registry,
    position: { x: -0.45, y: 0, z: 0.25 },
    onStateChange: (prev, next) => history.push(`${prev}->${next}`),
  });

  avatar.sitOn('tablet_1');
  advance(avatar, 1.1);
  assert.equal(avatar.startWriting().accepted, true);
  assert.equal(registry.isAvailable('tablet_1'), false);

  const qRes = avatar.moveTo({ x: 2.0, y: 0, z: 1.5 });
  assert.equal(qRes.accepted, true);
  assert.equal(qRes.queued, true);
  assert.equal(avatar.getSnapshot().state, STATES.STANDING_UP);
  assert.equal(avatar.getSnapshot().animation, 'Stand_Up');
  assert.ok(avatar.getSnapshot().pendingCommand !== null);

  // Mid stand-up: still holding seat and still STANDING_UP
  advance(avatar, 0.5);
  assert.equal(avatar.getSnapshot().state, STATES.STANDING_UP);
  assert.equal(registry.isAvailable('tablet_1'), false);

  // Complete stand-up: releases seat, immediately transitions to WALKING
  advance(avatar, 0.6);
  assert.equal(registry.isAvailable('tablet_1'), true);
  assert.equal(avatar.getSnapshot().state, STATES.WALKING);
  assert.equal(avatar.getSnapshot().animation, 'Walk');
  assert.equal(avatar.getSnapshot().seatId, null);
  assert.equal(avatar.getSnapshot().pendingCommand, null);

  // Finish walking to target
  advance(avatar, 3.0);
  const end = avatar.getSnapshot();
  assert.equal(end.state, STATES.IDLE);
  assert.ok(Math.abs(end.position.x - 2.0) <= 0.08);
  assert.ok(Math.abs(end.position.z - 1.5) <= 0.08);
  assert.ok(history.includes('SITTING_WRITING->STANDING_UP'));
  assert.ok(history.includes('STANDING_UP->IDLE'));
  assert.ok(history.includes('IDLE->WALKING'));
});

// 10. stop() during APPROACHING_SEAT releases reserved seat and returns to IDLE
test('stop() during APPROACHING_SEAT releases seat and returns to IDLE', () => {
  const registry = new SeatRegistry();
  registry.registerFromFurniture({ id: 'chair_stop', assetId: 'folding_chair', position: { x: 4, y: 0, z: 4 } });

  const avatar = new AvatarController({ id: 'student_s', seatRegistry: registry, position: { x: 0, y: 0, z: 0 } });
  assert.equal(avatar.sitOn('chair_stop').accepted, true);
  assert.equal(avatar.getSnapshot().state, STATES.APPROACHING_SEAT);
  assert.equal(registry.isAvailable('chair_stop'), false);

  advance(avatar, 0.4);
  const stopRes = avatar.stop();
  assert.equal(stopRes.accepted, true);
  assert.equal(avatar.getSnapshot().state, STATES.IDLE);
  assert.equal(avatar.getSnapshot().animation, 'Idle');
  assert.equal(avatar.getSnapshot().seatId, null);
  assert.equal(registry.isAvailable('chair_stop'), true);
});

// 11. JSON schema validation of avatar_conditions.json (7 states, 6 animations, 12 seat anchors)
test('avatar_conditions.json schema has version 1.0.0, 7 states, 6 animations, and 12 seat anchors', () => {
  assert.equal(conditions.version, '1.0.0');

  const expectedStates = [
    'IDLE',
    'WALKING',
    'APPROACHING_SEAT',
    'SITTING_DOWN',
    'SITTING_IDLE',
    'SITTING_WRITING',
    'STANDING_UP',
  ];
  assert.deepEqual(Object.keys(conditions.states), expectedStates);
  assert.deepEqual(Object.keys(STATES), expectedStates);

  const expectedAnimations = [
    'Idle',
    'Walk',
    'Sit_Down',
    'Sitting_Idle',
    'Sitting_Write',
    'Stand_Up',
  ];
  assert.deepEqual(Object.keys(conditions.animations), expectedAnimations);
  assert.deepEqual(Object.keys(ANIMATIONS), expectedAnimations);
  for (const clip of expectedAnimations) {
    assert.equal(typeof conditions.animations[clip].loop, 'boolean');
    assert.equal(typeof conditions.animations[clip].durationSec, 'number');
    assert.equal(typeof conditions.animations[clip].blendSec, 'number');
  }

  assert.ok(Array.isArray(conditions.transitions) && conditions.transitions.length >= 16);
  for (const tr of conditions.transitions) {
    assert.ok(conditions.states[tr.from], `Unknown transition.from: ${tr.from}`);
    assert.ok(conditions.states[tr.to], `Unknown transition.to: ${tr.to}`);
    assert.ok(typeof tr.event === 'string' && tr.event.length > 0);
    assert.ok(Array.isArray(tr.conditions) && tr.conditions.length > 0);
    assert.ok(typeof tr.statement === 'string' && tr.statement.length > 0);
    assert.ok(conditions.animations[tr.animation], `Unknown transition.animation: ${tr.animation}`);
  }

  const expectedSeats = [
    'student_chair',
    'teacher_chair',
    'cambodia_wooden_chair',
    'cambodia_plastic_chair',
    'cambodia_wooden_bench',
    'cambodia_double_desk',
    'cambodia_tablet_arm_chair',
    'lab_stool',
    'drafting_stool',
    'folding_chair',
    'stackable_modern_chair',
    'reading_armchair',
  ];
  assert.equal(Object.keys(conditions.seatAnchors).length, 12);
  for (const id of expectedSeats) {
    assert.ok(conditions.seatAnchors[id], `Missing seatAnchor in JSON: ${id}`);
    assert.ok(SEAT_ANCHORS[id], `Missing seatAnchor in JS: ${id}`);
    assert.equal(conditions.seatAnchors[id].frame, 'gltf');
    assert.equal(conditions.seatAnchors[id].slots.length, conditions.seatAnchors[id].seatCount);
    assert.equal(SEAT_ANCHORS[id].seatHeightM, conditions.seatAnchors[id].seatHeightM);
  }
  assert.equal(conditions.seatAnchors.cambodia_double_desk.slots[0].localSeatOffset[2], 0.22);
  assert.equal(conditions.seatAnchors.cambodia_double_desk.slots[1].localSeatOffset[2], 0.22);
  assert.equal(conditions.seatAnchors.cambodia_tablet_arm_chair.hasBuiltInDesk, true);
  assert.equal(conditions.seatAnchors.cambodia_wooden_bench.seatCount, 2);
});

// Bonus check: findNearestAvailableSeat skips occupied seats
test('findNearestAvailableSeat returns nearest free seat and ignores occupied seats', () => {
  const registry = new SeatRegistry();
  registry.registerFromFurniture({ id: 'c_near', assetId: 'student_chair', position: { x: 1, y: 0, z: 0 } });
  registry.registerFromFurniture({ id: 'c_far', assetId: 'student_chair', position: { x: 3, y: 0, z: 0 } });

  assert.equal(registry.findNearestAvailableSeat({ x: 0, y: 0, z: 0 }).seatId, 'c_near');
  registry.reserve('c_near', 'a1');
  assert.equal(registry.findNearestAvailableSeat({ x: 0, y: 0, z: 0 }).seatId, 'c_far');
  assert.equal(registry.findNearestAvailableSeat({ x: 0, y: 0, z: 0 }, 2.0), null);
});

console.log(`\nALL ${passed} TESTS PASSED`);
