export interface JoystickVector {
  x: number
  y: number
}

export const TEACHER_BOUNDS = {
  minX: -3.75,
  maxX: 3.85,
  minZ: -2.75,
  maxZ: 3.95,
} as const

export const TEACHER_EYE_Y = 1.48
export const TEACHER_HEIGHT_BOUNDS = { minY: 0.65, maxY: 5.80 } as const
export const ORBIT_HEIGHT_BOUNDS = { minY: 0.85, maxY: 8.50 } as const
export const JOYSTICK_DEADZONE = 0.08

function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v))
}

/**
 * Step camera height vertically (up = +1, down = -1), clamped inside safe floor/ceiling bounds.
 */
export function computeVerticalStep(
  y: number,
  verticalInput: number,
  speedMps: number,
  dt: number,
  bounds: { minY: number, maxY: number } = TEACHER_HEIGHT_BOUNDS,
): { y: number, moved: boolean } {
  if (Math.abs(verticalInput) < 0.01 || dt <= 0)
    return { y, moved: false }
  const v = clamp(verticalInput, -1, 1)
  const ny = clamp(y + v * speedMps * dt, bounds.minY, bounds.maxY)
  return { y: ny, moved: ny !== y }
}

/**
 * Clamp raw pointer displacement (dx, dy in px) to a circular thumbstick radius
 * and normalize into { x, y } where x=+1 is right and y=+1 is forward (screen up).
 */
export function clampJoystick(
  dx: number,
  dy: number,
  maxRadius: number,
): { x: number, y: number, clampedDx: number, clampedDy: number } {
  const dist = Math.hypot(dx, dy)
  if (maxRadius <= 0 || dist === 0)
    return { x: 0, y: 0, clampedDx: 0, clampedDy: 0 }

  const clampedDist = Math.min(dist, maxRadius)
  const scale = clampedDist / dist
  const clampedDx = dx * scale
  const clampedDy = dy * scale

  const nx = clampedDx / maxRadius || 0
  const ny = -clampedDy / maxRadius || 0 // screen up (-dy) -> forward (+y)
  if (Math.hypot(nx, ny) < JOYSTICK_DEADZONE)
    return { x: 0, y: 0, clampedDx, clampedDy }

  return { x: nx, y: ny, clampedDx, clampedDy }
}

/**
 * Step a teacher position forward/back & left/right relative to camera yaw
 * (Three.js YXZ convention: yaw = 0 looks down -Z; yaw = Math.PI looks down +Z),
 * clamped cleanly inside classroom wall boundaries.
 */
export function computeWalkStep(
  pos: { x: number, z: number },
  yaw: number,
  input: JoystickVector,
  speedMps: number,
  dt: number,
): { x: number, z: number, moved: boolean } {
  const mag = Math.hypot(input.x, input.y)
  if (mag < 0.01 || dt <= 0)
    return { x: pos.x, z: pos.z, moved: false }

  const fwdX = -Math.sin(yaw)
  const fwdZ = -Math.cos(yaw)
  const rightX = Math.cos(yaw)
  const rightZ = -Math.sin(yaw)

  let vx = fwdX * input.y + rightX * input.x
  let vz = fwdZ * input.y + rightZ * input.x
  const vLen = Math.hypot(vx, vz)
  if (vLen > 1) {
    vx /= vLen
    vz /= vLen
  }

  const nx = clamp(pos.x + vx * speedMps * dt, TEACHER_BOUNDS.minX, TEACHER_BOUNDS.maxX)
  const nz = clamp(pos.z + vz * speedMps * dt, TEACHER_BOUNDS.minZ, TEACHER_BOUNDS.maxZ)
  return { x: nx, z: nz, moved: nx !== pos.x || nz !== pos.z }
}
