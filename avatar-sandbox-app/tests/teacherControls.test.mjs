import assert from 'node:assert/strict'
import { clampJoystick, computeVerticalStep, computeWalkStep, TEACHER_BOUNDS, TEACHER_HEIGHT_BOUNDS } from '../src/classroom/teacherControls.ts'

// TEST 1: Joystick deadzone, direction signs, and circular clamp
{
  const dead = clampJoystick(2, -1, 36)
  assert.equal(dead.x, 0)
  assert.equal(dead.y, 0)

  const up = clampJoystick(0, -40, 36)
  assert.equal(up.x, 0)
  assert.equal(up.y, 1)
  assert.equal(Math.round(up.clampedDy), -36)

  const right = clampJoystick(40, 0, 36)
  assert.equal(right.x, 1)
  assert.equal(right.y, 0)
  assert.equal(Math.round(right.clampedDx), 36)

  const diag = clampJoystick(50, -50, 36)
  assert.ok(Math.abs(Math.hypot(diag.x, diag.y) - 1) < 1e-6, 'diagonal magnitude should clamp to 1.0')
  console.log('PASS 1: clampJoystick handles deadzone, axes, and circular clamping')
}

// TEST 2: Walk step direction facing class (yaw = Math.PI -> +Z forward, -X right) and wall clamping
{
  const start = { x: 0, z: -2.0 }
  const fwd = computeWalkStep(start, Math.PI, { x: 0, y: 1 }, 2.0, 0.5)
  assert.equal(fwd.moved, true)
  assert.ok(Math.abs(fwd.x - 0) < 1e-6)
  assert.ok(Math.abs(fwd.z - (-1.0)) < 1e-6, 'pushing forward facing +Z should increase z')

  const right = computeWalkStep(start, Math.PI, { x: 1, y: 0 }, 2.0, 0.5)
  assert.ok(right.x < 0, 'teacher right when facing +Z should move toward -X')

  const clampedMaxZ = computeWalkStep({ x: 0, z: TEACHER_BOUNDS.maxZ - 0.1 }, Math.PI, { x: 0, y: 1 }, 10, 1)
  assert.equal(clampedMaxZ.z, TEACHER_BOUNDS.maxZ)

  const clampedMinX = computeWalkStep({ x: TEACHER_BOUNDS.minX + 0.1, z: 0 }, Math.PI, { x: 1, y: 0 }, 10, 1)
  assert.equal(clampedMinX.x, TEACHER_BOUNDS.minX)

  const idle = computeWalkStep(start, Math.PI, { x: 0, y: 0 }, 2.0, 0.5)
  assert.equal(idle.moved, false)
  console.log('PASS 2: computeWalkStep moves relative to camera yaw and clamps to room walls')
}

// TEST 3: Vertical camera height step & safe floor/ceiling clamping
{
  const stay = computeVerticalStep(1.48, 0, 2.2, 0.5)
  assert.equal(stay.moved, false)
  assert.equal(stay.y, 1.48)

  const up = computeVerticalStep(1.48, 1, 2.0, 0.5)
  assert.equal(up.moved, true)
  assert.ok(Math.abs(up.y - 2.48) < 1e-6)

  const down = computeVerticalStep(1.48, -1, 2.0, 0.25)
  assert.equal(down.moved, true)
  assert.ok(Math.abs(down.y - 0.98) < 1e-6)

  const clampTop = computeVerticalStep(TEACHER_HEIGHT_BOUNDS.maxY - 0.1, 1, 10, 1)
  assert.equal(clampTop.y, TEACHER_HEIGHT_BOUNDS.maxY)

  const clampFloor = computeVerticalStep(TEACHER_HEIGHT_BOUNDS.minY + 0.1, -1, 10, 1)
  assert.equal(clampFloor.y, TEACHER_HEIGHT_BOUNDS.minY)
  console.log('PASS 3: computeVerticalStep moves up/down cleanly and clamps inside height bounds')
}
