import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js'
import type * as THREE from 'three'

const loader = new GLTFLoader()
const gltfCache = new Map<string, Promise<GLTF>>()
const sizeCache = new Map<string, number>()

export function loadCachedGltf(url: string): Promise<GLTF> {
  const hit = gltfCache.get(url)
  if (hit)
    return hit
  const p = fetch(url)
    .then(async (res) => {
      if (!res.ok)
        throw new Error(`Failed to load ${url} (${res.status})`)
      const buf = await res.arrayBuffer()
      sizeCache.set(url, buf.byteLength)
      return new Promise<GLTF>((resolve, reject) => {
        loader.parse(buf, '', resolve, reject)
      })
    })
    .catch((err) => {
      gltfCache.delete(url)
      throw err
    })
  gltfCache.set(url, p)
  return p
}

export async function cloneCachedGltf(url: string): Promise<{ scene: THREE.Object3D, animations: THREE.AnimationClip[] }> {
  const gltf = await loadCachedGltf(url)
  const cloned = SkeletonUtils.clone(gltf.scene)
  return { scene: cloned, animations: gltf.animations }
}

export function getCacheStats() {
  let totalBytes = 0
  for (const bytes of sizeCache.values())
    totalBytes += bytes
  return {
    cachedFiles: gltfCache.size,
    totalBytes,
  }
}
