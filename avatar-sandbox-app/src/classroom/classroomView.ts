import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import { AvatarInstance } from '../avatar/avatarInstance'
import { getCacheStats } from '../avatar/assetCache'
import { CARTOON_INK_CSS, createCartoonSkyTexture, createToonMaterial } from '../avatar/cartoonStyle'
import { getCatalogItemById } from '../avatar/catalog'
import type { AvatarLoadout } from '../avatar/types'
import {
  CLASSROOM_ACCENT_HEX,
  DEFAULT_EYE_COLOR,
  DEFAULT_HAIR_COLOR,
  DEFAULT_PANTS_COLOR,
  DEFAULT_SHIRT_COLOR,
  DEFAULT_SKIN_COLOR,
  normalizeHex,
} from '../avatar/palette'
import {
  AVATAR_SEATED_YAW,
  CHAIR_SEAT_HEIGHT,
  CLASSROOM_LAYOUT,
  DOOR_POS,
  ROOM_DEPTH,
  ROOM_WIDTH,
  type AttendanceRecord,
  type SeatDef,
} from './layout'
import { buildWalkPathToSeat, EntranceQueue, type Waypoint2D } from './pathfinder'
import { NameTagBatch } from './nameTagBatch'
import { FrameBudgetController, type PowerMode, type PowerState } from './powerController'
import {
  computeVerticalStep,
  computeWalkStep,
  ORBIT_HEIGHT_BOUNDS,
  TEACHER_EYE_Y,
  TEACHER_HEIGHT_BOUNDS,
  type JoystickVector,
} from './teacherControls'

export interface ClassroomStats {
  fps: number
  powerMode: PowerMode
  powerState: PowerState
  targetFps: number
  presentCount: number
  queuedCount: number
  walkingCount: number
  cachedFiles: number
  cachedBytes: number
  drawCalls: number
  triangles: number
}

interface WalkerEntry {
  record: AttendanceRecord
  seat: SeatDef
  avatar: AvatarInstance
  waypoints: Waypoint2D[]
  wpIndex: number
  status: 'walking' | 'sitting'
  bucket: 0 | 1
}

const WALK_SPEED = 1.45 // m/s
const TURN_SPEED = 10.0

// Harmonious pastel cartoon chair colors (Sky, Coral, Sage)
const GROUP_CHAIR_HEX = ['#58A4E8', '#F27B7B', '#56C296'] as const

function buildColoredBox(w: number, h: number, d: number, x: number, y: number, z: number, hex: string | number): THREE.BufferGeometry {
  const raw = new THREE.BoxGeometry(w, h, d)
  raw.translate(x, y, z)
  const geo = raw.index ? raw.toNonIndexed() : raw.clone()
  raw.dispose()
  const pos = geo.getAttribute('position')
  const col = new THREE.Color(hex)
  const colors = new Float32Array(pos.count * 3)
  for (let i = 0; i < pos.count; i++) {
    colors[i * 3] = col.r
    colors[i * 3 + 1] = col.g
    colors[i * 3 + 2] = col.b
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3))
  geo.deleteAttribute('uv')
  return geo
}

function createWoodFloorTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = 512
  c.height = 512
  const ctx = c.getContext('2d')!
  const planks = 4
  const ph = 512 / planks
  const tones = ['#F3D2A2', '#ECC38E', '#F5D9AF', '#E9BC84']

  for (let row = 0; row < planks; row++) {
    const y = row * ph
    const offset = (row % 2) * 256
    for (let k = -1; k <= 1; k++) {
      const x = offset + k * 256
      ctx.fillStyle = tones[(row + k + 4) % tones.length]
      ctx.fillRect(x, y, 256, ph)

      // Soft hand-painted wood grain streaks
      ctx.strokeStyle = 'rgba(176, 118, 56, 0.16)'
      ctx.lineWidth = 4
      ctx.beginPath()
      ctx.moveTo(x + 12, y + ph * 0.30)
      ctx.bezierCurveTo(x + 88, y + ph * 0.22, x + 170, y + ph * 0.40, x + 244, y + ph * 0.32)
      ctx.stroke()
      ctx.lineWidth = 3
      ctx.beginPath()
      ctx.moveTo(x + 18, y + ph * 0.72)
      ctx.bezierCurveTo(x + 92, y + ph * 0.80, x + 168, y + ph * 0.62, x + 240, y + ph * 0.70)
      ctx.stroke()

      // Cozy warm-umber ink plank seams
      ctx.strokeStyle = 'rgba(104, 65, 36, 0.42)'
      ctx.lineWidth = 4
      ctx.strokeRect(x + 2, y + 2, 252, ph - 4)
    }
  }

  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  tex.wrapS = THREE.RepeatWrapping
  tex.wrapT = THREE.RepeatWrapping
  tex.repeat.set(5, 5)
  return tex
}

function createDeskWoodTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = 256
  c.height = 128
  const ctx = c.getContext('2d')!
  ctx.fillStyle = '#F7DFB2'
  ctx.fillRect(0, 0, 256, 128)
  ctx.strokeStyle = 'rgba(181, 123, 62, 0.20)'
  ctx.lineWidth = 5
  ctx.beginPath()
  ctx.moveTo(10, 42)
  ctx.bezierCurveTo(85, 28, 170, 56, 246, 38)
  ctx.stroke()
  ctx.beginPath()
  ctx.moveTo(10, 92)
  ctx.bezierCurveTo(90, 102, 165, 78, 246, 94)
  ctx.stroke()
  // Cute pencil groove & dark brown ink border
  ctx.fillStyle = '#D9AD71'
  ctx.beginPath()
  ctx.roundRect(24, 14, 208, 10, 5)
  ctx.fill()
  ctx.strokeStyle = '#6B4226'
  ctx.lineWidth = 8
  ctx.strokeRect(4, 4, 248, 120)
  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  return tex
}

function createBeadboardTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = 256
  c.height = 256
  const ctx = c.getContext('2d')!
  ctx.fillStyle = '#C4E7DC'
  ctx.fillRect(0, 0, 256, 256)
  for (let x = 0; x < 256; x += 32) {
    ctx.fillStyle = 'rgba(72, 140, 124, 0.16)'
    ctx.fillRect(x, 0, 5, 256)
    ctx.fillStyle = 'rgba(255, 255, 255, 0.28)'
    ctx.fillRect(x + 5, 0, 3, 256)
  }
  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  tex.wrapS = THREE.RepeatWrapping
  tex.wrapT = THREE.RepeatWrapping
  tex.repeat.set(8, 1)
  return tex
}

function createChalkboardTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = 512
  c.height = 256
  const ctx = c.getContext('2d')!

  ctx.fillStyle = '#1F513D'
  ctx.fillRect(0, 0, 512, 256)

  // Hand-drawn chalk border
  ctx.strokeStyle = 'rgba(255,253,242,0.55)'
  ctx.lineWidth = 5
  ctx.setLineDash([14, 10])
  ctx.strokeRect(18, 16, 476, 224)
  ctx.setLineDash([])

  // Smiling yellow cartoon sun doodle (top-left)
  ctx.fillStyle = '#FFD166'
  ctx.beginPath()
  ctx.arc(72, 68, 22, 0, Math.PI * 2)
  ctx.fill()
  ctx.strokeStyle = '#FFD166'
  ctx.lineWidth = 4
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2
    ctx.beginPath()
    ctx.moveTo(72 + Math.cos(a) * 28, 68 + Math.sin(a) * 28)
    ctx.lineTo(72 + Math.cos(a) * 38, 68 + Math.sin(a) * 38)
    ctx.stroke()
  }
  ctx.fillStyle = '#1F513D'
  ctx.beginPath()
  ctx.arc(65, 64, 3, 0, Math.PI * 2)
  ctx.arc(79, 64, 3, 0, Math.PI * 2)
  ctx.fill()
  ctx.strokeStyle = '#1F513D'
  ctx.lineWidth = 3
  ctx.beginPath()
  ctx.arc(72, 69, 9, 0.2, Math.PI - 0.2)
  ctx.stroke()

  // Fluffy chalk cloud doodle (top-right)
  ctx.fillStyle = 'rgba(255,255,255,0.85)'
  ctx.beginPath()
  ctx.arc(416, 70, 18, 0, Math.PI * 2)
  ctx.arc(438, 62, 22, 0, Math.PI * 2)
  ctx.arc(460, 72, 16, 0, Math.PI * 2)
  ctx.fill()

  ctx.fillStyle = '#FFFDF2'
  ctx.font = '800 38px "SF Pro Rounded", ui-rounded, -apple-system, BlinkMacSystemFont, sans-serif'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText('Good Morning!', 256, 86)

  // Pastel chalk underlines
  const bars = ['#FF8FA3', '#FFD166', '#8CE99A', '#74C0FC']
  bars.forEach((hex, i) => {
    ctx.fillStyle = hex
    ctx.beginPath()
    ctx.roundRect(114 + i * 72, 118, 64, 8, 4)
    ctx.fill()
  })

  ctx.fillStyle = '#FFE8A3'
  ctx.font = '800 36px "SF Pro Rounded", ui-rounded, -apple-system, BlinkMacSystemFont, sans-serif'
  ctx.fillText('A  B  C', 152, 178)

  ctx.fillStyle = '#A7F3D0'
  ctx.font = '800 34px "SF Pro Rounded", ui-rounded, -apple-system, BlinkMacSystemFont, sans-serif'
  ctx.fillText('2 + 2 = 4', 356, 178)

  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  return tex
}

function createCorkboardTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = 256
  c.height = 160
  const ctx = c.getContext('2d')!
  ctx.fillStyle = '#D9A773'
  ctx.fillRect(0, 0, 256, 160)
  // Soft cork speckles
  for (let i = 0; i < 160; i++) {
    ctx.fillStyle = i % 2 === 0 ? 'rgba(130,82,42,0.18)' : 'rgba(255,235,205,0.22)'
    ctx.fillRect((i * 53) % 256, (i * 37) % 160, 4, 4)
  }
  ctx.strokeStyle = '#6B4226'
  ctx.lineWidth = 10
  ctx.strokeRect(5, 5, 246, 150)

  const drawNote = (x: number, y: number, w: number, h: number, rot: number, bg: string, doodle: string) => {
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.fillStyle = CARTOON_INK_CSS
    ctx.fillRect(-w / 2 + 2, -h / 2 + 3, w, h)
    ctx.fillStyle = bg
    ctx.fillRect(-w / 2, -h / 2, w, h)
    ctx.strokeStyle = CARTOON_INK_CSS
    ctx.lineWidth = 3
    ctx.strokeRect(-w / 2, -h / 2, w, h)
    // Cute masking tape strip
    ctx.fillStyle = 'rgba(255,255,255,0.75)'
    ctx.fillRect(-10, -h / 2 - 5, 20, 10)
    // Doodle icon
    ctx.fillStyle = CARTOON_INK_CSS
    ctx.font = '700 20px "SF Pro Rounded", ui-rounded, sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(doodle, 0, 4)
    ctx.restore()
  }
  drawNote(62, 54, 48, 46, -0.08, '#FFE08A', '★')
  drawNote(132, 48, 52, 44, 0.06, '#FFB3C6', '♥')
  drawNote(198, 56, 46, 48, -0.05, '#B2F2BB', '☺')
  drawNote(108, 114, 58, 40, 0.04, '#A5D8FF', 'A+')

  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  return tex
}

function createClockTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = 128
  c.height = 128
  const ctx = c.getContext('2d')!
  ctx.fillStyle = '#FFFDF7'
  ctx.beginPath()
  ctx.arc(64, 64, 56, 0, Math.PI * 2)
  ctx.fill()
  ctx.lineWidth = 10
  ctx.strokeStyle = CARTOON_INK_CSS
  ctx.stroke()
  ctx.lineWidth = 5
  ctx.strokeStyle = '#FFD166'
  ctx.beginPath()
  ctx.arc(64, 64, 49, 0, Math.PI * 2)
  ctx.stroke()

  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2
    ctx.strokeStyle = CARTOON_INK_CSS
    ctx.lineWidth = i % 3 === 0 ? 5 : 2.5
    ctx.beginPath()
    ctx.moveTo(64 + Math.cos(a) * 38, 64 + Math.sin(a) * 38)
    ctx.lineTo(64 + Math.cos(a) * 45, 64 + Math.sin(a) * 45)
    ctx.stroke()
  }
  ctx.strokeStyle = CARTOON_INK_CSS
  ctx.lineWidth = 6
  ctx.lineCap = 'round'
  ctx.beginPath()
  ctx.moveTo(64, 64)
  ctx.lineTo(40, 64)
  ctx.stroke()
  ctx.lineWidth = 4.5
  ctx.beginPath()
  ctx.moveTo(64, 64)
  ctx.lineTo(84, 38)
  ctx.stroke()
  ctx.fillStyle = '#FF6B6B'
  ctx.beginPath()
  ctx.arc(64, 64, 6, 0, Math.PI * 2)
  ctx.fill()

  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  return tex
}

function createRugTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = 256
  c.height = 128
  const ctx = c.getContext('2d')!
  // Cozy cream rug fringe border
  ctx.fillStyle = '#FFF5DD'
  ctx.beginPath()
  ctx.roundRect(0, 0, 256, 128, 22)
  ctx.fill()
  ctx.lineWidth = 8
  ctx.strokeStyle = CARTOON_INK_CSS
  ctx.stroke()
  // Warm striped pastel center
  ctx.fillStyle = '#6C47FF'
  ctx.beginPath()
  ctx.roundRect(14, 14, 228, 100, 14)
  ctx.fill()
  ctx.fillStyle = '#FFD166'
  ctx.fillRect(14, 26, 228, 10)
  ctx.fillRect(14, 92, 228, 10)
  ctx.fillStyle = '#FFFDF7'
  ctx.font = '800 32px "SF Pro Rounded", ui-rounded, -apple-system, sans-serif'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText('WELCOME!', 128, 66)
  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  return tex
}

export class Classroom3DView {
  private container: HTMLElement
  private renderer: THREE.WebGLRenderer
  private scene: THREE.Scene
  private camera: THREE.PerspectiveCamera
  private controls: OrbitControls
  private seatMap = new Map<string, SeatDef>()
  private avatars = new Map<string, WalkerEntry>() // keyed by seatId
  private queuedSeats = new Set<string>()
  private queue = new EntranceQueue<AttendanceRecord>(0.95)
  private nameTags = new NameTagBatch()
  private power: FrameBudgetController
  private extraDecorGroup = new THREE.Group()
  private rafId = 0
  private disposed = false
  private lastTickMs = performance.now()
  private fpsFrames = 0
  private currentFps = 0
  private currentPowerState: PowerState = 'active'
  private currentTargetFps = 120
  private lastStatEmitMs = performance.now()
  private animParity = 0
  private bucketCounter = 0
  private walkMode = false
  private teacherYaw = Math.PI
  private teacherPitch = -0.14
  private teacherHeight = TEACHER_EYE_Y
  private verticalInput = 0
  private joyVec: JoystickVector = { x: 0, y: 0 }
  private keysDown = new Set<string>()
  private lookPointerId: number | null = null
  private lastLookX = 0
  private lastLookY = 0
  private walkBobPhase = 0
  private reducedMotion = typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
  private tmpDir = new THREE.Vector3()
  private onStats: (s: ClassroomStats) => void
  private onResizeBound: () => void
  private onVisibilityBound: () => void
  private onActivityBound: () => void
  private onControlsChangeBound: () => void
  private onLookDownBound: (e: PointerEvent) => void
  private onLookMoveBound: (e: PointerEvent) => void
  private onLookUpBound: (e: PointerEvent) => void
  private onKeyDownBound: (e: KeyboardEvent) => void
  private onKeyUpBound: (e: KeyboardEvent) => void

  constructor(container: HTMLElement, onStats: (s: ClassroomStats) => void, initialMode: PowerMode = 'smart-120') {
    this.container = container
    this.onStats = onStats
    this.power = new FrameBudgetController(initialMode)
    for (const s of CLASSROOM_LAYOUT.seats)
      this.seatMap.set(s.seatId, s)

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'low-power' })
    this.renderer.setPixelRatio(this.getTargetPixelRatio())
    this.renderer.setSize(container.clientWidth, Math.max(container.clientHeight, 1))
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.02
    container.appendChild(this.renderer.domElement)

    this.scene = new THREE.Scene()
    this.scene.background = createCartoonSkyTexture()
    this.scene.fog = new THREE.Fog(0xe8f3ff, 12.5, 24.0)

    this.camera = new THREE.PerspectiveCamera(42, container.clientWidth / Math.max(container.clientHeight, 1), 0.1, 40)
    this.camera.position.set(0.0, 5.5, 7.6)

    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.enableDamping = true
    this.controls.dampingFactor = 0.08
    this.controls.target.set(0, 0.35, 0.55)
    this.controls.minDistance = 2.6
    this.controls.maxDistance = 12.0
    this.controls.maxPolarAngle = Math.PI * 0.48
    this.controls.update()

    // Clean high-key soft-cel lighting with soft rosy bounce so all 30 students look bright & vibrant
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0xf0dde2, 1.24))
    const key = new THREE.DirectionalLight(0xfffaf0, 1.15)
    key.position.set(4.0, 7.2, 5.2)
    this.scene.add(key)
    const fill = new THREE.DirectionalLight(0xc4deff, 0.62)
    fill.position.set(-4.5, 4.0, -3.0)
    this.scene.add(fill)

    this.scene.add(this.extraDecorGroup)
    this.buildRoom()
    this.buildInstancedFurniture()
    this.scene.add(this.nameTags.mesh)
    this.applyDecorVisibility()

    this.onResizeBound = () => this.resize()
    this.onVisibilityBound = () => {
      this.power.setVisible(!document.hidden)
      if (!document.hidden)
        this.lastTickMs = performance.now()
      this.emitStats()
    }
    this.onActivityBound = () => {
      this.power.markActivity(performance.now())
    }
    this.onControlsChangeBound = () => {
      this.power.markActivity(performance.now())
    }
    this.onLookDownBound = (e: PointerEvent) => {
      if (!this.walkMode || this.lookPointerId !== null)
        return
      this.lookPointerId = e.pointerId
      this.lastLookX = e.clientX
      this.lastLookY = e.clientY
      this.power.markActivity(performance.now())
    }
    this.onLookMoveBound = (e: PointerEvent) => {
      if (!this.walkMode || e.pointerId !== this.lookPointerId)
        return
      const dx = e.clientX - this.lastLookX
      const dy = e.clientY - this.lastLookY
      this.lastLookX = e.clientX
      this.lastLookY = e.clientY
      this.teacherYaw -= dx * 0.0045
      this.teacherPitch = Math.max(-0.85, Math.min(0.45, this.teacherPitch - dy * 0.0038))
      this.camera.rotation.set(this.teacherPitch, this.teacherYaw, 0, 'YXZ')
      this.power.markActivity(performance.now())
    }
    this.onLookUpBound = (e: PointerEvent) => {
      if (e.pointerId === this.lookPointerId)
        this.lookPointerId = null
    }
    this.onKeyDownBound = (e: KeyboardEvent) => {
      const tag = (document.activeElement?.tagName ?? '').toUpperCase()
      if (tag === 'INPUT' || tag === 'TEXTAREA')
        return
      if ([
        'KeyW', 'KeyA', 'KeyS', 'KeyD',
        'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight',
        'KeyE', 'KeyQ', 'Space', 'ShiftLeft', 'ShiftRight',
      ].includes(e.code)) {
        if (e.code === 'Space' && this.walkMode)
          e.preventDefault()
        this.keysDown.add(e.code)
        this.power.markActivity(performance.now())
      }
    }
    this.onKeyUpBound = (e: KeyboardEvent) => {
      this.keysDown.delete(e.code)
    }

    window.addEventListener('resize', this.onResizeBound)
    window.addEventListener('keydown', this.onKeyDownBound)
    window.addEventListener('keyup', this.onKeyUpBound)
    document.addEventListener('visibilitychange', this.onVisibilityBound)
    this.renderer.domElement.addEventListener('pointerdown', this.onActivityBound, { passive: true })
    this.renderer.domElement.addEventListener('pointerdown', this.onLookDownBound, { passive: true })
    this.renderer.domElement.addEventListener('pointermove', this.onActivityBound, { passive: true })
    this.renderer.domElement.addEventListener('pointermove', this.onLookMoveBound, { passive: true })
    window.addEventListener('pointerup', this.onLookUpBound, { passive: true })
    window.addEventListener('pointercancel', this.onLookUpBound, { passive: true })
    this.renderer.domElement.addEventListener('wheel', this.onActivityBound, { passive: true })
    this.controls.addEventListener('change', this.onControlsChangeBound)

    this.power.markActivity(performance.now())
    this.tick()
  }

  private getTargetPixelRatio(): number {
    const mode = this.power.getMode()
    const raw = window.devicePixelRatio || 1
    if (mode === 'eco' || mode === 'max-120')
      return 1.0
    return Math.min(raw, 1.25)
  }

  private applyDecorVisibility(): void {
    const showFancy = this.power.getMode() !== 'eco'
    this.extraDecorGroup.visible = showFancy
    for (const entry of this.avatars.values()) {
      entry.avatar.setOutlineVisible(false)
    }
  }

  getPowerMode(): PowerMode {
    return this.power.getMode()
  }

  setPowerMode(mode: PowerMode): void {
    this.power.setMode(mode)
    this.renderer.setPixelRatio(this.getTargetPixelRatio())
    this.resize()
    this.applyDecorVisibility()
    this.power.markActivity(performance.now())
    this.fpsFrames = 0
    this.emitStats()
  }

  private buildRoom() {
    // Cozy warm honey-maple cartoon wood plank floor
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(ROOM_WIDTH + 0.4, ROOM_DEPTH + 0.4),
      createToonMaterial({ map: createWoodFloorTexture() }),
    )
    floor.rotation.x = -Math.PI / 2
    floor.position.set(0, 0, 0.55)
    this.scene.add(floor)

    // Beadboard sage-mint painted wainscot panels (textured separately for cozy cartoon charm)
    const beadTex = createBeadboardTexture()
    const frontBead = new THREE.Mesh(
      new THREE.PlaneGeometry(ROOM_WIDTH + 0.4, 0.82),
      createToonMaterial({ map: beadTex }),
    )
    frontBead.position.set(0, 0.41, -3.07)
    this.scene.add(frontBead)

    const leftBead = new THREE.Mesh(
      new THREE.PlaneGeometry(ROOM_DEPTH + 0.4, 0.82),
      createToonMaterial({ map: beadTex }),
    )
    leftBead.rotation.y = Math.PI / 2
    leftBead.position.set(-4.12, 0.41, 0.55)
    this.scene.add(leftBead)

    // Merge ALL static solid-color room architecture + window curtains + teacher desk into 1 draw call!
    const roomParts: THREE.BufferGeometry[] = [
      // Upper walls (warm buttercream)
      buildColoredBox(ROOM_WIDTH + 0.4, 2.25, 0.14, 0, 1.125, -3.15, 0xfff8ea),
      buildColoredBox(0.14, 2.25, ROOM_DEPTH + 0.4, -4.2, 1.125, 0.55, 0xfff8ea),
      // Warm oak chair rails & baseboards
      buildColoredBox(ROOM_WIDTH + 0.4, 0.07, 0.18, 0, 0.83, -3.14, 0xb87e48),
      buildColoredBox(0.18, 0.07, ROOM_DEPTH + 0.4, -4.19, 0.83, 0.55, 0xb87e48),
      buildColoredBox(ROOM_WIDTH + 0.4, 0.09, 0.18, 0, 0.045, -3.14, 0x8f5b30),
      // Chalkboard chunky cartoon wood frame & tray
      buildColoredBox(3.88, 1.28, 0.10, -0.2, 1.25, -3.05, 0x9b6437),
      buildColoredBox(3.64, 0.06, 0.14, -0.2, 0.65, -2.99, 0x7b4e29),
      // Warm sunny wooden door + frame + brass knob
      buildColoredBox(0.08, 1.52, 0.88, -4.10, 0.76, DOOR_POS.z, 0xf3a83b),
      buildColoredBox(0.16, 0.11, 1.04, -4.10, 1.54, DOOR_POS.z, 0x6b4226),
      buildColoredBox(0.06, 0.07, 0.07, -4.03, 0.72, DOOR_POS.z + 0.28, 0xffd166),
      // Left-wall sunlit window frame, mullions & cozy butter curtains
      buildColoredBox(0.08, 1.12, 2.28, -4.11, 1.38, 1.1, 0xfffdf7),
      buildColoredBox(0.04, 1.02, 0.06, -4.05, 1.38, 1.1, 0x9b6437),
      buildColoredBox(0.04, 0.06, 2.12, -4.05, 1.38, 1.1, 0x9b6437),
      buildColoredBox(0.08, 0.05, 2.68, -4.04, 2.02, 1.1, 0x6b4226),
      buildColoredBox(0.10, 1.22, 0.30, -4.03, 1.38, -0.10, 0xfff0c2),
      buildColoredBox(0.10, 1.22, 0.30, -4.03, 1.38, 2.30, 0xfff0c2),
      // Teacher desk (warm wood top + sage front panel)
      buildColoredBox(1.20, 0.07, 0.58, 2.25, 0.54, -2.42, 0xe8b574),
      buildColoredBox(1.08, 0.51, 0.44, 2.25, 0.255, -2.42, 0x56c296),
    ]
    const mergedRoomGeo = mergeGeometries(roomParts, false)
    for (const p of roomParts)
      p.dispose()
    if (mergedRoomGeo) {
      this.scene.add(new THREE.Mesh(mergedRoomGeo, createToonMaterial({ vertexColors: true })))
    }

    // Illustrated cartoon chalkboard
    const boardFace = new THREE.Mesh(
      new THREE.PlaneGeometry(3.6, 1.02),
      new THREE.MeshBasicMaterial({ map: createChalkboardTexture() }),
    )
    boardFace.position.set(-0.2, 1.25, -2.995)
    this.scene.add(boardFace)

    // Illustrated corkboard with pinned pastel notes & doodles (1 quad!)
    const corkFace = new THREE.Mesh(
      new THREE.PlaneGeometry(1.52, 0.94),
      new THREE.MeshBasicMaterial({ map: createCorkboardTexture() }),
    )
    corkFace.position.set(2.85, 1.32, -3.02)
    this.scene.add(corkFace)

    // Cozy woven WELCOME! rug at door
    const welcomeMat = new THREE.Mesh(
      new THREE.PlaneGeometry(0.84, 0.46),
      new THREE.MeshBasicMaterial({ map: createRugTexture() }),
    )
    welcomeMat.rotation.x = -Math.PI / 2
    welcomeMat.rotation.z = Math.PI / 2
    welcomeMat.position.set(DOOR_POS.x + 0.10, 0.004, DOOR_POS.z)
    this.scene.add(welcomeMat)

    // Sunny sky-blue window glass
    const winGlass = new THREE.Mesh(
      new THREE.PlaneGeometry(2.04, 0.92),
      new THREE.MeshBasicMaterial({ color: 0x9ce2ff }),
    )
    winGlass.rotation.y = Math.PI / 2
    winGlass.position.set(-4.065, 1.38, 1.1)
    this.scene.add(winGlass)

    // Cartoon ink-rimmed wall clock
    const clockFace = new THREE.Mesh(
      new THREE.CircleGeometry(0.27, 22),
      new THREE.MeshBasicMaterial({ map: createClockTexture() }),
    )
    clockFace.position.set(-2.95, 1.72, -3.05)
    this.scene.add(clockFace)

    // Single InstancedMesh of 11 pastel cartoon pennant bunting flags
    const pennantCount = 11
    const pennantInst = new THREE.InstancedMesh(
      new THREE.ConeGeometry(0.12, 0.26, 3),
      new THREE.MeshBasicMaterial({ color: 0xffffff }),
      pennantCount,
    )
    const dummy = new THREE.Object3D()
    const tmpColor = new THREE.Color()
    for (let i = 0; i < pennantCount; i++) {
      const t = i / (pennantCount - 1)
      dummy.position.set(-2.35 + t * 4.30, 2.02 - Math.sin(t * Math.PI) * 0.14, -2.99)
      dummy.rotation.set(0, 0, Math.PI)
      dummy.scale.set(1, 1, 0.22)
      dummy.updateMatrix()
      pennantInst.setMatrixAt(i, dummy.matrix)
      tmpColor.set(CLASSROOM_ACCENT_HEX[i % CLASSROOM_ACCENT_HEX.length])
      pennantInst.setColorAt(i, tmpColor)
    }
    pennantInst.instanceMatrix.needsUpdate = true
    if (pennantInst.instanceColor)
      pennantInst.instanceColor.needsUpdate = true
    this.scene.add(pennantInst)

    // Optional decor group (hidden automatically in Eco Battery mode)
    const chalkTrayDecor: THREE.BufferGeometry[] = [
      buildColoredBox(0.14, 0.025, 0.025, -0.70, 0.70, -2.97, 0xff8fa3),
      buildColoredBox(0.14, 0.025, 0.025, -0.48, 0.70, -2.97, 0xffd166),
      buildColoredBox(0.14, 0.025, 0.025, -0.26, 0.70, -2.97, 0xffffff),
      buildColoredBox(0.16, 0.05, 0.06, 0.32, 0.71, -2.97, 0x58a4e8),
    ]
    const mergedChalk = mergeGeometries(chalkTrayDecor, false)
    for (const g of chalkTrayDecor)
      g.dispose()
    if (mergedChalk) {
      this.extraDecorGroup.add(new THREE.Mesh(mergedChalk, createToonMaterial({ vertexColors: true })))
    }

    const sunbeam = new THREE.Mesh(
      new THREE.PlaneGeometry(3.0, 2.2),
      new THREE.MeshBasicMaterial({ color: 0xfff0b8, transparent: true, opacity: 0.16, depthWrite: false }),
    )
    sunbeam.rotation.x = -Math.PI / 2
    sunbeam.position.set(-2.30, 0.005, 1.1)
    this.extraDecorGroup.add(sunbeam)

    // Cute cartoon terracotta potted plant merged into 1 draw call
    const colorize = (raw: THREE.BufferGeometry, hex: number) => {
      const g = raw.index ? raw.toNonIndexed() : raw.clone()
      raw.dispose()
      const p = g.getAttribute('position')
      const c = new THREE.Color(hex)
      const arr = new Float32Array(p.count * 3)
      for (let i = 0; i < p.count; i++) {
        arr[i * 3] = c.r
        arr[i * 3 + 1] = c.g
        arr[i * 3 + 2] = c.b
      }
      g.setAttribute('color', new THREE.BufferAttribute(arr, 3))
      g.deleteAttribute('uv')
      return g
    }
    const potGeo = new THREE.CylinderGeometry(0.18, 0.13, 0.28, 10)
    potGeo.translate(-3.55, 0.14, -2.82)
    const bush1Geo = new THREE.DodecahedronGeometry(0.24, 0)
    bush1Geo.translate(-3.55, 0.44, -2.82)
    const bush2Geo = new THREE.DodecahedronGeometry(0.17, 0)
    bush2Geo.translate(-3.44, 0.56, -2.76)
    const plantParts = [colorize(potGeo, 0xe07a5f), colorize(bush1Geo, 0x56c296), colorize(bush2Geo, 0x2ec4b6)]
    const mergedPlant = mergeGeometries(plantParts, false)
    for (const g of plantParts)
      g.dispose()
    if (mergedPlant) {
      this.extraDecorGroup.add(new THREE.Mesh(mergedPlant, createToonMaterial({ vertexColors: true })))
    }
  }

  private buildInstancedFurniture() {
    const desks = CLASSROOM_LAYOUT.desks
    const seats = CLASSROOM_LAYOUT.seats
    const dummy = new THREE.Object3D()
    const color = new THREE.Color()

    const deskTopInst = new THREE.InstancedMesh(
      new THREE.BoxGeometry(1.24, 0.048, 0.44),
      createToonMaterial({ map: createDeskWoodTexture() }),
      desks.length,
    )
    const deskPanelInst = new THREE.InstancedMesh(
      new THREE.BoxGeometry(1.12, 0.16, 0.03),
      createToonMaterial({ color: 0xffffff }),
      desks.length,
    )
    const deskLegInst = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.048, 0.46, 0.048),
      createToonMaterial({ color: 0x3f3654 }),
      desks.length * 4,
    )
    const deskShadowInst = new THREE.InstancedMesh(
      new THREE.PlaneGeometry(1.28, 0.48),
      new THREE.MeshBasicMaterial({ color: 0x4a311f, transparent: true, opacity: 0.10, depthWrite: false }),
      desks.length,
    )

    let legIdx = 0
    desks.forEach((d, i) => {
      dummy.position.set(d.x, d.height, d.z)
      dummy.rotation.set(0, 0, 0)
      dummy.scale.set(1, 1, 1)
      dummy.updateMatrix()
      deskTopInst.setMatrixAt(i, dummy.matrix)

      dummy.position.set(d.x, d.height - 0.12, d.z - d.depth * 0.38)
      dummy.updateMatrix()
      deskPanelInst.setMatrixAt(i, dummy.matrix)
      color.set(GROUP_CHAIR_HEX[d.group % GROUP_CHAIR_HEX.length])
      deskPanelInst.setColorAt(i, color)

      dummy.position.set(d.x, 0.001, d.z)
      dummy.rotation.set(-Math.PI / 2, 0, 0)
      dummy.updateMatrix()
      deskShadowInst.setMatrixAt(i, dummy.matrix)
      dummy.rotation.set(0, 0, 0)

      for (const lx of [-d.width * 0.45, d.width * 0.45]) {
        for (const lz of [-d.depth * 0.40, d.depth * 0.40]) {
          dummy.position.set(d.x + lx, 0.23, d.z + lz)
          dummy.updateMatrix()
          deskLegInst.setMatrixAt(legIdx++, dummy.matrix)
        }
      }
    })
    deskTopInst.instanceMatrix.needsUpdate = true
    deskPanelInst.instanceMatrix.needsUpdate = true
    if (deskPanelInst.instanceColor)
      deskPanelInst.instanceColor.needsUpdate = true
    deskLegInst.instanceMatrix.needsUpdate = true
    deskShadowInst.instanceMatrix.needsUpdate = true
    this.scene.add(deskTopInst, deskPanelInst, deskLegInst, deskShadowInst)

    const chairSeatInst = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.32, 0.04, 0.30),
      createToonMaterial({ color: 0xffffff }),
      seats.length,
    )
    const chairBackInst = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.32, 0.15, 0.036),
      createToonMaterial({ color: 0xffffff }),
      seats.length,
    )
    const chairPostInst = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.026, 0.26, 0.026),
      createToonMaterial({ color: 0x3f3654 }),
      seats.length * 2,
    )
    const chairLegInst = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.032, CHAIR_SEAT_HEIGHT - 0.02, 0.032),
      createToonMaterial({ color: 0x3f3654 }),
      seats.length * 4,
    )
    const shadowInst = new THREE.InstancedMesh(
      new THREE.CircleGeometry(0.24, 12),
      new THREE.MeshBasicMaterial({ color: 0x4a311f, transparent: true, opacity: 0.14, depthWrite: false }),
      seats.length,
    )
    const notebookInst = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.22, 0.022, 0.16),
      createToonMaterial({ color: 0xffffff }),
      seats.length,
    )

    let postIdx = 0
    let cLegIdx = 0
    seats.forEach((s, i) => {
      color.set(GROUP_CHAIR_HEX[s.deskGroup % GROUP_CHAIR_HEX.length])

      dummy.position.set(s.x, CHAIR_SEAT_HEIGHT, s.z)
      dummy.rotation.set(0, 0, 0)
      dummy.scale.set(1, 1, 1)
      dummy.updateMatrix()
      chairSeatInst.setMatrixAt(i, dummy.matrix)
      chairSeatInst.setColorAt(i, color)

      dummy.position.set(s.x, CHAIR_SEAT_HEIGHT + 0.23, s.z + 0.14)
      dummy.updateMatrix()
      chairBackInst.setMatrixAt(i, dummy.matrix)
      chairBackInst.setColorAt(i, color)

      for (const lx of [-0.13, 0.13]) {
        dummy.position.set(s.x + lx, CHAIR_SEAT_HEIGHT + 0.13, s.z + 0.14)
        dummy.updateMatrix()
        chairPostInst.setMatrixAt(postIdx++, dummy.matrix)
      }

      for (const lx of [-0.13, 0.13]) {
        for (const lz of [-0.12, 0.12]) {
          dummy.position.set(s.x + lx, (CHAIR_SEAT_HEIGHT - 0.02) * 0.5, s.z + lz)
          dummy.updateMatrix()
          chairLegInst.setMatrixAt(cLegIdx++, dummy.matrix)
        }
      }

      dummy.position.set(s.x, 0.002, s.z)
      dummy.rotation.set(-Math.PI / 2, 0, 0)
      dummy.updateMatrix()
      shadowInst.setMatrixAt(i, dummy.matrix)

      const deskZ = s.z - 0.36
      dummy.position.set(s.x, 0.514, deskZ + 0.03)
      dummy.rotation.set(0, (i % 2 === 0 ? 1 : -1) * 0.09, 0)
      dummy.updateMatrix()
      notebookInst.setMatrixAt(i, dummy.matrix)
      color.set(CLASSROOM_ACCENT_HEX[(i + s.row) % CLASSROOM_ACCENT_HEX.length])
      notebookInst.setColorAt(i, color)
    })

    for (const inst of [chairSeatInst, chairBackInst, chairPostInst, chairLegInst, shadowInst, notebookInst]) {
      inst.instanceMatrix.needsUpdate = true
      if (inst.instanceColor)
        inst.instanceColor.needsUpdate = true
    }
    this.scene.add(chairSeatInst, chairBackInst, chairPostInst, chairLegInst, shadowInst, notebookInst)
  }

  private async buildAvatarForRecord(record: AttendanceRecord): Promise<AvatarInstance> {
    const baseDef = getCatalogItemById(record.baseId) ?? getCatalogItemById('base_human_form') ?? getCatalogItemById('base_human')!
    const avatar = new AvatarInstance(baseDef, `stu-${record.seatId}`)
    await avatar.init()
    const shirtColor = normalizeHex(record.shirtColor, DEFAULT_SHIRT_COLOR)
    const pantsColor = normalizeHex(record.pantsColor, DEFAULT_PANTS_COLOR)
    const skinColor = normalizeHex(record.skinColor, DEFAULT_SKIN_COLOR)
    const hairColor = normalizeHex(record.hairColor, DEFAULT_HAIR_COLOR)
    const eyeColor = normalizeHex(record.eyeColor, DEFAULT_EYE_COLOR)
    const loadout: AvatarLoadout = record.loadout
      ? { ...record.loadout, base: baseDef.id }
      : {
          base: baseDef.id,
          shirt: record.shirtId,
          pants: record.pantsId,
        }
    await avatar.equipLoadout(loadout, getCatalogItemById, { shirtColor, pantsColor, skinColor, hairColor, eyeColor })
    // Bake ALL equipped slots + live colors into 1 PBR draw call!
    const cacheKey = [
      baseDef.id,
      skinColor,
      hairColor,
      eyeColor,
      loadout.hair ?? '',
      loadout.face ?? '',
      loadout.glasses ?? '',
      `${loadout.shirt ?? ''}:${shirtColor}`,
      `${loadout.pants ?? ''}:${pantsColor}`,
      loadout.shoes ?? '',
      loadout.hat ?? '',
    ].join('|')
    avatar.bakeToSingleMesh(cacheKey)
    avatar.setOutlineVisible(false)
    return avatar
  }

  private getBadgeAccent(record: AttendanceRecord): string {
    const s = normalizeHex(record.shirtColor, DEFAULT_SHIRT_COLOR)
    if (s === DEFAULT_SHIRT_COLOR)
      return record.baseId === 'base_cat' ? '#0FA3A3' : '#5B2CE0'
    return s
  }

  async spawnSeated(record: AttendanceRecord): Promise<void> {
    if (this.disposed || this.avatars.has(record.seatId))
      return
    const seat = this.seatMap.get(record.seatId)
    if (!seat)
      return
    const avatar = await this.buildAvatarForRecord(record)
    if (this.disposed || this.avatars.has(record.seatId)) {
      avatar.dispose()
      return
    }
    avatar.root.position.set(seat.x, 0, seat.z)
    avatar.root.rotation.y = AVATAR_SEATED_YAW
    avatar.play('sitting', 0)
    avatar.update(0)

    this.nameTags.upsert(record.seatId, record.studentName, this.getBadgeAccent(record), seat.x, 0, seat.z)
    this.scene.add(avatar.root)

    this.avatars.set(record.seatId, {
      record,
      seat,
      avatar,
      waypoints: [],
      wpIndex: 0,
      status: 'sitting',
      bucket: (this.bucketCounter++ % 2) as 0 | 1,
    })
    this.power.markActivity(performance.now())
    this.emitStats()
  }

  enqueueArrival(record: AttendanceRecord): void {
    if (this.avatars.has(record.seatId) || this.queuedSeats.has(record.seatId))
      return
    this.queuedSeats.add(record.seatId)
    this.queue.enqueue(record)
    this.power.markActivity(performance.now())
    this.emitStats()
  }

  private async launchWalker(record: AttendanceRecord): Promise<void> {
    this.queuedSeats.delete(record.seatId)
    if (this.disposed || this.avatars.has(record.seatId))
      return
    const seat = this.seatMap.get(record.seatId)
    if (!seat)
      return

    const avatar = await this.buildAvatarForRecord(record)
    if (this.disposed || this.avatars.has(record.seatId)) {
      avatar.dispose()
      return
    }

    const waypoints = buildWalkPathToSeat(seat)
    avatar.root.position.set(waypoints[0].x, 0, waypoints[0].z)
    avatar.root.rotation.y = Math.PI * 0.5
    avatar.play('walk', 0)

    this.nameTags.upsert(record.seatId, record.studentName, this.getBadgeAccent(record), waypoints[0].x, 0, waypoints[0].z)
    this.scene.add(avatar.root)

    this.avatars.set(record.seatId, {
      record,
      seat,
      avatar,
      waypoints,
      wpIndex: 1,
      status: 'walking',
      bucket: (this.bucketCounter++ % 2) as 0 | 1,
    })
    this.power.markActivity(performance.now())
    this.emitStats()
  }

  async syncBulkSeated(records: AttendanceRecord[]): Promise<void> {
    await Promise.all(records.map(r => this.spawnSeated(r)))
    this.power.markActivity(performance.now())
  }

  clearAll(): void {
    this.queue.clear()
    this.queuedSeats.clear()
    this.nameTags.clear()
    for (const entry of this.avatars.values()) {
      this.scene.remove(entry.avatar.root)
      entry.avatar.dispose()
    }
    this.avatars.clear()
    this.power.markActivity(performance.now())
    this.emitStats()
  }

  setJoystickInput(vec: JoystickVector): void {
    this.joyVec = vec
    if (Math.hypot(vec.x, vec.y) > 0.01)
      this.power.markActivity(performance.now())
  }

  setVerticalInput(v: number): void {
    this.verticalInput = Math.max(-1, Math.min(1, v))
    if (Math.abs(this.verticalInput) > 0.01)
      this.power.markActivity(performance.now())
  }

  private getCombinedVerticalInput(): number {
    let v = this.verticalInput
    if (this.keysDown.has('KeyE') || this.keysDown.has('Space'))
      v += 1
    if (this.keysDown.has('KeyQ') || this.keysDown.has('ShiftLeft') || this.keysDown.has('ShiftRight'))
      v -= 1
    return Math.max(-1, Math.min(1, v))
  }

  getWalkMode(): boolean {
    return this.walkMode
  }

  private getCombinedMoveInput(): JoystickVector {
    let x = this.joyVec.x
    let y = this.joyVec.y
    if (this.keysDown.has('KeyW') || this.keysDown.has('ArrowUp'))
      y += 1
    if (this.keysDown.has('KeyS') || this.keysDown.has('ArrowDown'))
      y -= 1
    if (this.keysDown.has('KeyD') || this.keysDown.has('ArrowRight'))
      x += 1
    if (this.keysDown.has('KeyA') || this.keysDown.has('ArrowLeft'))
      x -= 1
    const len = Math.hypot(x, y)
    if (len > 1) {
      x /= len
      y /= len
    }
    return { x, y }
  }

  private enterTeacherWalk(): void {
    this.walkMode = true
    this.lookPointerId = null
    this.controls.enabled = false
    this.teacherYaw = Math.PI // facing +Z toward all 30 students
    this.teacherPitch = -0.14
    this.teacherHeight = TEACHER_EYE_Y
    this.walkBobPhase = 0
    this.camera.position.set(0.0, TEACHER_EYE_Y, -2.05)
    this.camera.rotation.set(this.teacherPitch, this.teacherYaw, 0, 'YXZ')
  }

  setCameraPreset(preset: 'overview' | 'door' | 'front' | 'teacher'): void {
    if (preset === 'teacher') {
      this.enterTeacherWalk()
      this.power.markActivity(performance.now())
      return
    }
    this.walkMode = false
    this.lookPointerId = null
    this.controls.enabled = true
    this.camera.rotation.order = 'XYZ'
    if (preset === 'door') {
      this.camera.position.set(-5.0, 2.5, 0.2)
      this.controls.target.set(-2.6, 0.45, -1.6)
    }
    else if (preset === 'front') {
      this.camera.position.set(0.0, 2.2, -2.5)
      this.controls.target.set(0.0, 0.45, 1.2)
    }
    else {
      this.camera.position.set(0.0, 5.5, 7.6)
      this.controls.target.set(0.0, 0.35, 0.55)
    }
    this.controls.update()
    this.power.markActivity(performance.now())
  }

  resize(): void {
    if (this.disposed)
      return
    const w = this.container.clientWidth
    const h = Math.max(this.container.clientHeight, 1)
    this.camera.aspect = w / h
    this.camera.updateProjectionMatrix()
    this.renderer.setSize(w, h)
    this.power.markActivity(performance.now())
  }

  private hasActiveMotion(): boolean {
    const move = this.getCombinedMoveInput()
    if (Math.hypot(move.x, move.y) > 0.01 || Math.abs(this.getCombinedVerticalInput()) > 0.01 || this.lookPointerId !== null)
      return true
    if (this.queue.size > 0 || this.queuedSeats.size > 0)
      return true
    for (const entry of this.avatars.values()) {
      if (entry.status === 'walking' || entry.avatar.isTransitioning())
        return true
    }
    return false
  }

  private stepTeacherMovement(dt: number): void {
    const move = this.getCombinedMoveInput()
    const vInput = this.getCombinedVerticalInput()
    if (this.walkMode) {
      const step = computeWalkStep(
        { x: this.camera.position.x, z: this.camera.position.z },
        this.teacherYaw,
        move,
        2.6,
        dt,
      )
      const vStep = computeVerticalStep(this.teacherHeight, vInput, 2.2, dt, TEACHER_HEIGHT_BOUNDS)
      this.teacherHeight = vStep.y
      this.camera.position.x = step.x
      this.camera.position.z = step.z
      if (step.moved && !this.reducedMotion) {
        this.walkBobPhase += dt * 11.0
        this.camera.position.y = this.teacherHeight + Math.sin(this.walkBobPhase) * 0.022
      }
      else {
        this.camera.position.y = this.teacherHeight
      }
      this.camera.rotation.set(this.teacherPitch, this.teacherYaw, 0, 'YXZ')
      return
    }

    if (Math.hypot(move.x, move.y) > 0.01) {
      this.camera.getWorldDirection(this.tmpDir)
      const yaw = Math.atan2(-this.tmpDir.x, -this.tmpDir.z)
      const step = computeWalkStep(
        { x: this.controls.target.x, z: this.controls.target.z },
        yaw,
        move,
        3.0,
        dt,
      )
      const dx = step.x - this.controls.target.x
      const dz = step.z - this.controls.target.z
      this.controls.target.x = step.x
      this.controls.target.z = step.z
      this.camera.position.x += dx
      this.camera.position.z += dz
    }
    if (Math.abs(vInput) > 0.01) {
      this.camera.position.y = computeVerticalStep(this.camera.position.y, vInput, 3.2, dt, ORBIT_HEIGHT_BOUNDS).y
    }
    this.controls.update()
  }

  private emitStats(): void {
    const cache = getCacheStats()
    let walkingCount = 0
    for (const entry of this.avatars.values()) {
      if (entry.status === 'walking')
        walkingCount++
    }
    this.onStats({
      fps: this.currentPowerState === 'sleeping' ? 0 : this.currentFps,
      powerMode: this.power.getMode(),
      powerState: this.currentPowerState,
      targetFps: this.currentTargetFps,
      presentCount: this.avatars.size,
      queuedCount: this.queue.size,
      walkingCount,
      cachedFiles: cache.cachedFiles,
      cachedBytes: cache.totalBytes,
      drawCalls: this.renderer.info.render.calls,
      triangles: this.renderer.info.render.triangles,
    })
  }

  private stepWalkers(dt: number, isActiveBurst: boolean): void {
    const parity = this.animParity & 1
    this.animParity++

    for (const entry of this.avatars.values()) {
      if (entry.status === 'walking' || entry.avatar.isTransitioning()) {
        entry.avatar.update(dt)
      }
      else if (isActiveBurst) {
        // Stagger seated skeleton updates in 2 buckets during high-Hz bursts
        if (entry.bucket === parity)
          entry.avatar.update(Math.min(dt * 2, 0.1))
      }
      else {
        entry.avatar.update(dt)
      }

      if (entry.status !== 'walking')
        continue

      const target = entry.waypoints[entry.wpIndex]
      const pos = entry.avatar.root.position
      const dx = target.x - pos.x
      const dz = target.z - pos.z
      const dist = Math.hypot(dx, dz)

      if (dist <= 0.04) {
        pos.x = target.x
        pos.z = target.z
        entry.wpIndex++
        if (entry.wpIndex >= entry.waypoints.length) {
          entry.avatar.root.rotation.y = AVATAR_SEATED_YAW
          entry.status = 'sitting'
          entry.avatar.play('sit_down', 0.14)
          this.power.markActivity(performance.now())
          this.emitStats()
        }
      }
      else {
        const step = Math.min(dist, WALK_SPEED * dt)
        pos.x += (dx / dist) * step
        pos.z += (dz / dist) * step
        const targetYaw = Math.atan2(dx, dz)
        let diff = targetYaw - entry.avatar.root.rotation.y
        while (diff > Math.PI) diff -= Math.PI * 2
        while (diff < -Math.PI) diff += Math.PI * 2
        entry.avatar.root.rotation.y += diff * Math.min(1, TURN_SPEED * dt)
      }
      this.nameTags.setPosition(entry.record.seatId, pos.x, 0, pos.z)
    }
  }

  private tick(): void {
    if (this.disposed)
      return
    this.rafId = requestAnimationFrame(() => this.tick())

    const now = performance.now()
    const rawDtSec = Math.min((now - this.lastTickMs) / 1000, 0.1)
    const activeMotion = this.hasActiveMotion()

    // Always advance entrance queue even during calm ticks
    const nextRecord = this.queue.tick(rawDtSec)
    if (nextRecord) {
      this.power.markActivity(now)
      void this.launchWalker(nextRecord)
    }

    const decision = this.power.evaluate(now, activeMotion)
    const stateChanged = decision.state !== this.currentPowerState || decision.targetFps !== this.currentTargetFps
    this.currentPowerState = decision.state
    this.currentTargetFps = decision.targetFps

    if (decision.shouldRender) {
      const renderDt = Math.min(Math.max((now - this.lastTickMs) / 1000, 0.001), 0.1)
      this.lastTickMs = now
      this.stepWalkers(renderDt, decision.state === 'active')
      this.stepTeacherMovement(renderDt)
      this.renderer.render(this.scene, this.camera)
      this.fpsFrames++
    }
    else if (decision.state === 'sleeping') {
      this.lastTickMs = now
    }

    // Measure rendered FPS over 500ms wall-clock windows
    if (now - this.lastStatEmitMs >= 500 || stateChanged) {
      const elapsedSec = (now - this.lastStatEmitMs) / 1000
      if (elapsedSec >= 0.45) {
        this.currentFps = this.currentPowerState === 'sleeping' ? 0 : Math.round(this.fpsFrames / elapsedSec)
        this.fpsFrames = 0
        this.lastStatEmitMs = now
      }
      this.emitStats()
    }
  }

  dispose(): void {
    this.disposed = true
    cancelAnimationFrame(this.rafId)
    window.removeEventListener('resize', this.onResizeBound)
    window.removeEventListener('keydown', this.onKeyDownBound)
    window.removeEventListener('keyup', this.onKeyUpBound)
    document.removeEventListener('visibilitychange', this.onVisibilityBound)
    this.renderer.domElement.removeEventListener('pointerdown', this.onActivityBound)
    this.renderer.domElement.removeEventListener('pointerdown', this.onLookDownBound)
    this.renderer.domElement.removeEventListener('pointermove', this.onActivityBound)
    this.renderer.domElement.removeEventListener('pointermove', this.onLookMoveBound)
    window.removeEventListener('pointerup', this.onLookUpBound)
    window.removeEventListener('pointercancel', this.onLookUpBound)
    this.renderer.domElement.removeEventListener('wheel', this.onActivityBound)
    this.controls.removeEventListener('change', this.onControlsChangeBound)
    this.clearAll()
    this.nameTags.dispose()
    this.controls.dispose()
    this.renderer.dispose()
    this.renderer.domElement.remove()
  }
}
