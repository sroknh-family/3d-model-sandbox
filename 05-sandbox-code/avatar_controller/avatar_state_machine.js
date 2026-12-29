/**
 * Zero-dependency Avatar Animation State Machine & Seat Registry.
 * Coordinate frame: glTF (+Y up, +Z front). Yaw = atan2(dx, dz), so 0 faces +Z and PI faces -Z.
 */

export const STATES = Object.freeze({
  IDLE: 'IDLE',
  WALKING: 'WALKING',
  APPROACHING_SEAT: 'APPROACHING_SEAT',
  SITTING_DOWN: 'SITTING_DOWN',
  SITTING_IDLE: 'SITTING_IDLE',
  SITTING_WRITING: 'SITTING_WRITING',
  STANDING_UP: 'STANDING_UP',
});

export const ANIMATIONS = Object.freeze({
  Idle: Object.freeze({ name: 'Idle', loop: true, durationSec: 2.0, blendSec: 0.2 }),
  Walk: Object.freeze({ name: 'Walk', loop: true, durationSec: 1.0, blendSec: 0.15 }),
  Sit_Down: Object.freeze({ name: 'Sit_Down', loop: false, durationSec: 1.0, blendSec: 0.18 }),
  Sitting_Idle: Object.freeze({ name: 'Sitting_Idle', loop: true, durationSec: 2.0, blendSec: 0.25 }),
  Sitting_Write: Object.freeze({ name: 'Sitting_Write', loop: true, durationSec: 2.0, blendSec: 0.22 }),
  Stand_Up: Object.freeze({ name: 'Stand_Up', loop: false, durationSec: 1.0, blendSec: 0.18 }),
});

/**
 * Default glTF-frame seat anchor metadata matching avatar_conditions.json v1.0.0.
 * For cambodia_double_desk: Blender bench y=-0.22 maps to glTF z=+0.22 facing -Z (yaw=PI).
 */
export const SEAT_ANCHORS = Object.freeze({
  student_chair: {
    seatCount: 1,
    seatHeightM: 0.45,
    pairedDesk: 'student_table',
    hasBuiltInDesk: false,
    slots: [
      { slotIndex: 0, localSeatOffset: [0, 0.45, 0], localApproachOffset: [0, 0, 0.42], localExitOffset: [0, 0, 0.48], localFacingYawRad: 0 },
    ],
  },
  teacher_chair: {
    seatCount: 1,
    seatHeightM: 0.47,
    pairedDesk: 'teacher_desk',
    hasBuiltInDesk: false,
    slots: [
      { slotIndex: 0, localSeatOffset: [0, 0.47, 0], localApproachOffset: [0, 0, 0.48], localExitOffset: [0, 0, 0.54], localFacingYawRad: 0 },
    ],
  },
  cambodia_wooden_chair: {
    seatCount: 1,
    seatHeightM: 0.45,
    pairedDesk: 'cambodia_teacher_desk',
    hasBuiltInDesk: false,
    slots: [
      { slotIndex: 0, localSeatOffset: [0, 0.45, 0], localApproachOffset: [0, 0, 0.42], localExitOffset: [0, 0, 0.48], localFacingYawRad: 0 },
    ],
  },
  cambodia_plastic_chair: {
    seatCount: 1,
    seatHeightM: 0.45,
    pairedDesk: null,
    hasBuiltInDesk: false,
    slots: [
      { slotIndex: 0, localSeatOffset: [0, 0.45, 0], localApproachOffset: [0, 0, 0.44], localExitOffset: [0, 0, 0.5], localFacingYawRad: 0 },
    ],
  },
  cambodia_wooden_bench: {
    seatCount: 2,
    seatHeightM: 0.45,
    pairedDesk: 'cambodia_steel_double_desk',
    hasBuiltInDesk: false,
    slots: [
      { slotIndex: 0, localSeatOffset: [-0.3, 0.45, 0], localApproachOffset: [-0.3, 0, 0.4], localExitOffset: [-0.3, 0, 0.48], localFacingYawRad: 0 },
      { slotIndex: 1, localSeatOffset: [0.3, 0.45, 0], localApproachOffset: [0.3, 0, 0.4], localExitOffset: [0.3, 0, 0.48], localFacingYawRad: 0 },
    ],
  },
  cambodia_double_desk: {
    seatCount: 2,
    seatHeightM: 0.45,
    pairedDesk: null,
    hasBuiltInDesk: true,
    slots: [
      { slotIndex: 0, localSeatOffset: [-0.3, 0.45, 0.22], localApproachOffset: [-0.72, 0, 0.22], localExitOffset: [-0.78, 0, 0.22], localFacingYawRad: Math.PI },
      { slotIndex: 1, localSeatOffset: [0.3, 0.45, 0.22], localApproachOffset: [0.72, 0, 0.22], localExitOffset: [0.78, 0, 0.22], localFacingYawRad: Math.PI },
    ],
  },
  cambodia_tablet_arm_chair: {
    seatCount: 1,
    seatHeightM: 0.45,
    pairedDesk: null,
    hasBuiltInDesk: true,
    slots: [
      { slotIndex: 0, localSeatOffset: [0, 0.45, 0], localApproachOffset: [-0.48, 0, 0.28], localExitOffset: [-0.54, 0, 0.3], localFacingYawRad: 0 },
    ],
  },
  lab_stool: {
    seatCount: 1,
    seatHeightM: 0.62,
    pairedDesk: 'science_lab_table',
    hasBuiltInDesk: false,
    slots: [
      { slotIndex: 0, localSeatOffset: [0, 0.62, 0], localApproachOffset: [0, 0, 0.38], localExitOffset: [0, 0, 0.44], localFacingYawRad: 0 },
    ],
  },
  drafting_stool: {
    seatCount: 1,
    seatHeightM: 0.62,
    pairedDesk: 'drafting_art_table',
    hasBuiltInDesk: false,
    slots: [
      { slotIndex: 0, localSeatOffset: [0, 0.62, 0], localApproachOffset: [0, 0, 0.44], localExitOffset: [0, 0, 0.5], localFacingYawRad: 0 },
    ],
  },
  folding_chair: {
    seatCount: 1,
    seatHeightM: 0.45,
    pairedDesk: null,
    hasBuiltInDesk: false,
    slots: [
      { slotIndex: 0, localSeatOffset: [0, 0.45, 0], localApproachOffset: [0, 0, 0.42], localExitOffset: [0, 0, 0.48], localFacingYawRad: 0 },
    ],
  },
  stackable_modern_chair: {
    seatCount: 1,
    seatHeightM: 0.45,
    pairedDesk: null,
    hasBuiltInDesk: false,
    slots: [
      { slotIndex: 0, localSeatOffset: [0, 0.45, 0], localApproachOffset: [0, 0, 0.44], localExitOffset: [0, 0, 0.5], localFacingYawRad: 0 },
    ],
  },
  reading_armchair: {
    seatCount: 1,
    seatHeightM: 0.43,
    pairedDesk: null,
    hasBuiltInDesk: false,
    slots: [
      { slotIndex: 0, localSeatOffset: [0, 0.43, 0], localApproachOffset: [0, 0, 0.52], localExitOffset: [0, 0, 0.58], localFacingYawRad: 0 },
    ],
  },
});

const DEFAULTS = Object.freeze({
  arrivalEpsilon: 0.08,
  approachArrivalEpsilon: 0.1,
  sitDistance: 0.38,
  baseWalkSpeed: 1.4,
  minTimeScale: 0.6,
  maxTimeScale: 1.5,
  maxDeltaTime: 0.1,
  nearbyDeskMaxDist: 0.85,
  turnSpeed: 8.0,
  avatarRadius: 0.25,
  sitDurationSec: 1.0,
  standDurationSec: 1.0,
});

function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

function normalizeVec3(pos) {
  if (Array.isArray(pos)) {
    return { x: Number(pos[0] ?? 0), y: Number(pos[1] ?? 0), z: Number(pos[2] ?? 0) };
  }
  return {
    x: Number(pos?.x ?? 0),
    y: Number(pos?.y ?? 0),
    z: Number(pos?.z ?? 0),
  };
}

function isFiniteXZ(pos) {
  return pos !== null && typeof pos === 'object' && Number.isFinite(pos.x) && Number.isFinite(pos.z);
}

function distanceXZ(a, b) {
  return Math.hypot(a.x - b.x, a.z - b.z);
}

function normalizeAngle(rad) {
  let a = (rad + Math.PI) % (Math.PI * 2);
  if (a < 0) a += Math.PI * 2;
  return a - Math.PI;
}

function rotateLocalXZ(local, yaw) {
  const c = Math.cos(yaw);
  const s = Math.sin(yaw);
  return {
    x: local.x * c + local.z * s,
    y: local.y,
    z: -local.x * s + local.z * c,
  };
}

function distancePointToDeskXZ(point, desk) {
  const dx = point.x - desk.position.x;
  const dz = point.z - desk.position.z;
  if (Number.isFinite(desk.width) && Number.isFinite(desk.depth)) {
    const yaw = desk.yaw ?? 0;
    const c = Math.cos(-yaw);
    const s = Math.sin(-yaw);
    const lx = dx * c + dz * s;
    const lz = -dx * s + dz * c;
    const hx = desk.width * 0.5;
    const hz = desk.depth * 0.5;
    const cx = clamp(lx, -hx, hx);
    const cz = clamp(lz, -hz, hz);
    return Math.hypot(lx - cx, lz - cz);
  }
  const radial = Math.hypot(dx, dz);
  return Math.max(0, radial - (desk.radius ?? 0));
}

export class SeatRegistry {
  constructor(seatAnchors = SEAT_ANCHORS) {
    this.seatAnchors = seatAnchors;
    this.seats = new Map();
    this.desks = new Map();
  }

  registerSeat(seatConfig) {
    if (!seatConfig || !seatConfig.seatId) {
      throw new Error('SeatRegistry.registerSeat requires a seatId.');
    }
    const position = normalizeVec3(seatConfig.position);
    const facingYaw = Number(seatConfig.facingYaw ?? 0);
    const defaultApproach = rotateLocalXZ({ x: 0, y: 0, z: 0.42 }, facingYaw);
    const defaultExit = rotateLocalXZ({ x: 0, y: 0, z: 0.48 }, facingYaw);
    const approachPoint = seatConfig.approachPoint
      ? normalizeVec3(seatConfig.approachPoint)
      : { x: position.x + defaultApproach.x, y: 0, z: position.z + defaultApproach.z };
    const exitPoint = seatConfig.exitPoint
      ? normalizeVec3(seatConfig.exitPoint)
      : { x: position.x + defaultExit.x, y: 0, z: position.z + defaultExit.z };

    const entry = {
      seatId: seatConfig.seatId,
      furnitureId: seatConfig.furnitureId ?? seatConfig.seatId,
      assetId: seatConfig.assetId ?? null,
      slotIndex: seatConfig.slotIndex ?? 0,
      position,
      approachPoint,
      exitPoint,
      facingYaw: normalizeAngle(facingYaw),
      seatHeightM: Number(seatConfig.seatHeightM ?? position.y ?? 0.45),
      hasBuiltInDesk: Boolean(seatConfig.hasBuiltInDesk),
      pairedDesk: seatConfig.pairedDesk ?? null,
      occupiedBy: null,
    };
    this.seats.set(entry.seatId, entry);
    return entry;
  }

  registerFromFurniture(item) {
    if (!item || !item.id) {
      throw new Error('SeatRegistry.registerFromFurniture requires item.id.');
    }
    const assetId = item.assetId ?? item.asset ?? item.type;
    const anchorDef = this.seatAnchors[assetId];
    if (!anchorDef) {
      return [];
    }

    const basePos = normalizeVec3(item.position ?? { x: 0, y: 0, z: 0 });
    const baseYaw = Number(item.yaw ?? item.rotationY ?? 0);
    const isMultiSeat = anchorDef.slots.length > 1;
    const registered = [];

    for (const slot of anchorDef.slots) {
      const seatOffset = rotateLocalXZ(normalizeVec3(slot.localSeatOffset), baseYaw);
      const approachOffset = rotateLocalXZ(normalizeVec3(slot.localApproachOffset), baseYaw);
      const exitOffset = rotateLocalXZ(normalizeVec3(slot.localExitOffset), baseYaw);
      const seatId = isMultiSeat || item.alwaysUseSlotSuffix
        ? `${item.id}#${slot.slotIndex}`
        : `${item.id}`;

      const seat = this.registerSeat({
        seatId,
        furnitureId: item.id,
        assetId,
        slotIndex: slot.slotIndex,
        position: {
          x: basePos.x + seatOffset.x,
          y: basePos.y + seatOffset.y,
          z: basePos.z + seatOffset.z,
        },
        approachPoint: {
          x: basePos.x + approachOffset.x,
          y: basePos.y,
          z: basePos.z + approachOffset.z,
        },
        exitPoint: {
          x: basePos.x + exitOffset.x,
          y: basePos.y,
          z: basePos.z + exitOffset.z,
        },
        facingYaw: baseYaw + Number(slot.localFacingYawRad ?? 0),
        seatHeightM: anchorDef.seatHeightM,
        hasBuiltInDesk: Boolean(anchorDef.hasBuiltInDesk),
        pairedDesk: anchorDef.pairedDesk ?? null,
      });
      registered.push(seat);
    }

    return registered;
  }

  registerDesk(deskConfig) {
    if (!deskConfig || !deskConfig.id) {
      throw new Error('SeatRegistry.registerDesk requires a desk id.');
    }
    const entry = {
      id: deskConfig.id,
      assetId: deskConfig.assetId ?? null,
      position: normalizeVec3(deskConfig.position),
      radius: deskConfig.radius !== undefined ? Number(deskConfig.radius) : undefined,
      width: deskConfig.width !== undefined ? Number(deskConfig.width) : undefined,
      depth: deskConfig.depth !== undefined ? Number(deskConfig.depth) : undefined,
      yaw: Number(deskConfig.yaw ?? deskConfig.rotationY ?? 0),
    };
    this.desks.set(entry.id, entry);
    return entry;
  }

  getSeat(seatId) {
    return this.seats.get(seatId) ?? null;
  }

  isAvailable(seatId) {
    const seat = this.seats.get(seatId);
    if (!seat) {
      return false;
    }
    return seat.occupiedBy === null;
  }

  reserve(seatId, avatarId) {
    const seat = this.seats.get(seatId);
    if (!seat) {
      return false;
    }
    if (seat.occupiedBy !== null && seat.occupiedBy !== avatarId) {
      return false;
    }
    seat.occupiedBy = avatarId;
    return true;
  }

  release(seatId, avatarId) {
    const seat = this.seats.get(seatId);
    if (!seat) {
      return false;
    }
    if (avatarId !== undefined && seat.occupiedBy !== avatarId) {
      return false;
    }
    seat.occupiedBy = null;
    return true;
  }

  findNearestAvailableSeat(pos, maxDist = Infinity) {
    const origin = normalizeVec3(pos);
    let bestSeat = null;
    let bestDist = maxDist;
    for (const seat of this.seats.values()) {
      if (seat.occupiedBy !== null) {
        continue;
      }
      const d = distanceXZ(origin, seat.approachPoint);
      if (d <= bestDist) {
        bestDist = d;
        bestSeat = seat;
      }
    }
    return bestSeat;
  }

  hasNearbyDesk(seatId, maxDist = DEFAULTS.nearbyDeskMaxDist) {
    const seat = this.seats.get(seatId);
    if (!seat) {
      return false;
    }
    if (seat.hasBuiltInDesk === true) {
      return true;
    }
    for (const desk of this.desks.values()) {
      if (distancePointToDeskXZ(seat.position, desk) <= maxDist) {
        return true;
      }
    }
    return false;
  }
}

export class AvatarController {
  constructor(options = {}) {
    this.id = options.id ?? options.avatarId ?? 'avatar';
    this.seatRegistry = options.seatRegistry ?? new SeatRegistry();
    this.position = normalizeVec3(options.position ?? { x: 0, y: 0, z: 0 });
    this.yaw = normalizeAngle(Number(options.yaw ?? 0));

    this.baseWalkSpeed = Number(options.baseWalkSpeed ?? DEFAULTS.baseWalkSpeed);
    this.walkSpeed = Number(options.walkSpeed ?? this.baseWalkSpeed);
    this.arrivalEpsilon = Number(options.arrivalEpsilon ?? DEFAULTS.arrivalEpsilon);
    this.approachArrivalEpsilon = Number(options.approachArrivalEpsilon ?? DEFAULTS.approachArrivalEpsilon);
    this.sitDistance = Number(options.sitDistance ?? DEFAULTS.sitDistance);
    this.sitDurationSec = Number(options.sitDurationSec ?? DEFAULTS.sitDurationSec);
    this.standDurationSec = Number(options.standDurationSec ?? DEFAULTS.standDurationSec);
    this.nearbyDeskMaxDist = Number(options.nearbyDeskMaxDist ?? DEFAULTS.nearbyDeskMaxDist);
    this.maxDeltaTime = Number(options.maxDeltaTime ?? DEFAULTS.maxDeltaTime);
    this.minTimeScale = Number(options.minTimeScale ?? DEFAULTS.minTimeScale);
    this.maxTimeScale = Number(options.maxTimeScale ?? DEFAULTS.maxTimeScale);
    this.turnSpeed = Number(options.turnSpeed ?? DEFAULTS.turnSpeed);
    this.avatarRadius = Number(options.avatarRadius ?? DEFAULTS.avatarRadius);

    this.roomBounds = options.roomBounds ?? null;
    this.obstacles = Array.isArray(options.obstacles) ? options.obstacles : [];

    this.onStateChange = typeof options.onStateChange === 'function' ? options.onStateChange : null;
    this.onAnimationChange = typeof options.onAnimationChange === 'function' ? options.onAnimationChange : null;

    this.state = STATES.IDLE;
    this.animation = ANIMATIONS.Idle.name;
    this.currentSeatId = null;
    this.targetPos = null;
    this.pendingCommand = null;
    this.transitionElapsed = 0;
    this.speed = 0;
    this.timeScale = 1.0;
  }

  _clampToRoomBounds(pos) {
    if (!this.roomBounds) {
      return pos;
    }
    const r = this.avatarRadius;
    const minX = this.roomBounds.minX + r <= this.roomBounds.maxX - r
      ? this.roomBounds.minX + r
      : (this.roomBounds.minX + this.roomBounds.maxX) * 0.5;
    const maxX = this.roomBounds.minX + r <= this.roomBounds.maxX - r
      ? this.roomBounds.maxX - r
      : minX;
    const minZ = this.roomBounds.minZ + r <= this.roomBounds.maxZ - r
      ? this.roomBounds.minZ + r
      : (this.roomBounds.minZ + this.roomBounds.maxZ) * 0.5;
    const maxZ = this.roomBounds.minZ + r <= this.roomBounds.maxZ - r
      ? this.roomBounds.maxZ - r
      : minZ;
    return {
      x: clamp(pos.x, minX, maxX),
      y: pos.y,
      z: clamp(pos.z, minZ, maxZ),
    };
  }

  _pushOutOfObstacles(pos) {
    let out = { x: pos.x, y: pos.y, z: pos.z };
    for (const obs of this.obstacles) {
      const ox = obs.position ? Number(obs.position.x ?? 0) : Number(obs.x ?? 0);
      const oz = obs.position ? Number(obs.position.z ?? 0) : Number(obs.z ?? 0);
      const minDist = Number(obs.radius ?? 0) + this.avatarRadius;
      const dx = out.x - ox;
      const dz = out.z - oz;
      const dist = Math.hypot(dx, dz);
      if (dist < minDist) {
        if (dist > 1e-6) {
          const push = minDist / dist;
          out.x = ox + dx * push;
          out.z = oz + dz * push;
        } else {
          out.x = ox + minDist;
        }
      }
    }
    return out;
  }

  _resolvePosition(pos) {
    return this._clampToRoomBounds(this._pushOutOfObstacles(pos));
  }

  _computeTimeScale(speed) {
    if (this.baseWalkSpeed <= 1e-6) {
      return 1.0;
    }
    return clamp(speed / this.baseWalkSpeed, this.minTimeScale, this.maxTimeScale);
  }

  _transition(nextState, animName, reason, timeScale = 1.0, blendOverride = null) {
    const prevState = this.state;
    const prevAnim = this.animation;
    const animMeta = ANIMATIONS[animName] ?? ANIMATIONS.Idle;
    this.state = nextState;
    this.animation = animMeta.name;
    this.timeScale = timeScale;

    if (prevState !== nextState && this.onStateChange) {
      this.onStateChange(prevState, nextState, reason);
    }
    if ((prevAnim !== animMeta.name || prevState !== nextState) && this.onAnimationChange) {
      const blendSec = blendOverride !== null ? blendOverride : animMeta.blendSec;
      this.onAnimationChange(animMeta.name, blendSec, animMeta.loop, this.timeScale);
    }
  }

  setWalkSpeed(speed) {
    const numeric = Number(speed);
    if (!Number.isFinite(numeric) || numeric <= 0) {
      return false;
    }
    this.walkSpeed = numeric;
    if (this.state === STATES.WALKING || this.state === STATES.APPROACHING_SEAT) {
      this.speed = numeric;
      this.timeScale = this._computeTimeScale(numeric);
    }
    return true;
  }

  moveTo(targetPos) {
    const normalized = normalizeVec3(targetPos);
    if (!isFiniteXZ(normalized)) {
      return { accepted: false, reason: 'INVALID_TARGET' };
    }
    const resolvedTarget = this._resolvePosition({ x: normalized.x, y: 0, z: normalized.z });

    if (this.state === STATES.SITTING_IDLE || this.state === STATES.SITTING_WRITING) {
      this.pendingCommand = { type: 'MOVE_TO', targetPos: resolvedTarget };
      this.standUp('QUEUED_MOVE_TO');
      return { accepted: true, queued: true, reason: 'STANDING_UP_FIRST' };
    } else if (this.state === STATES.SITTING_DOWN || this.state === STATES.STANDING_UP) {
      this.pendingCommand = { type: 'MOVE_TO', targetPos: resolvedTarget };
      return { accepted: true, queued: true, reason: 'QUEUED_DURING_TRANSITION' };
    } else {
      if (this.state === STATES.APPROACHING_SEAT && this.currentSeatId) {
        this.seatRegistry.release(this.currentSeatId, this.id);
        this.currentSeatId = null;
      }

      const dist = distanceXZ(this.position, resolvedTarget);
      if (dist <= this.arrivalEpsilon) {
        this.targetPos = null;
        this.speed = 0;
        if (this.state === STATES.WALKING || this.state === STATES.APPROACHING_SEAT) {
          this._transition(STATES.IDLE, ANIMATIONS.Idle.name, 'ALREADY_AT_TARGET', 1.0);
        }
        return { accepted: true, reason: 'ALREADY_AT_TARGET' };
      } else {
        this.targetPos = resolvedTarget;
        this.speed = this.walkSpeed;
        const ts = this._computeTimeScale(this.speed);
        this._transition(STATES.WALKING, ANIMATIONS.Walk.name, 'MOVE_TO', ts);
        return { accepted: true, reason: 'WALKING', targetPos: { ...resolvedTarget } };
      }
    }
  }

  sitOn(seatId) {
    const seat = this.seatRegistry.getSeat(seatId);
    if (!seat) {
      return { accepted: false, reason: 'SEAT_NOT_FOUND' };
    } else if (seat.occupiedBy !== null && seat.occupiedBy !== this.id) {
      return { accepted: false, reason: 'SEAT_OCCUPIED' };
    } else if (
      this.currentSeatId === seatId &&
      (this.state === STATES.SITTING_IDLE || this.state === STATES.SITTING_WRITING || this.state === STATES.SITTING_DOWN)
    ) {
      return { accepted: false, reason: 'ALREADY_SEATED' };
    } else if (this.currentSeatId === seatId && this.state === STATES.APPROACHING_SEAT) {
      return { accepted: true, reason: 'ALREADY_APPROACHING_SEAT' };
    } else if (this.state === STATES.SITTING_IDLE || this.state === STATES.SITTING_WRITING) {
      this.pendingCommand = { type: 'SIT_ON', seatId };
      this.standUp('QUEUED_SIT_ON');
      return { accepted: true, queued: true, reason: 'STANDING_UP_FIRST' };
    } else if (this.state === STATES.SITTING_DOWN || this.state === STATES.STANDING_UP) {
      this.pendingCommand = { type: 'SIT_ON', seatId };
      return { accepted: true, queued: true, reason: 'QUEUED_DURING_TRANSITION' };
    } else {
      if (this.currentSeatId && this.currentSeatId !== seatId) {
        this.seatRegistry.release(this.currentSeatId, this.id);
        this.currentSeatId = null;
      }
      const reserved = this.seatRegistry.reserve(seatId, this.id);
      if (!reserved) {
        return { accepted: false, reason: 'SEAT_OCCUPIED' };
      }

      this.currentSeatId = seatId;
      const dist = distanceXZ(this.position, seat.approachPoint);
      if (dist > this.sitDistance) {
        this.targetPos = { x: seat.approachPoint.x, y: 0, z: seat.approachPoint.z };
        this.speed = this.walkSpeed;
        const ts = this._computeTimeScale(this.speed);
        this._transition(STATES.APPROACHING_SEAT, ANIMATIONS.Walk.name, 'APPROACHING_SEAT', ts);
        return { accepted: true, reason: 'APPROACHING_SEAT' };
      } else {
        this.targetPos = null;
        this.speed = 0;
        this.position = { x: seat.position.x, y: 0, z: seat.position.z };
        this.yaw = seat.facingYaw;
        this.transitionElapsed = 0;
        this._transition(STATES.SITTING_DOWN, ANIMATIONS.Sit_Down.name, 'SIT_ON_NEAR', 1.0);
        return { accepted: true, reason: 'SITTING_DOWN' };
      }
    }
  }

  startWriting() {
    if (this.state === STATES.SITTING_WRITING) {
      return { accepted: false, reason: 'ALREADY_WRITING' };
    } else if (this.state !== STATES.SITTING_IDLE) {
      return { accepted: false, reason: 'NOT_SITTING_IDLE' };
    } else if (!this.currentSeatId || !this.seatRegistry.hasNearbyDesk(this.currentSeatId, this.nearbyDeskMaxDist)) {
      return { accepted: false, reason: 'NO_NEARBY_DESK' };
    } else {
      this._transition(STATES.SITTING_WRITING, ANIMATIONS.Sitting_Write.name, 'START_WRITING', 1.0);
      return { accepted: true, reason: 'SITTING_WRITING' };
    }
  }

  stopWriting() {
    if (this.state !== STATES.SITTING_WRITING) {
      return { accepted: false, reason: 'NOT_WRITING' };
    } else {
      this._transition(STATES.SITTING_IDLE, ANIMATIONS.Sitting_Idle.name, 'STOP_WRITING', 1.0);
      return { accepted: true, reason: 'SITTING_IDLE' };
    }
  }

  standUp(reason = 'STAND_UP') {
    if (this.state !== STATES.SITTING_IDLE && this.state !== STATES.SITTING_WRITING) {
      return { accepted: false, reason: 'NOT_SEATED' };
    } else {
      this.transitionElapsed = 0;
      this.speed = 0;
      this._transition(STATES.STANDING_UP, ANIMATIONS.Stand_Up.name, reason, 1.0);
      return { accepted: true, reason: 'STANDING_UP' };
    }
  }

  stop(reason = 'STOP') {
    if (this.state === STATES.APPROACHING_SEAT) {
      if (this.currentSeatId) {
        this.seatRegistry.release(this.currentSeatId, this.id);
        this.currentSeatId = null;
      }
      this.targetPos = null;
      this.speed = 0;
      this._transition(STATES.IDLE, ANIMATIONS.Idle.name, reason, 1.0);
      return { accepted: true, reason: 'STOPPED_APPROACH' };
    } else if (this.state === STATES.WALKING) {
      this.targetPos = null;
      this.speed = 0;
      this._transition(STATES.IDLE, ANIMATIONS.Idle.name, reason, 1.0);
      return { accepted: true, reason: 'STOPPED_WALKING' };
    } else {
      return { accepted: false, reason: 'NOT_MOVING' };
    }
  }

  _stepMovement(dt, goalPos, arrivalDist) {
    const dx = goalPos.x - this.position.x;
    const dz = goalPos.z - this.position.z;
    const dist = Math.hypot(dx, dz);

    if (dist <= arrivalDist) {
      return { arrived: true, dist };
    }

    const stepDist = Math.min(dist, this.walkSpeed * dt);
    const nx = dx / dist;
    const nz = dz / dist;

    // Smooth yaw turn toward travel direction
    const targetYaw = Math.atan2(nx, nz);
    const yawDiff = normalizeAngle(targetYaw - this.yaw);
    const maxYawStep = this.turnSpeed * dt;
    this.yaw = normalizeAngle(this.yaw + clamp(yawDiff, -maxYawStep, maxYawStep));

    const nextCandidate = {
      x: this.position.x + nx * stepDist,
      y: 0,
      z: this.position.z + nz * stepDist,
    };
    const prevPos = this.position;
    this.position = this._resolvePosition(nextCandidate);

    const moved = distanceXZ(prevPos, this.position);
    this.speed = dt > 1e-6 ? Math.min(this.walkSpeed, moved / dt) : 0;
    this.timeScale = this._computeTimeScale(this.speed > 1e-4 ? this.speed : this.walkSpeed);

    const remaining = distanceXZ(this.position, goalPos);
    return { arrived: remaining <= arrivalDist, dist: remaining };
  }

  _executePendingCommand() {
    if (!this.pendingCommand) {
      return;
    }
    const cmd = this.pendingCommand;
    this.pendingCommand = null;
    if (cmd.type === 'MOVE_TO') {
      this.moveTo(cmd.targetPos);
    } else if (cmd.type === 'SIT_ON') {
      this.sitOn(cmd.seatId);
    }
  }

  update(rawDt) {
    if (!Number.isFinite(rawDt) || rawDt <= 0) {
      return;
    }
    const dt = Math.min(rawDt, this.maxDeltaTime);

    if (this.state === STATES.WALKING) {
      if (!this.targetPos) {
        this.speed = 0;
        this._transition(STATES.IDLE, ANIMATIONS.Idle.name, 'NO_TARGET', 1.0);
        return;
      }
      const { arrived } = this._stepMovement(dt, this.targetPos, this.arrivalEpsilon);
      if (arrived) {
        this.position = this._resolvePosition({ x: this.targetPos.x, y: 0, z: this.targetPos.z });
        this.targetPos = null;
        this.speed = 0;
        this._transition(STATES.IDLE, ANIMATIONS.Idle.name, 'ARRIVED', 1.0);
      }
    } else if (this.state === STATES.APPROACHING_SEAT) {
      const seat = this.currentSeatId ? this.seatRegistry.getSeat(this.currentSeatId) : null;
      if (!seat) {
        this.currentSeatId = null;
        this.targetPos = null;
        this.speed = 0;
        this._transition(STATES.IDLE, ANIMATIONS.Idle.name, 'SEAT_LOST', 1.0);
        return;
      }
      const { arrived } = this._stepMovement(dt, seat.approachPoint, this.approachArrivalEpsilon);
      if (arrived) {
        this.position = { x: seat.position.x, y: 0, z: seat.position.z };
        this.yaw = seat.facingYaw;
        this.targetPos = null;
        this.speed = 0;
        this.transitionElapsed = 0;
        this._transition(STATES.SITTING_DOWN, ANIMATIONS.Sit_Down.name, 'REACHED_SEAT', 1.0);
      }
    } else if (this.state === STATES.SITTING_DOWN) {
      this.transitionElapsed += dt;
      if (this.transitionElapsed >= this.sitDurationSec) {
        this.transitionElapsed = 0;
        this._transition(STATES.SITTING_IDLE, ANIMATIONS.Sitting_Idle.name, 'SIT_DOWN_COMPLETE', 1.0, 0.25);
        if (this.pendingCommand) {
          const pending = this.pendingCommand;
          if (pending.type === 'SIT_ON' && pending.seatId === this.currentSeatId) {
            this.pendingCommand = null;
          } else {
            this.standUp('QUEUED_COMMAND_AFTER_SIT');
          }
        }
      }
    } else if (this.state === STATES.STANDING_UP) {
      this.transitionElapsed += dt;
      if (this.transitionElapsed >= this.standDurationSec) {
        this.transitionElapsed = 0;
        const seat = this.currentSeatId ? this.seatRegistry.getSeat(this.currentSeatId) : null;
        if (seat) {
          this.position = this._resolvePosition({ x: seat.exitPoint.x, y: 0, z: seat.exitPoint.z });
          this.seatRegistry.release(this.currentSeatId, this.id);
        }
        this.currentSeatId = null;
        this.speed = 0;
        this._transition(STATES.IDLE, ANIMATIONS.Idle.name, 'STAND_UP_COMPLETE', 1.0);
        this._executePendingCommand();
      }
    } else {
      this.speed = 0;
    }
  }

  getSnapshot() {
    return {
      state: this.state,
      animation: this.animation,
      position: { x: this.position.x, y: this.position.y, z: this.position.z },
      yaw: this.yaw,
      seatId: this.currentSeatId,
      speed: this.speed,
      timeScale: this.timeScale,
      pendingCommand: this.pendingCommand
        ? {
            type: this.pendingCommand.type,
            ...(this.pendingCommand.targetPos ? { targetPos: { ...this.pendingCommand.targetPos } } : {}),
            ...(this.pendingCommand.seatId ? { seatId: this.pendingCommand.seatId } : {}),
          }
        : null,
    };
  }
}
