export type PowerMode = 'smart-120' | 'max-120' | 'eco'
export type PowerState = 'active' | 'idle' | 'sleeping'

export interface FrameBudgetDecision {
  shouldRender: boolean
  state: PowerState
  targetFps: number
}

const BURST_WINDOW_MS = 650
const IDLE_INTERVAL_MS = 64 // ~15 FPS when calm in Smart 120Hz
const ECO_ACTIVE_INTERVAL_MS = 29 // ~30 FPS (with rAF jitter tolerance) in Eco

/**
 * Adaptive frame-rate controller:
 * - smart-120: uncapped native refresh (up to 120 FPS on 120Hz screens) during
 *              walks, transitions, or camera orbiting; drops to 15 FPS when calm.
 * - max-120:   always uncapped native refresh while tab is visible.
 * - eco:       30 FPS while moving; draws 1 settled frame then sleeps at 0% GPU.
 */
export class FrameBudgetController {
  private mode: PowerMode = 'smart-120'
  private visible = true
  private lastInteractionMs = 0
  private lastRenderMs = -Infinity
  private needsSettledFrame = true

  constructor(initialMode: PowerMode = 'smart-120') {
    this.mode = initialMode
  }

  getMode(): PowerMode {
    return this.mode
  }

  setMode(mode: PowerMode): void {
    if (this.mode === mode)
      return
    this.mode = mode
    this.needsSettledFrame = true
  }

  setVisible(visible: boolean): void {
    this.visible = visible
    if (visible)
      this.needsSettledFrame = true
  }

  markActivity(nowMs: number): void {
    this.lastInteractionMs = nowMs
    this.needsSettledFrame = true
  }

  evaluate(nowMs: number, hasActiveMotion: boolean): FrameBudgetDecision {
    if (!this.visible)
      return { shouldRender: false, state: 'sleeping', targetFps: 0 }

    const isBurst = hasActiveMotion || (nowMs - this.lastInteractionMs) < BURST_WINDOW_MS

    if (this.mode === 'max-120') {
      this.lastRenderMs = nowMs
      return { shouldRender: true, state: 'active', targetFps: 120 }
    }

    if (this.mode === 'smart-120') {
      if (isBurst) {
        this.lastRenderMs = nowMs
        this.needsSettledFrame = true
        return { shouldRender: true, state: 'active', targetFps: 120 }
      }
      if (this.needsSettledFrame || (nowMs - this.lastRenderMs) >= IDLE_INTERVAL_MS) {
        this.lastRenderMs = nowMs
        this.needsSettledFrame = false
        return { shouldRender: true, state: 'idle', targetFps: 15 }
      }
      return { shouldRender: false, state: 'idle', targetFps: 15 }
    }

    // eco mode
    if (isBurst) {
      if ((nowMs - this.lastRenderMs) >= ECO_ACTIVE_INTERVAL_MS) {
        this.lastRenderMs = nowMs
        this.needsSettledFrame = true
        return { shouldRender: true, state: 'active', targetFps: 30 }
      }
      return { shouldRender: false, state: 'active', targetFps: 30 }
    }

    if (this.needsSettledFrame) {
      this.lastRenderMs = nowMs
      this.needsSettledFrame = false
      return { shouldRender: true, state: 'sleeping', targetFps: 0 }
    }
    return { shouldRender: false, state: 'sleeping', targetFps: 0 }
  }
}
