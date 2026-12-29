import * as THREE from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { AvatarAnimName, AvatarItemDef, AvatarLoadout } from './types'
import { cloneCachedGltf } from './assetCache'
import { createCartoonOutlineMaterial, createSoftCelMaterial } from './cartoonStyle'
import { normalizeHex } from './palette'

// Shared bright satin/soft-cel material & geometry cache for baked classroom avatars:
// crisp VRoid/Zepeto-style clean skin & vibrant colors in 1 ultra-fast draw call per avatar!
const bakedAvatarMaterial = createSoftCelMaterial({ vertexColors: true })
const bakedOutlineMaterial = createCartoonOutlineMaterial(0.0058)
const bakedGeometryCache = new Map<string, THREE.BufferGeometry>()
const softCelMaterialCache = new Map<string, THREE.MeshToonMaterial>()

function getCachedSoftCelMaterial(
  name: string,
  color: THREE.Color,
  map: THREE.Texture | null = null,
  transparent = false,
  opacity = 1,
): THREE.MeshToonMaterial {
  const isGlint = name === 'M_HumanGlint'
  const isEyeLight = name === 'M_HumanEyeLight'
  const isSclera = name === 'M_HumanSclera'
  const emissiveTag = isGlint ? 'g' : (isEyeLight ? 'e' : (isSclera ? 's' : 'n'))
  const key = `${name}:${color.getHexString()}:${map?.uuid ?? 'none'}:${transparent ? opacity.toFixed(2) : '1'}:${emissiveTag}`
  const existing = softCelMaterialCache.get(key)
  if (existing)
    return existing
  const mat = createSoftCelMaterial({
    name,
    color: color.clone(),
    ...(map ? { map } : {}),
    ...(transparent ? { transparent: true, opacity, depthWrite: false } : {}),
    ...(isGlint
      ? { emissive: new THREE.Color(0xffffff), emissiveIntensity: 0.45 }
      : isEyeLight
        ? { emissive: color.clone(), emissiveIntensity: 0.24 }
        : isSclera
          ? { emissive: new THREE.Color(0xffffff), emissiveIntensity: 0.14 }
          : {}),
  })
  softCelMaterialCache.set(key, mat)
  return mat
}

function convertToSoftCelMaterial(orig: THREE.Material): THREE.Material {
  const std = orig as THREE.MeshStandardMaterial
  if (std.isMeshStandardMaterial || (orig as THREE.MeshToonMaterial).isMeshToonMaterial) {
    const isTransparent = Boolean(orig.transparent || (typeof orig.opacity === 'number' && orig.opacity < 0.99))
    return getCachedSoftCelMaterial(
      orig.name || 'mat',
      std.color ?? new THREE.Color(0xffffff),
      std.map ?? null,
      isTransparent,
      isTransparent ? orig.opacity : 1,
    )
  }
  return orig
}

export interface AvatarAppearanceColors {
  skinColor?: string | null
  hairColor?: string | null
  eyeColor?: string | null
}

function harmonizedLipColor(skinHex: string): THREE.Color {
  return new THREE.Color(skinHex).multiplyScalar(0.84).lerp(new THREE.Color('#D97E7A'), 0.30)
}

function harmonizedMouthLineColor(skinHex: string): THREE.Color {
  return new THREE.Color(skinHex).multiplyScalar(0.56).lerp(new THREE.Color('#8E4A4B'), 0.28)
}

function harmonizedBlushColor(skinHex: string): THREE.Color {
  return new THREE.Color(skinHex).lerp(new THREE.Color('#FF8FA0'), 0.34)
}

function luminousIrisHighlightColor(eyeHex: string): THREE.Color {
  const base = new THREE.Color(eyeHex)
  const hsl = { h: 0, s: 0, l: 0 }
  base.getHSL(hsl)
  return new THREE.Color().setHSL(hsl.h, Math.min(1, hsl.s * 1.18 + 0.12), Math.min(0.84, hsl.l + 0.30))
}

function applyAppearanceToMesh(mesh: THREE.Mesh, appearance: AvatarAppearanceColors): void {
  if (!mesh.userData.origMaterial) {
    mesh.userData.origMaterial = mesh.material
  }
  const orig = mesh.userData.origMaterial as THREE.Material | THREE.Material[]
  const skinHex = appearance.skinColor ? normalizeHex(appearance.skinColor, '') : ''
  const hairHex = appearance.hairColor ? normalizeHex(appearance.hairColor, '') : ''
  const eyeHex = appearance.eyeColor ? normalizeHex(appearance.eyeColor, '') : ''

  const remap = (m: THREE.Material): THREE.Material => {
    const std = m as THREE.MeshStandardMaterial
    if (!std.isMeshStandardMaterial && !(m as THREE.MeshToonMaterial).isMeshToonMaterial)
      return m
    if (skinHex && m.name === 'M_HumanSkin')
      return getCachedSoftCelMaterial(m.name, new THREE.Color(skinHex))
    if (skinHex && m.name === 'M_HumanLip')
      return getCachedSoftCelMaterial(m.name, harmonizedLipColor(skinHex))
    if (skinHex && m.name === 'M_HumanMouthLine')
      return getCachedSoftCelMaterial(m.name, harmonizedMouthLineColor(skinHex))
    if (skinHex && m.name === 'M_FaceBlush')
      return getCachedSoftCelMaterial(m.name, harmonizedBlushColor(skinHex))
    if (hairHex && m.name === 'M_HumanHair')
      return getCachedSoftCelMaterial(m.name, new THREE.Color(hairHex))
    if (eyeHex && m.name === 'M_HumanEye')
      return getCachedSoftCelMaterial(m.name, new THREE.Color(eyeHex))
    if (eyeHex && m.name === 'M_HumanEyeLight')
      return getCachedSoftCelMaterial(m.name, luminousIrisHighlightColor(eyeHex))
    return convertToSoftCelMaterial(m)
  }
  mesh.material = Array.isArray(orig) ? orig.map(remap) : remap(orig)
}

function tintSkinnedMeshesForSlot(
  slot: string,
  meshes: THREE.Object3D[],
  tintHex: string | null | undefined,
  appearance?: AvatarAppearanceColors,
): void {
  const isShirt = slot === 'shirt'
  const isPants = slot === 'pants'
  const cleanHex = tintHex ? normalizeHex(tintHex, '') : ''
  const skinHex = appearance?.skinColor ? normalizeHex(appearance.skinColor, '') : ''
  const hairHex = appearance?.hairColor ? normalizeHex(appearance.hairColor, '') : ''
  const eyeHex = appearance?.eyeColor ? normalizeHex(appearance.eyeColor, '') : ''

  for (const obj of meshes) {
    const mesh = obj as THREE.Mesh
    if (!mesh.isMesh)
      continue
    if (!mesh.userData.origMaterial) {
      mesh.userData.origMaterial = mesh.material
    }
    const orig = mesh.userData.origMaterial as THREE.Material | THREE.Material[]
    const remap = (m: THREE.Material): THREE.Material => {
      const std = m as THREE.MeshStandardMaterial
      const baseColor = (std.isMeshStandardMaterial || (m as THREE.MeshToonMaterial).isMeshToonMaterial)
        ? std.color
        : null
      if (!baseColor)
        return m
      if (cleanHex && isShirt && m.name === 'M_ShirtWhite') {
        return getCachedSoftCelMaterial(m.name, new THREE.Color(cleanHex))
      }
      if (cleanHex && isPants && m.name === 'M_PantsNavy') {
        return getCachedSoftCelMaterial(m.name, new THREE.Color(cleanHex))
      }
      if (cleanHex && isPants && m.name === 'M_PantsWaist') {
        return getCachedSoftCelMaterial(m.name, new THREE.Color(cleanHex).multiplyScalar(0.76))
      }
      if (skinHex && m.name === 'M_HumanSkin') {
        return getCachedSoftCelMaterial(m.name, new THREE.Color(skinHex))
      }
      if (skinHex && m.name === 'M_HumanLip') {
        return getCachedSoftCelMaterial(m.name, harmonizedLipColor(skinHex))
      }
      if (skinHex && m.name === 'M_HumanMouthLine') {
        return getCachedSoftCelMaterial(m.name, harmonizedMouthLineColor(skinHex))
      }
      if (skinHex && m.name === 'M_FaceBlush') {
        return getCachedSoftCelMaterial(m.name, harmonizedBlushColor(skinHex))
      }
      if (hairHex && m.name === 'M_HumanHair') {
        return getCachedSoftCelMaterial(m.name, new THREE.Color(hairHex))
      }
      if (eyeHex && m.name === 'M_HumanEye') {
        return getCachedSoftCelMaterial(m.name, new THREE.Color(eyeHex))
      }
      if (eyeHex && m.name === 'M_HumanEyeLight') {
        return getCachedSoftCelMaterial(m.name, luminousIrisHighlightColor(eyeHex))
      }
      return convertToSoftCelMaterial(m)
    }
    mesh.material = Array.isArray(orig) ? orig.map(remap) : remap(orig)
  }
}

function isVisibleInHierarchy(obj: THREE.Object3D, stopAt: THREE.Object3D): boolean {
  let cur: THREE.Object3D | null = obj
  while (cur) {
    if (!cur.visible)
      return false
    if (cur === stopAt)
      break
    cur = cur.parent
  }
  return true
}

function isTinyDecalMesh(obj: THREE.Object3D): boolean {
  let cur: THREE.Object3D | null = obj
  while (cur) {
    if (cur.name.startsWith('face_'))
      return true
    cur = cur.parent
  }
  return false
}

function prepareBakedSubGeometry(
  srcGeo: THREE.BufferGeometry,
  mat: THREE.Material,
  origSkeleton: THREE.Skeleton,
  canonicalIndexByName: Map<string, number>,
  start = 0,
  count = Infinity,
): THREE.BufferGeometry | null {
  const nonIdx = srcGeo.index ? srcGeo.toNonIndexed() : srcGeo.clone()
  const posAttr = nonIdx.getAttribute('position')
  const normAttr = nonIdx.getAttribute('normal')
  const skinIdxAttr = nonIdx.getAttribute('skinIndex')
  const skinWAttr = nonIdx.getAttribute('skinWeight')
  if (!posAttr || !normAttr || !skinIdxAttr || !skinWAttr) {
    nonIdx.dispose()
    return null
  }

  const totalVerts = posAttr.count
  const s = Math.max(0, start)
  const c = Number.isFinite(count) ? Math.min(count, totalVerts - s) : totalVerts - s
  if (c <= 0) {
    nonIdx.dispose()
    return null
  }

  const out = new THREE.BufferGeometry()
  const posArr = new Float32Array(c * 3)
  const normArr = new Float32Array(c * 3)
  const idxArr = new Uint16Array(c * 4)
  const wArr = new Float32Array(c * 4)
  const colArr = new Float32Array(c * 3)

  const col = (mat as THREE.MeshStandardMaterial).color ?? new THREE.Color(0xffffff)
  const cr = col.r
  const cg = col.g
  const cb = col.b

  const remap = new Uint16Array(origSkeleton.bones.length)
  for (let i = 0; i < origSkeleton.bones.length; i++) {
    remap[i] = canonicalIndexByName.get(origSkeleton.bones[i].name) ?? 0
  }

  for (let i = 0; i < c; i++) {
    const vi = s + i
    posArr[i * 3] = posAttr.getX(vi)
    posArr[i * 3 + 1] = posAttr.getY(vi)
    posArr[i * 3 + 2] = posAttr.getZ(vi)

    normArr[i * 3] = normAttr.getX(vi)
    normArr[i * 3 + 1] = normAttr.getY(vi)
    normArr[i * 3 + 2] = normAttr.getZ(vi)

    const j0 = skinIdxAttr.getX(vi)
    const j1 = skinIdxAttr.getY(vi)
    const j2 = skinIdxAttr.getZ(vi)
    const j3 = skinIdxAttr.getW(vi)
    idxArr[i * 4] = remap[j0] ?? 0
    idxArr[i * 4 + 1] = remap[j1] ?? 0
    idxArr[i * 4 + 2] = remap[j2] ?? 0
    idxArr[i * 4 + 3] = remap[j3] ?? 0

    wArr[i * 4] = skinWAttr.getX(vi)
    wArr[i * 4 + 1] = skinWAttr.getY(vi)
    wArr[i * 4 + 2] = skinWAttr.getZ(vi)
    wArr[i * 4 + 3] = skinWAttr.getW(vi)

    colArr[i * 3] = cr
    colArr[i * 3 + 1] = cg
    colArr[i * 3 + 2] = cb
  }

  out.setAttribute('position', new THREE.BufferAttribute(posArr, 3))
  out.setAttribute('normal', new THREE.BufferAttribute(normArr, 3))
  out.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(idxArr, 4))
  out.setAttribute('skinWeight', new THREE.BufferAttribute(wArr, 4))
  out.setAttribute('color', new THREE.BufferAttribute(colArr, 3))
  nonIdx.dispose()
  return out
}

/**
 * One rigged low-poly avatar bound to the shared 22-bone SharedRig skeleton.
 * Renders with crisp 3-band cel-shading (`MeshToonMaterial`) and skinned dark plum-indigo
 * cartoon ink outlines (`BackSide` hull extrusion).
 */
export class AvatarInstance {
  readonly root = new THREE.Group()
  readonly baseItem: AvatarItemDef
  private model: THREE.Object3D | null = null
  private mixer: THREE.AnimationMixer | null = null
  private actions = new Map<string, THREE.AnimationAction>()
  private currentAction: THREE.AnimationAction | null = null
  private baseBoneMap = new Map<string, THREE.Bone>()
  private bodyRegions = new Map<string, THREE.Object3D>()
  private baseMeshes: THREE.Mesh[] = []
  private equippedObjects = new Map<string, THREE.Object3D[]>()
  private equippedItems = new Map<string, AvatarItemDef>()
  private appearance: AvatarAppearanceColors = {}
  private slotColors: { shirtColor?: string | null, pantsColor?: string | null } = {}
  private bakedMesh: THREE.SkinnedMesh | null = null
  private outlineMesh: THREE.SkinnedMesh | null = null
  private outlineVisible = false
  private onFinishListener: ((e: { action: THREE.AnimationAction }) => void) | null = null
  private ready = false
  private currentAnim: AvatarAnimName = 'idle'

  constructor(baseItem: AvatarItemDef, name?: string) {
    this.baseItem = baseItem
    this.root.name = name ?? baseItem.id
  }

  async init(): Promise<void> {
    const { scene, animations } = await cloneCachedGltf(this.baseItem.file)
    this.model = scene
    this.root.add(scene)

    scene.traverse((obj) => {
      if ((obj as THREE.Bone).isBone) {
        this.baseBoneMap.set(obj.name, obj as THREE.Bone)
      }
      if (obj.name.startsWith('region_')) {
        this.bodyRegions.set(obj.name, obj)
      }
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh
        mesh.castShadow = false
        mesh.receiveShadow = false
        mesh.frustumCulled = true
        mesh.userData.origMaterial = mesh.material
        mesh.material = Array.isArray(mesh.material)
          ? mesh.material.map(convertToSoftCelMaterial)
          : convertToSoftCelMaterial(mesh.material)
        this.baseMeshes.push(mesh)
      }
    })

    this.mixer = new THREE.AnimationMixer(scene)
    for (const clip of animations) {
      const action = this.mixer.clipAction(clip)
      if (clip.name === 'sit_down') {
        action.setLoop(THREE.LoopOnce, 1)
        action.clampWhenFinished = true
      }
      else {
        action.setLoop(THREE.LoopRepeat, Infinity)
      }
      this.actions.set(clip.name, action)
    }

    this.onFinishListener = (e) => {
      const sitDown = this.actions.get('sit_down')
      if (sitDown && e.action === sitDown) {
        this.play('sitting', 0.14)
      }
    }
    this.mixer.addEventListener('finished', this.onFinishListener)

    this.ready = true
    this.play(this.currentAnim, 0)
  }

  get isReady(): boolean {
    return this.ready
  }

  async equipSlot(slot: string, item: AvatarItemDef | null, tintHex?: string | null): Promise<void> {
    const prev = this.equippedObjects.get(slot)
    if (prev) {
      for (const obj of prev) {
        obj.parent?.remove(obj)
      }
      this.equippedObjects.delete(slot)
    }
    this.equippedItems.delete(slot)

    if (!item || item.slot === 'base') {
      this.refreshHiddenRegions()
      return
    }

    if (!this.model)
      await this.init()

    const { scene } = await cloneCachedGltf(item.file)
    const added: THREE.Object3D[] = []
    const toAttach: THREE.SkinnedMesh[] = []

    scene.traverse((obj) => {
      if ((obj as THREE.SkinnedMesh).isSkinnedMesh) {
        toAttach.push(obj as THREE.SkinnedMesh)
      }
    })

    for (const skinned of toAttach) {
      const origSkel = skinned.skeleton
      const matchedBones: THREE.Bone[] = []
      const matchedInverses: THREE.Matrix4[] = []
      for (let i = 0; i < origSkel.bones.length; i++) {
        const boneName = origSkel.bones[i].name
        const targetBone = this.baseBoneMap.get(boneName)
        if (targetBone) {
          matchedBones.push(targetBone)
          matchedInverses.push(origSkel.boneInverses[i].clone())
        }
        else {
          matchedBones.push(origSkel.bones[i])
          matchedInverses.push(origSkel.boneInverses[i].clone())
        }
      }
      const newSkel = new THREE.Skeleton(matchedBones, matchedInverses)
      if (item.animalEarOffset && this.baseItem.hasAnimalEars) {
        const [ox, oy, oz] = item.animalEarOffset
        const shiftedGeo = skinned.geometry.clone()
        shiftedGeo.translate(ox, oy, oz)
        skinned.geometry = shiftedGeo
      }
      skinned.bind(newSkel, skinned.bindMatrix.clone())
      skinned.frustumCulled = false
      this.model!.add(skinned)
      added.push(skinned)
    }

    if (slot === 'shirt')
      this.slotColors.shirtColor = tintHex
    if (slot === 'pants')
      this.slotColors.pantsColor = tintHex
    tintSkinnedMeshesForSlot(slot, added, tintHex, this.appearance)
    this.equippedObjects.set(slot, added)
    this.equippedItems.set(slot, item)
    this.refreshHiddenRegions()
  }

  async equipLoadout(
    loadout: AvatarLoadout,
    lookup: (id: string) => AvatarItemDef | undefined,
    colors?: { shirtColor?: string | null, pantsColor?: string | null, skinColor?: string | null, hairColor?: string | null, eyeColor?: string | null },
  ): Promise<void> {
    if (colors) {
      this.slotColors = { shirtColor: colors.shirtColor, pantsColor: colors.pantsColor }
      this.appearance = {
        skinColor: colors.skinColor ?? this.appearance.skinColor,
        hairColor: colors.hairColor ?? this.appearance.hairColor,
        eyeColor: colors.eyeColor ?? this.appearance.eyeColor,
      }
      this.applyBaseAppearance()
    }
    const slots: (keyof AvatarLoadout)[] = ['hair', 'face', 'glasses', 'shirt', 'pants', 'shoes', 'hat']
    await Promise.all(slots.map((slot) => {
      const id = loadout[slot]
      const item = id ? (lookup(id) ?? null) : null
      const tint = slot === 'shirt' ? colors?.shirtColor : (slot === 'pants' ? colors?.pantsColor : null)
      return this.equipSlot(slot, item, tint)
    }))
  }

  setSlotColor(slot: 'shirt' | 'pants', tintHex: string | null): void {
    if (slot === 'shirt')
      this.slotColors.shirtColor = tintHex
    else
      this.slotColors.pantsColor = tintHex
    const objs = this.equippedObjects.get(slot)
    if (!objs)
      return
    tintSkinnedMeshesForSlot(slot, objs, tintHex, this.appearance)
  }

  setBaseAppearance(colors: AvatarAppearanceColors): void {
    if (colors.skinColor !== undefined)
      this.appearance.skinColor = colors.skinColor
    if (colors.hairColor !== undefined)
      this.appearance.hairColor = colors.hairColor
    if (colors.eyeColor !== undefined)
      this.appearance.eyeColor = colors.eyeColor
    this.applyBaseAppearance()
    // Propagate live skin/hair colors to equipped continuation rings & hair GLBs
    for (const [slot, objs] of this.equippedObjects.entries()) {
      const tint = slot === 'shirt' ? this.slotColors.shirtColor : (slot === 'pants' ? this.slotColors.pantsColor : null)
      tintSkinnedMeshesForSlot(slot, objs, tint, this.appearance)
    }
  }

  private applyBaseAppearance(): void {
    for (const mesh of this.baseMeshes) {
      applyAppearanceToMesh(mesh, this.appearance)
    }
  }

  private refreshHiddenRegions(): void {
    const hidden = new Set<string>()
    for (const item of this.equippedItems.values()) {
      for (const region of item.hides ?? []) {
        hidden.add(region)
      }
    }
    for (const [name, obj] of this.bodyRegions.entries()) {
      obj.visible = !hidden.has(name)
    }
  }

  play(name: AvatarAnimName, fadeSeconds = 0.18): void {
    this.currentAnim = name
    if (!this.mixer)
      return
    const next = this.actions.get(name)
    if (!next)
      return
    if (this.currentAction === next && name !== 'sit_down')
      return

    next.reset()
    next.enabled = true
    next.setEffectiveTimeScale(1)
    next.setEffectiveWeight(1)
    if (this.currentAction && fadeSeconds > 0) {
      next.crossFadeFrom(this.currentAction, fadeSeconds, false)
    }
    next.play()
    this.currentAction = next
  }

  update(dt: number): void {
    this.mixer?.update(dt)
  }

  getHiddenRegionNames(): string[] {
    const out: string[] = []
    for (const [name, obj] of this.bodyRegions.entries()) {
      if (!obj.visible)
        out.push(name)
    }
    return out.sort()
  }

  isTransitioning(): boolean {
    return this.currentAnim === 'sit_down'
  }

  private clearOutline(): void {
    if (!this.outlineMesh)
      return
    this.outlineMesh.parent?.remove(this.outlineMesh)
    if (this.outlineMesh.userData.ownsGeo) {
      this.outlineMesh.geometry.dispose()
    }
    this.outlineMesh = null
  }

  setOutlineVisible(visible: boolean): void {
    this.outlineVisible = visible
    if (this.outlineMesh)
      this.outlineMesh.visible = visible
  }

  /**
   * Build a crisp cartoon ink silhouette mesh for unbaked avatars (Editor & Step A)
   * without hiding or mutating individual slots so colors/clothes remain live-editable.
   */
  refreshOutline(): void {
    if (!this.model || this.bakedMesh || !this.outlineVisible)
      return
    this.clearOutline()

    let refSkel: THREE.Skeleton | null = null
    const visibleSkinned: THREE.SkinnedMesh[] = []

    this.model.traverse((obj) => {
      if ((obj as THREE.SkinnedMesh).isSkinnedMesh) {
        const sm = obj as THREE.SkinnedMesh
        if (!refSkel && (sm.name.startsWith('region_') || sm.skeleton?.bones.length === 22)) {
          refSkel = sm.skeleton
        }
        if (isVisibleInHierarchy(sm, this.model!) && !isTinyDecalMesh(sm)) {
          visibleSkinned.push(sm)
        }
      }
    })

    if (!refSkel || visibleSkinned.length === 0)
      return

    const canonicalBones = (refSkel as THREE.Skeleton).bones.map(b => this.baseBoneMap.get(b.name) ?? b)
    const canonicalInverses = (refSkel as THREE.Skeleton).boneInverses.map(m => m.clone())
    const canonicalIndexByName = new Map<string, number>()
    canonicalBones.forEach((b, i) => canonicalIndexByName.set(b.name, i))

    const parts: THREE.BufferGeometry[] = []
    for (const sm of visibleSkinned) {
      const mat = Array.isArray(sm.material) ? sm.material[0] : sm.material
      if (mat.transparent)
        continue
      const prep = prepareBakedSubGeometry(sm.geometry, mat, sm.skeleton, canonicalIndexByName)
      if (prep)
        parts.push(prep)
    }
    if (parts.length === 0)
      return
    const merged = mergeGeometries(parts, false)
    for (const p of parts)
      p.dispose()
    if (!merged)
      return

    const outline = new THREE.SkinnedMesh(merged, bakedOutlineMaterial)
    outline.name = `${this.root.name}_outline`
    outline.userData.ownsGeo = true
    outline.bind(new THREE.Skeleton(canonicalBones, canonicalInverses), new THREE.Matrix4())
    outline.frustumCulled = false
    outline.visible = this.outlineVisible
    this.model.add(outline)
    this.outlineMesh = outline
  }

  /**
   * Merge all currently visible SkinnedMeshes (base + equipped clothes, excluding
   * hidden region_* body parts) into ONE vertex-colored cel-shaded SkinnedMesh
   * plus ONE shared skinned cartoon ink outline mesh bound to the same skeleton.
   */
  bakeToSingleMesh(cacheKey?: string): void {
    if (!this.model)
      return

    if (this.bakedMesh) {
      this.bakedMesh.parent?.remove(this.bakedMesh)
      this.bakedMesh = null
    }
    this.clearOutline()

    let refSkel: THREE.Skeleton | null = null
    const visibleSkinned: THREE.SkinnedMesh[] = []
    const translucentSkinned = new Set<THREE.SkinnedMesh>()
    const allMeshes: THREE.Object3D[] = []

    this.model.traverse((obj) => {
      if ((obj as THREE.SkinnedMesh).isSkinnedMesh) {
        const sm = obj as THREE.SkinnedMesh
        allMeshes.push(sm)
        if (!refSkel && (sm.name.startsWith('region_') || sm.skeleton?.bones.length === 22)) {
          refSkel = sm.skeleton
        }
        if (isVisibleInHierarchy(sm, this.model!)) {
          const mats = Array.isArray(sm.material) ? sm.material : [sm.material]
          if (mats.length === 1 && mats[0].transparent) {
            translucentSkinned.add(sm)
          }
          else {
            visibleSkinned.push(sm)
          }
        }
      }
    })

    if (!refSkel || visibleSkinned.length === 0)
      return

    const canonicalBones = (refSkel as THREE.Skeleton).bones.map(b => this.baseBoneMap.get(b.name) ?? b)
    const canonicalInverses = (refSkel as THREE.Skeleton).boneInverses.map(m => m.clone())
    const canonicalIndexByName = new Map<string, number>()
    canonicalBones.forEach((b, i) => canonicalIndexByName.set(b.name, i))

    let mergedGeo = cacheKey ? bakedGeometryCache.get(cacheKey) : undefined
    if (!mergedGeo) {
      const parts: THREE.BufferGeometry[] = []
      for (const sm of visibleSkinned) {
        const mats = Array.isArray(sm.material) ? sm.material : [sm.material]
        if (sm.geometry.groups.length > 0 && Array.isArray(sm.material)) {
          for (const g of sm.geometry.groups) {
            const mat = mats[g.materialIndex ?? 0] ?? mats[0]
            const prep = prepareBakedSubGeometry(sm.geometry, mat, sm.skeleton, canonicalIndexByName, g.start, g.count)
            if (prep)
              parts.push(prep)
          }
        }
        else {
          const prep = prepareBakedSubGeometry(sm.geometry, mats[0], sm.skeleton, canonicalIndexByName)
          if (prep)
            parts.push(prep)
        }
      }
      if (parts.length === 0)
        return
      const merged = mergeGeometries(parts, false)
      for (const p of parts)
        p.dispose()
      if (!merged)
        return
      mergedGeo = merged
      if (cacheKey)
        bakedGeometryCache.set(cacheKey, mergedGeo)
    }

    for (const m of allMeshes) {
      m.visible = translucentSkinned.has(m as THREE.SkinnedMesh)
    }

    const sharedSkel = new THREE.Skeleton(canonicalBones, canonicalInverses)
    const baked = new THREE.SkinnedMesh(mergedGeo, bakedAvatarMaterial)
    baked.name = `${this.root.name}_baked`
    baked.bind(sharedSkel, new THREE.Matrix4())
    baked.frustumCulled = false
    baked.castShadow = false
    baked.receiveShadow = false
    this.model.add(baked)
    this.bakedMesh = baked

    const outline = new THREE.SkinnedMesh(mergedGeo, bakedOutlineMaterial)
    outline.name = `${this.root.name}_outline`
    outline.userData.ownsGeo = false
    outline.bind(sharedSkel, new THREE.Matrix4())
    outline.frustumCulled = false
    outline.visible = this.outlineVisible
    this.model.add(outline)
    this.outlineMesh = outline
  }

  dispose(): void {
    if (this.mixer && this.onFinishListener) {
      this.mixer.removeEventListener('finished', this.onFinishListener)
    }
    this.mixer?.stopAllAction()
    this.clearOutline()
    if (this.bakedMesh) {
      this.bakedMesh.parent?.remove(this.bakedMesh)
      this.bakedMesh = null
    }
    for (const objs of this.equippedObjects.values()) {
      for (const o of objs)
        o.parent?.remove(o)
    }
    this.equippedObjects.clear()
    this.equippedItems.clear()
    this.root.clear()
  }
}
