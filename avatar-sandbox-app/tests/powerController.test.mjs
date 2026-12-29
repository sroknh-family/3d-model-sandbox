import assert from 'node:assert/strict'
import { FrameBudgetController } from '../src/classroom/powerController.ts'

// TEST 1: Smart 120Hz bursts during activity, drops to 15 FPS when calm, sleeps when hidden
{
  const ctrl = new FrameBudgetController('smart-120')
  ctrl.markActivity(1000)

  // Within 650ms burst window -> uncapped native 120 FPS
  const b1 = ctrl.evaluate(1008, false)
  assert.equal(b1.shouldRender, true)
  assert.equal(b1.state, 'active')
  assert.equal(b1.targetFps, 120)

  const b2 = ctrl.evaluate(1016, false)
  assert.equal(b2.shouldRender, true)
  assert.equal(b2.targetFps, 120)

  // After burst expires & settled frame rendered -> throttles to 15 FPS (64ms interval)
  const settled = ctrl.evaluate(1700, false)
  assert.equal(settled.shouldRender, true)
  assert.equal(settled.state, 'idle')
  assert.equal(settled.targetFps, 15)

  const skip = ctrl.evaluate(1720, false)
  assert.equal(skip.shouldRender, false)
  assert.equal(skip.state, 'idle')

  const nextIdle = ctrl.evaluate(1770, false)
  assert.equal(nextIdle.shouldRender, true)
  assert.equal(nextIdle.targetFps, 15)

  // Active walking motion wakes straight back to 120 FPS
  const walk = ctrl.evaluate(1778, true)
  assert.equal(walk.shouldRender, true)
  assert.equal(walk.state, 'active')
  assert.equal(walk.targetFps, 120)

  // Hidden tab -> 0 FPS sleeping
  ctrl.setVisible(false)
  const hidden = ctrl.evaluate(1800, true)
  assert.equal(hidden.shouldRender, false)
  assert.equal(hidden.state, 'sleeping')
  assert.equal(hidden.targetFps, 0)
  console.log('PASS 1: Smart 120Hz bursts, throttles to 15 FPS when calm, sleeps when hidden')
}

// TEST 2: Max 120 FPS always renders while visible, sleeps when hidden
{
  const ctrl = new FrameBudgetController('max-120')
  for (let t = 0; t < 50; t += 8) {
    const d = ctrl.evaluate(t, false)
    assert.equal(d.shouldRender, true)
    assert.equal(d.targetFps, 120)
  }
  ctrl.setVisible(false)
  const hidden = ctrl.evaluate(60, false)
  assert.equal(hidden.shouldRender, false)
  assert.equal(hidden.targetFps, 0)
  console.log('PASS 2: Max 120 FPS runs uncapped while visible and stops when hidden')
}

// TEST 3: Eco Battery caps active motion at 30 FPS and sleeps at 0 FPS when still
{
  const ctrl = new FrameBudgetController('eco')
  const a1 = ctrl.evaluate(1000, true)
  assert.equal(a1.shouldRender, true)
  assert.equal(a1.targetFps, 30)

  const aSkip = ctrl.evaluate(1012, true)
  assert.equal(aSkip.shouldRender, false)
  assert.equal(aSkip.targetFps, 30)

  const a2 = ctrl.evaluate(1033, true)
  assert.equal(a2.shouldRender, true)
  assert.equal(a2.targetFps, 30)

  // Once calm -> renders 1 settled frame, then sleeps completely at 0 FPS
  ctrl.markActivity(2000)
  const settled = ctrl.evaluate(2700, false)
  assert.equal(settled.shouldRender, true)
  assert.equal(settled.state, 'sleeping')
  assert.equal(settled.targetFps, 0)

  const asleep = ctrl.evaluate(3500, false)
  assert.equal(asleep.shouldRender, false)
  assert.equal(asleep.state, 'sleeping')
  assert.equal(asleep.targetFps, 0)
  console.log('PASS 3: Eco Battery caps at 30 FPS active and sleeps at 0 FPS when calm')
}
