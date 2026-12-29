import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import { AvatarInstance } from '../avatar/avatarInstance'
import type { AvatarAnimName, AvatarItemDef, AvatarLoadout, AvatarSlot } from '../avatar/types'
import { getCacheStats } from '../avatar/assetCache'

export interface EditorStats {
  cachedFiles: number
  cachedBytes: number
  drawCalls: number
  triangles: number
  hiddenRegions: number
}

let cachedStudioBg: THREE.CanvasTexture | null = null

function createRobloxStudioBackdrop(): THREE.CanvasTexture {
  if (cachedStudioBg)
    return cachedStudioBg
  const c = document.createElement('canvas')
  c.width = 512
  c.height = 512
  const ctx = c.getContext('2d')!
  const grad = ctx.createRadialGradient(256, 185, 28, 256, 256, 370)
  grad.addColorStop(0.0, '#364160')
  grad.addColorStop(0.54, '#22283A')
  grad.addColorStop(1.0, '#161A26')
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, 512, 512)
  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  cachedStudioBg = tex
  return tex
}

/**
 * Lazy-loaded dark Roblox Avatar Editor 3D stage with studded baseplate pedestal.
 * Pauses rendering automatically when the tab is hidden to protect battery life.
 */
export class AvatarEditor3DView {
  private container: HTMLElement
  private renderer: THREE.WebGLRenderer
  private scene: THREE.Scene
  private camera: THREE.PerspectiveCamera
  private controls: OrbitControls
  private avatar: AvatarInstance | null = null
  private currentAnim: AvatarAnimName = 'idle'
  private clock = new THREE.Clock()
  private rafId = 0
  private disposed = false
  private hidden = false
  private lastStatTime = 0
  private targetGoal = new THREE.Vector3(0, 0.50, 0)
  private camGoal = new THREE.Vector3(0.52, 0.98, 2.66)
  private lerpingCam = false
  private onStats: (s: EditorStats) => void
  private onResizeBound: () => void
  private onVisibilityBound: () => void
  private onControlStartBound: () => void

  constructor(container: HTMLElement, onStats: (s: EditorStats) => void) {
    this.container = container
    this.onStats = onStats

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'low-power' })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5))
    this.renderer.setSize(container.clientWidth, Math.max(container.clientHeight, 1))
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.08
    container.appendChild(this.renderer.domElement)

    this.scene = new THREE.Scene()
    this.scene.background = createRobloxStudioBackdrop()
    this.scene.fog = new THREE.Fog(0x161820, 6.2, 14.5)

    this.camera = new THREE.PerspectiveCamera(36, container.clientWidth / Math.max(container.clientHeight, 1), 0.1, 30)
    this.camera.position.copy(this.camGoal)

    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.enableDamping = true
    this.controls.dampingFactor = 0.08
    this.controls.target.copy(this.targetGoal)
    this.controls.minDistance = 0.95
    this.controls.maxDistance = 4.4
    this.controls.maxPolarAngle = Math.PI * 0.49
    this.controls.enablePan = false
    this.controls.update()

    // Bright clean Zepeto/VRoid 3-point soft-cel lighting (rosy ground bounce -> zero muddy gray chin shadows!)
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0xf2dae4, 1.32))
    const key = new THREE.DirectionalLight(0xfffaf2, 1.18)
    key.position.set(2.4, 3.6, 4.0)
    this.scene.add(key)
    const rim = new THREE.DirectionalLight(0xc2dcff, 0.72)
    rim.position.set(-2.5, 2.8, -2.6)
    this.scene.add(rim)

    this.buildStage()

    this.onResizeBound = () => this.resize()
    this.onVisibilityBound = () => {
      this.hidden = document.hidden
      if (!this.hidden)
        this.clock.getDelta()
    }
    this.onControlStartBound = () => {
      this.lerpingCam = false
    }

    window.addEventListener('resize', this.onResizeBound)
    document.addEventListener('visibilitychange', this.onVisibilityBound)
    this.controls.addEventListener('start', this.onControlStartBound)
    this.tick()
  }

  private buildStage() {
    // Dark studio floor
    const floor = new THREE.Mesh(
      new THREE.CircleGeometry(7.0, 48),
      new THREE.MeshStandardMaterial({ color: 0x191c25, roughness: 0.86, metalness: 0.08 }),
    )
    floor.rotation.x = -Math.PI / 2
    floor.position.y = -0.072
    this.scene.add(floor)

    // Sleek dark Roblox studded pedestal merged into ONE static draw call!
    const pedParts: THREE.BufferGeometry[] = []
    const baseDisc = new THREE.CylinderGeometry(0.76, 0.82, 0.072, 48)
    baseDisc.translate(0, -0.036, 0)
    pedParts.push(baseDisc.index ? baseDisc.toNonIndexed() : baseDisc)

    // Circular ring + inner grid of classic raised cylindrical Roblox baseplate studs
    for (let gx = -3; gx <= 3; gx++) {
      for (let gz = -3; gz <= 3; gz++) {
        const sx = gx * 0.21
        const sz = gz * 0.21
        const dist = Math.hypot(sx, sz)
        if (dist > 0.63)
          continue
        // Keep center clean under feet so sneakers sit flat at y = 0.000
        if (dist < 0.25)
          continue
        const stud = new THREE.CylinderGeometry(0.054, 0.058, 0.018, 14)
        stud.translate(sx, 0.008, sz)
        pedParts.push(stud.index ? stud.toNonIndexed() : stud)
      }
    }
    const mergedPed = mergeGeometries(pedParts, false)
    for (const p of pedParts)
      p.dispose()
    if (mergedPed) {
      this.scene.add(new THREE.Mesh(
        mergedPed,
        new THREE.MeshStandardMaterial({ color: 0x262a34, roughness: 0.42, metalness: 0.14 }),
      ))
    }

    // Glowing Roblox Emerald accent ring around pedestal lip
    const accentRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.77, 0.014, 10, 56),
      new THREE.MeshBasicMaterial({ color: 0x00b06f }),
    )
    accentRing.rotation.x = Math.PI / 2
    accentRing.position.y = -0.004
    this.scene.add(accentRing)

    const outerGlow = new THREE.Mesh(
      new THREE.RingGeometry(0.84, 0.90, 56),
      new THREE.MeshBasicMaterial({ color: 0x335fff, transparent: true, opacity: 0.35 }),
    )
    outerGlow.rotation.x = -Math.PI / 2
    outerGlow.position.y = -0.068
    this.scene.add(outerGlow)

    const shadow = new THREE.Mesh(
      new THREE.CircleGeometry(0.30, 24),
      new THREE.MeshBasicMaterial({ color: 0x090b10, transparent: true, opacity: 0.42, depthWrite: false }),
    )
    shadow.rotation.x = -Math.PI / 2
    shadow.position.y = 0.002
    this.scene.add(shadow)
  }

  async setBaseAndLoadout(
    baseItem: AvatarItemDef,
    loadout: AvatarLoadout,
    lookup: (id: string) => AvatarItemDef | undefined,
    colors: { shirtColor: string, pantsColor: string, skinColor?: string, hairColor?: string, eyeColor?: string },
  ): Promise<void> {
    if (this.avatar) {
      this.scene.remove(this.avatar.root)
      this.avatar.dispose()
      this.avatar = null
    }
    const next = new AvatarInstance(baseItem, 'editor_preview')
    await next.init()
    await next.equipLoadout(loadout, lookup, colors)
    if (this.disposed) {
      next.dispose()
      return
    }
    next.play(this.currentAnim, 0)
    next.refreshOutline()
    this.avatar = next
    this.scene.add(next.root)
    this.emitStats()
  }

  async updateSlot(slot: AvatarSlot, item: AvatarItemDef | null, tintHex?: string | null): Promise<void> {
    if (!this.avatar || slot === 'base')
      return
    await this.avatar.equipSlot(slot, item, tintHex)
    this.avatar.refreshOutline()
    this.emitStats()
  }

  setColor(slot: 'shirt' | 'pants', hex: string): void {
    this.avatar?.setSlotColor(slot, hex)
  }

  setAppearance(colors: { skinColor?: string | null, hairColor?: string | null, eyeColor?: string | null }): void {
    this.avatar?.setBaseAppearance(colors)
  }

  playAnim(anim: AvatarAnimName): void {
    this.currentAnim = anim
    this.avatar?.play(anim)
  }

  setCameraPreset(mode: 'full' | 'head'): void {
    if (mode === 'head') {
      this.targetGoal.set(0, 0.865, 0)
      this.camGoal.set(0.26, 0.91, 1.24)
    }
    else {
      this.targetGoal.set(0, 0.49, 0)
      this.camGoal.set(0.50, 0.96, 2.60)
    }
    this.lerpingCam = true
  }

  /** Gently frame the camera toward the active wardrobe slot while preserving free manual orbiting. */
  focusSlot(slot: AvatarSlot): void {
    if (slot === 'hair' || slot === 'face' || slot === 'glasses' || slot === 'hat') {
      this.setCameraPreset('head')
    }
    else if (slot === 'shoes') {
      this.targetGoal.set(0, 0.24, 0)
      this.camGoal.set(0.38, 0.44, 1.56)
      this.lerpingCam = true
    }
    else {
      this.setCameraPreset('full')
    }
  }

  resize(): void {
    if (this.disposed)
      return
    const w = this.container.clientWidth
    const h = Math.max(this.container.clientHeight, 1)
    this.camera.aspect = w / h
    this.camera.updateProjectionMatrix()
    this.renderer.setSize(w, h)
  }

  private emitStats(): void {
    const cache = getCacheStats()
    this.onStats({
      cachedFiles: cache.cachedFiles,
      cachedBytes: cache.totalBytes,
      drawCalls: this.renderer.info.render.calls,
      triangles: this.renderer.info.render.triangles,
      hiddenRegions: this.avatar?.getHiddenRegionNames().length ?? 0,
    })
  }

  private tick(): void {
    if (this.disposed)
      return
    this.rafId = requestAnimationFrame(() => this.tick())
    if (this.hidden)
      return

    const dt = Math.min(this.clock.getDelta(), 0.05)
    if (this.lerpingCam) {
      const k = Math.min(1, dt * 6.5)
      this.controls.target.lerp(this.targetGoal, k)
      this.camera.position.lerp(this.camGoal, k)
      if (this.camera.position.distanceTo(this.camGoal) < 0.015)
        this.lerpingCam = false
    }
    this.avatar?.update(dt)
    this.controls.update()
    this.renderer.render(this.scene, this.camera)

    this.lastStatTime += dt
    if (this.lastStatTime >= 0.5) {
      this.lastStatTime = 0
      this.emitStats()
    }
  }

  dispose(): void {
    this.disposed = true
    cancelAnimationFrame(this.rafId)
    window.removeEventListener('resize', this.onResizeBound)
    document.removeEventListener('visibilitychange', this.onVisibilityBound)
    this.controls.removeEventListener('start', this.onControlStartBound)
    if (this.avatar) {
      this.scene.remove(this.avatar.root)
      this.avatar.dispose()
      this.avatar = null
    }
    this.controls.dispose()
    this.renderer.dispose()
    this.renderer.domElement.remove()
  }
}
