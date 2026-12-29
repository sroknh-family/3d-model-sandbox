import * as THREE from 'three'

const MAX_TAGS = 30
const ATLAS_COLS = 6
const ATLAS_ROWS = 5
const ATLAS_W = 1024
const ATLAS_H = 512
const TAG_W = 0.62
const TAG_H = 0.165
const TAG_Y = 1.34

/**
 * Renders up to 30 floating cartoon billboard name tags in a SINGLE GPU draw call
 * using one shared 1024x512 CanvasTexture atlas (6 x 5 grid).
 * Clamps screen-space scale with distance so tags stay readable from Overview
 * and stay compact cleanly ABOVE hats/ears in close-up Teacher Walk.
 */
export class NameTagBatch {
  readonly mesh: THREE.InstancedMesh
  private canvas: HTMLCanvasElement
  private ctx: CanvasRenderingContext2D
  private texture: THREE.CanvasTexture
  private material: THREE.ShaderMaterial
  private uvOffsets = new Float32Array(MAX_TAGS * 2)
  private uvOffsetAttr: THREE.InstancedBufferAttribute
  private slotBySeat = new Map<string, number>()
  private freeSlots: number[] = []
  private dummy = new THREE.Object3D()

  constructor() {
    this.canvas = document.createElement('canvas')
    this.canvas.width = ATLAS_W
    this.canvas.height = ATLAS_H
    this.ctx = this.canvas.getContext('2d')!

    this.texture = new THREE.CanvasTexture(this.canvas)
    this.texture.colorSpace = THREE.SRGBColorSpace
    this.texture.minFilter = THREE.LinearFilter
    this.texture.magFilter = THREE.LinearFilter
    this.texture.generateMipmaps = false

    const geo = new THREE.PlaneGeometry(1, 1)
    this.uvOffsetAttr = new THREE.InstancedBufferAttribute(this.uvOffsets, 2)
    geo.setAttribute('aUvOffset', this.uvOffsetAttr)

    this.material = new THREE.ShaderMaterial({
      uniforms: {
        uMap: { value: this.texture },
        uUvScale: { value: new THREE.Vector2(1 / ATLAS_COLS, 1 / ATLAS_ROWS) },
        uSize: { value: new THREE.Vector2(TAG_W, TAG_H) },
      },
      vertexShader: /* glsl */ `
        attribute vec2 aUvOffset;
        uniform vec2 uUvScale;
        uniform vec2 uSize;
        varying vec2 vUv;
        void main() {
          vUv = aUvOffset + uv * uUvScale;
          vec4 mvCenter = modelViewMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0);
          float dist = max(1.5, -mvCenter.z);
          float clampScale = clamp(dist * 0.22, 0.34, 0.92);
          mvCenter.xy += position.xy * uSize * clampScale;
          gl_Position = projectionMatrix * mvCenter;
        }
      `,
      fragmentShader: /* glsl */ `
        uniform sampler2D uMap;
        varying vec2 vUv;
        void main() {
          vec4 tex = texture2D(uMap, vUv);
          if (tex.a < 0.05) discard;
          gl_FragColor = tex;
        }
      `,
      transparent: true,
      depthTest: false,
      depthWrite: false,
    })

    this.mesh = new THREE.InstancedMesh(geo, this.material, MAX_TAGS)
    this.mesh.frustumCulled = false
    this.mesh.renderOrder = 20
    this.mesh.name = 'name_tag_atlas'

    this.clear()
  }

  private drawCell(slot: number, seatId: string, name: string, accentHex: string): void {
    const col = slot % ATLAS_COLS
    const row = Math.floor(slot / ATLAS_COLS)
    const cellW = ATLAS_W / ATLAS_COLS
    const cellH = ATLAS_H / ATLAS_ROWS
    const x0 = col * cellW
    const y0 = row * cellH

    this.ctx.clearRect(x0, y0, cellW, cellH)

    const padX = 8
    const padY = 14
    const w = cellW - padX * 2
    const h = cellH - padY * 2
    const r = h / 2

    // Authentic sleek dark translucent Roblox Player Nameplate
    this.ctx.beginPath()
    this.ctx.roundRect(x0 + padX, y0 + padY, w, h, r)
    this.ctx.fillStyle = 'rgba(25, 27, 31, 0.88)'
    this.ctx.fill()
    this.ctx.lineWidth = 2.5
    this.ctx.strokeStyle = 'rgba(255, 255, 255, 0.22)'
    this.ctx.stroke()

    // Vibrant colored status dot on left
    this.ctx.beginPath()
    this.ctx.arc(x0 + padX + 20, y0 + cellH / 2, 6.5, 0, Math.PI * 2)
    this.ctx.fillStyle = accentHex
    this.ctx.fill()
    this.ctx.lineWidth = 1.5
    this.ctx.strokeStyle = 'rgba(255, 255, 255, 0.55)'
    this.ctx.stroke()

    this.ctx.fillStyle = '#FFFFFF'
    this.ctx.font = '700 19px "Builder Sans", "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'
    this.ctx.textAlign = 'center'
    this.ctx.textBaseline = 'middle'
    this.ctx.fillText(`${seatId} · ${name.slice(0, 8)}`, x0 + cellW / 2 + 10, y0 + cellH / 2 + 1)

    this.texture.needsUpdate = true

    this.uvOffsets[slot * 2] = col / ATLAS_COLS
    this.uvOffsets[slot * 2 + 1] = 1 - (row + 1) / ATLAS_ROWS
    this.uvOffsetAttr.needsUpdate = true
  }

  upsert(seatId: string, name: string, accentHex: string, x: number, y: number, z: number): void {
    let slot = this.slotBySeat.get(seatId)
    if (slot === undefined) {
      slot = this.freeSlots.pop()
      if (slot === undefined)
        return
      this.slotBySeat.set(seatId, slot)
    }
    this.drawCell(slot, seatId, name, accentHex)
    this.setPosition(seatId, x, y, z)
  }

  setPosition(seatId: string, x: number, y: number, z: number): void {
    const slot = this.slotBySeat.get(seatId)
    if (slot === undefined)
      return
    this.dummy.position.set(x, y + TAG_Y, z)
    this.dummy.rotation.set(0, 0, 0)
    this.dummy.scale.set(1, 1, 1)
    this.dummy.updateMatrix()
    this.mesh.setMatrixAt(slot, this.dummy.matrix)
    this.mesh.instanceMatrix.needsUpdate = true
  }

  clear(): void {
    this.slotBySeat.clear()
    this.freeSlots = []
    for (let i = MAX_TAGS - 1; i >= 0; i--)
      this.freeSlots.push(i)
    this.ctx.clearRect(0, 0, ATLAS_W, ATLAS_H)
    this.texture.needsUpdate = true
    this.dummy.position.set(0, -100, 0)
    this.dummy.scale.set(0, 0, 0)
    this.dummy.updateMatrix()
    for (let i = 0; i < MAX_TAGS; i++) {
      this.mesh.setMatrixAt(i, this.dummy.matrix)
    }
    this.mesh.instanceMatrix.needsUpdate = true
    this.mesh.count = MAX_TAGS
  }

  dispose(): void {
    this.mesh.geometry.dispose()
    this.material.dispose()
    this.texture.dispose()
  }
}
