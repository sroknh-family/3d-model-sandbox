import * as THREE from 'three'

/** Warm dark plum-indigo cartoon ink (richer and friendlier than harsh dead black). */
export const CARTOON_INK_HEX = 0x2b2238
export const CARTOON_INK_CSS = '#2B2238'

let cachedGradientMap: THREE.DataTexture | null = null
let cachedSoftCelGradientMap: THREE.DataTexture | null = null
let cachedSkyTexture: THREE.CanvasTexture | null = null
const outlineMatCache = new Map<string, THREE.MeshBasicMaterial>()

/**
 * 4-step cel-shading gradient map: cozy soft shadow, bright midtone, wide sunny highlight.
 */
export function getToonGradientMap(): THREE.DataTexture {
  if (cachedGradientMap)
    return cachedGradientMap
  const steps = new Uint8Array([
    168, 168, 168, 255,
    222, 222, 222, 255,
    255, 255, 255, 255,
    255, 255, 255, 255,
  ])
  const tex = new THREE.DataTexture(steps, 4, 1, THREE.RGBAFormat)
  tex.minFilter = THREE.NearestFilter
  tex.magFilter = THREE.NearestFilter
  tex.generateMipmaps = false
  tex.needsUpdate = true
  cachedGradientMap = tex
  return tex
}

/**
 * Bright high-key 8-step satin/soft-cel gradient map (Zepeto / VRoid / Genshin look):
 * keeps skin and vibrant outfits luminous and clean with zero muddy gray shadows.
 */
export function getSoftCelGradientMap(): THREE.DataTexture {
  if (cachedSoftCelGradientMap)
    return cachedSoftCelGradientMap
  const steps = new Uint8Array([
    206, 200, 206, 255,
    218, 214, 219, 255,
    230, 228, 232, 255,
    240, 239, 242, 255,
    248, 248, 249, 255,
    253, 253, 254, 255,
    255, 255, 255, 255,
    255, 255, 255, 255,
  ])
  const tex = new THREE.DataTexture(steps, 8, 1, THREE.RGBAFormat)
  tex.minFilter = THREE.LinearFilter
  tex.magFilter = THREE.LinearFilter
  tex.generateMipmaps = false
  tex.needsUpdate = true
  cachedSoftCelGradientMap = tex
  return tex
}

/** Create a clean bright satin / soft-cel material for Zepeto/VRoid-style avatars. */
export function createSoftCelMaterial(params: THREE.MeshToonMaterialParameters = {}): THREE.MeshToonMaterial {
  return new THREE.MeshToonMaterial({
    gradientMap: getSoftCelGradientMap(),
    ...params,
  })
}

/** Create a cheerful 3-band stylized cartoon toon material. */
export function createToonMaterial(params: THREE.MeshToonMaterialParameters = {}): THREE.MeshToonMaterial {
  return new THREE.MeshToonMaterial({
    gradientMap: getToonGradientMap(),
    ...params,
  })
}

/**
 * Inverted-hull cartoon ink outline material that supports BOTH static meshes
 * and skeletal-skinned avatars in object space (verified for Three.js r175).
 */
export function createCartoonOutlineMaterial(thickness = 0.0072, color = CARTOON_INK_HEX): THREE.MeshBasicMaterial {
  const key = `${thickness.toFixed(4)}:${color}`
  const existing = outlineMatCache.get(key)
  if (existing)
    return existing

  const mat = new THREE.MeshBasicMaterial({
    color,
    side: THREE.BackSide,
    polygonOffset: true,
    polygonOffsetFactor: 1,
    polygonOffsetUnits: 1,
  })
  mat.customProgramCacheKey = () => `cartoon-outline-${key}`
  mat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader.replace(
      '#include <skinning_vertex>',
      /* glsl */ `
      #include <skinning_vertex>
      #ifdef USE_SKINNING
        vec3 _outN = length(objectNormal) > 1e-5 ? normalize(objectNormal) : vec3(0.0, 1.0, 0.0);
        transformed += _outN * ${thickness.toFixed(4)};
      #else
        vec3 _outN = length(normal) > 1e-5 ? normalize(normal) : vec3(0.0, 1.0, 0.0);
        transformed += _outN * ${thickness.toFixed(4)};
      #endif
      `,
    )
  }
  outlineMatCache.set(key, mat)
  return mat
}

/** Cached sunny painted cartoon sky backdrop with fluffy white clouds. */
export function createCartoonSkyTexture(): THREE.CanvasTexture {
  if (cachedSkyTexture)
    return cachedSkyTexture

  const c = document.createElement('canvas')
  c.width = 512
  c.height = 512
  const ctx = c.getContext('2d')!

  const grad = ctx.createLinearGradient(0, 0, 0, 512)
  grad.addColorStop(0.0, '#78C6FF')
  grad.addColorStop(0.52, '#C2E9FF')
  grad.addColorStop(0.84, '#EEF7FF')
  grad.addColorStop(1.0, '#FFF5DF')
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, 512, 512)

  // Soft fluffy painted cartoon clouds
  const drawCloud = (cx: number, cy: number, s: number, alpha = 0.85) => {
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(s, s)
    ctx.fillStyle = `rgba(255,255,255,${alpha})`
    ctx.beginPath()
    ctx.arc(-28, 8, 22, 0, Math.PI * 2)
    ctx.arc(-4, -8, 28, 0, Math.PI * 2)
    ctx.arc(26, -2, 24, 0, Math.PI * 2)
    ctx.arc(44, 12, 16, 0, Math.PI * 2)
    ctx.arc(-46, 14, 14, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillRect(-46, 8, 92, 22)
    ctx.restore()
  }

  drawCloud(96, 108, 1.05, 0.82)
  drawCloud(388, 92, 1.15, 0.84)
  drawCloud(250, 178, 0.78, 0.65)
  drawCloud(448, 225, 0.72, 0.58)
  drawCloud(56, 242, 0.68, 0.55)

  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  cachedSkyTexture = tex
  return tex
}
