import { clampJoystick, type JoystickVector } from './teacherControls'

const MAX_RADIUS_PX = 36

/**
 * Lightweight multi-touch HTML/PointerEvents virtual thumbstick (0 WebGL draw calls).
 * Captures its own pointerId so a phone user can move with the left thumb and
 * drag to look around with the right thumb simultaneously.
 */
export class VirtualJoystick {
  readonly root: HTMLDivElement
  private knob: HTMLDivElement
  private onChange: (vec: JoystickVector) => void
  private activePointerId: number | null = null
  private originX = 0
  private originY = 0
  private onDownBound: (e: PointerEvent) => void
  private onMoveBound: (e: PointerEvent) => void
  private onUpBound: (e: PointerEvent) => void

  constructor(container: HTMLElement, onChange: (vec: JoystickVector) => void) {
    this.onChange = onChange

    this.root = document.createElement('div')
    this.root.className = 'virtual-joystick'
    this.root.setAttribute('aria-label', 'Teacher movement joystick')
    this.root.innerHTML = `
      <div class="joy-base">
        <span class="joy-arrow up">▲</span>
        <span class="joy-arrow down">▼</span>
        <span class="joy-arrow left">◀</span>
        <span class="joy-arrow right">▶</span>
        <div class="joy-knob"></div>
      </div>
      <span class="joy-hint">Move</span>
    `
    this.knob = this.root.querySelector<HTMLDivElement>('.joy-knob')!
    container.appendChild(this.root)

    this.onDownBound = (e) => this.handleDown(e)
    this.onMoveBound = (e) => this.handleMove(e)
    this.onUpBound = (e) => this.handleUp(e)

    this.root.addEventListener('pointerdown', this.onDownBound)
    this.root.addEventListener('pointermove', this.onMoveBound)
    this.root.addEventListener('pointerup', this.onUpBound)
    this.root.addEventListener('pointercancel', this.onUpBound)
    this.root.addEventListener('lostpointercapture', this.onUpBound)
  }

  private handleDown(e: PointerEvent): void {
    if (this.activePointerId !== null)
      return
    e.stopPropagation()
    e.preventDefault()

    this.activePointerId = e.pointerId
    const rect = this.root.querySelector<HTMLDivElement>('.joy-base')!.getBoundingClientRect()
    this.originX = rect.left + rect.width / 2
    this.originY = rect.top + rect.height / 2
    this.root.classList.add('active')
    try {
      this.root.setPointerCapture(e.pointerId)
    }
    catch {
      // Ignore synthetic events without capture support
    }
    this.updateFromPoint(e.clientX, e.clientY)
  }

  private handleMove(e: PointerEvent): void {
    if (e.pointerId !== this.activePointerId)
      return
    e.stopPropagation()
    e.preventDefault()
    this.updateFromPoint(e.clientX, e.clientY)
  }

  private handleUp(e: PointerEvent): void {
    if (e.pointerId !== this.activePointerId)
      return
    e.stopPropagation()
    this.reset()
  }

  private updateFromPoint(clientX: number, clientY: number): void {
    const res = clampJoystick(clientX - this.originX, clientY - this.originY, MAX_RADIUS_PX)
    this.knob.style.transform = `translate3d(${res.clampedDx}px, ${res.clampedDy}px, 0)`
    this.onChange({ x: res.x, y: res.y })
  }

  reset(): void {
    this.activePointerId = null
    this.root.classList.remove('active')
    this.knob.style.transform = 'translate3d(0px, 0px, 0)'
    this.onChange({ x: 0, y: 0 })
  }

  setVisible(visible: boolean): void {
    this.root.style.display = visible ? 'flex' : 'none'
    if (!visible)
      this.reset()
  }

  dispose(): void {
    this.root.removeEventListener('pointerdown', this.onDownBound)
    this.root.removeEventListener('pointermove', this.onMoveBound)
    this.root.removeEventListener('pointerup', this.onUpBound)
    this.root.removeEventListener('pointercancel', this.onUpBound)
    this.root.removeEventListener('lostpointercapture', this.onUpBound)
    this.reset()
    this.root.remove()
  }
}

/**
 * Lightweight multi-touch holdable Up / Down height pad (0 WebGL draw calls).
 * Sits in the bottom-right corner so left thumb moves and right thumb changes height simultaneously.
 */
export class VerticalPad {
  readonly root: HTMLDivElement
  private buttons: HTMLButtonElement[]
  private onChange: (v: number) => void
  private activePointerId: number | null = null
  private activeBtn: HTMLButtonElement | null = null
  private onDownBound: (e: PointerEvent) => void
  private onUpBound: (e: PointerEvent) => void

  constructor(container: HTMLElement, onChange: (v: number) => void) {
    this.onChange = onChange

    this.root = document.createElement('div')
    this.root.className = 'vertical-pad'
    this.root.setAttribute('aria-label', 'Camera height controls')
    this.root.innerHTML = `
      <button type="button" class="vpad-btn" data-dir="1" aria-label="Move camera up">▲</button>
      <button type="button" class="vpad-btn" data-dir="-1" aria-label="Move camera down">▼</button>
      <span class="joy-hint">Up / Down</span>
    `
    this.buttons = Array.from(this.root.querySelectorAll<HTMLButtonElement>('.vpad-btn'))
    container.appendChild(this.root)

    this.onDownBound = (e) => this.handleDown(e)
    this.onUpBound = (e) => this.handleUp(e)

    for (const btn of this.buttons) {
      btn.addEventListener('pointerdown', this.onDownBound)
      btn.addEventListener('pointerup', this.onUpBound)
      btn.addEventListener('pointercancel', this.onUpBound)
      btn.addEventListener('lostpointercapture', this.onUpBound)
    }
  }

  private handleDown(e: PointerEvent): void {
    if (this.activePointerId !== null)
      return
    const btn = e.currentTarget as HTMLButtonElement
    e.stopPropagation()
    e.preventDefault()

    this.activePointerId = e.pointerId
    this.activeBtn = btn
    btn.classList.add('active')
    try {
      btn.setPointerCapture(e.pointerId)
    }
    catch {
      // Ignore synthetic events without capture support
    }
    this.onChange(Number(btn.dataset.dir) || 0)
  }

  private handleUp(e: PointerEvent): void {
    if (e.pointerId !== this.activePointerId)
      return
    e.stopPropagation()
    this.reset()
  }

  reset(): void {
    this.activePointerId = null
    if (this.activeBtn) {
      this.activeBtn.classList.remove('active')
      this.activeBtn = null
    }
    this.onChange(0)
  }

  setVisible(visible: boolean): void {
    this.root.style.display = visible ? 'flex' : 'none'
    if (!visible)
      this.reset()
  }

  dispose(): void {
    for (const btn of this.buttons) {
      btn.removeEventListener('pointerdown', this.onDownBound)
      btn.removeEventListener('pointerup', this.onUpBound)
      btn.removeEventListener('pointercancel', this.onUpBound)
      btn.removeEventListener('lostpointercapture', this.onUpBound)
    }
    this.reset()
    this.root.remove()
  }
}
