import './style.css'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { AvatarInstance } from './avatar/avatarInstance'
import { getCacheStats } from './avatar/assetCache'
import { getItemById } from './avatar/catalogStepA'
import {
  AVATAR_SLOTS,
  fetchStudentProfile,
  getCatalogItemById,
  getItemsForSlot,
  loadAvatarCatalog,
  saveStudentProfile,
} from './avatar/catalog'
import {
  DEFAULT_EYE_COLOR,
  DEFAULT_HAIR_COLOR,
  DEFAULT_PANTS_COLOR,
  DEFAULT_SHIRT_COLOR,
  DEFAULT_SKIN_COLOR,
  EYE_COLORS,
  HAIR_COLORS,
  PANTS_COLORS,
  SHIRT_COLORS,
  SKIN_COLORS,
  type SwatchColor,
} from './avatar/palette'
import type { AvatarAnimName, AvatarLoadout, AvatarSlot, StudentAvatarProfile } from './avatar/types'
import { CLASSROOM_LAYOUT, type AttendanceRecord } from './classroom/layout'
import { VerticalPad, VirtualJoystick } from './classroom/virtualJoystick'

type SandboxTab = 'step-a' | 'classroom' | 'editor'

function renderSwatches(colors: SwatchColor[], activeHex: string, dataAttr: string): string {
  return colors.map(c => `
    <button
      type="button"
      class="swatch${c.hex.toUpperCase() === activeHex.toUpperCase() ? ' active' : ''}"
      data-${dataAttr}="${c.hex}"
      title="${c.label}"
      aria-label="${c.label}"
      style="--swatch:${c.hex}"
    ></button>
  `).join('')
}

const params = new URLSearchParams(window.location.search)
const initialTabParam = params.get('tab')
let activeTab: SandboxTab = initialTabParam === 'step-a'
  ? 'step-a'
  : (initialTabParam === 'editor' ? 'editor' : 'classroom')
let cleanupCurrent: (() => void) | null = null
let pendingAutoScanProfile: StudentAvatarProfile | null = null

const app = document.querySelector<HTMLDivElement>('#app')!

function setTab(tab: SandboxTab) {
  activeTab = tab
  const url = new URL(window.location.href)
  url.searchParams.set('tab', tab)
  window.history.replaceState({}, '', url.toString())
  if (cleanupCurrent) {
    cleanupCurrent()
    cleanupCurrent = null
  }
  if (tab === 'step-a')
    void mountStepA()
  else if (tab === 'editor')
    void mountEditor()
  else
    void mountClassroom()
}

function headerHtml(subtitle: string) {
  return `
    <header class="topbar">
      <div class="brand-row">
        <div class="title-block">
          <h1>Avatar Studio 3D</h1>
          <p>${subtitle}</p>
        </div>
        <nav class="tabs" aria-label="Sandbox Steps">
          <button id="tab-step-a" class="${activeTab === 'step-a' ? 'active' : ''}">A · Shared Body</button>
          <button id="tab-classroom" class="${activeTab === 'classroom' ? 'active' : ''}">B · Live Classroom</button>
          <button id="tab-editor" class="${activeTab === 'editor' ? 'active' : ''}">C · Avatar Editor</button>
        </nav>
      </div>
      <div class="stats-pill" id="stats"><span>Loading…</span></div>
    </header>
  `
}

function wireHeaderTabs() {
  document.querySelector('#tab-step-a')?.addEventListener('click', () => setTab('step-a'))
  document.querySelector('#tab-classroom')?.addEventListener('click', () => setTab('classroom'))
  document.querySelector('#tab-editor')?.addEventListener('click', () => setTab('editor'))
}

function basePreviewPath(baseId: string): string {
  const known = getCatalogItemById(baseId)?.preview
  if (known)
    return known
  if (baseId === 'base_human_form')
    return '/avatars/previews/base_human_form.png'
  if (baseId === 'base_human_form_soft')
    return '/avatars/previews/base_human_form_soft.png'
  if (baseId === 'base_roblox_noob')
    return '/avatars/previews/base_roblox_noob.png'
  if (baseId === 'base_roblox_student')
    return '/avatars/previews/base_roblox_student.png'
  if (baseId === 'base_roblox_bacon')
    return '/avatars/previews/base_roblox_bacon.png'
  if (baseId === 'base_roblox_cat')
    return '/avatars/previews/base_roblox_cat.png'
  if (baseId === 'base_roblox_axolotl')
    return '/avatars/previews/base_roblox_axolotl.png'
  if (baseId === 'base_cat')
    return '/avatars/previews/base_cat.png'
  if (baseId === 'base_shiba')
    return '/avatars/previews/base_shiba.png'
  if (baseId === 'base_bunny')
    return '/avatars/previews/base_bunny.png'
  if (baseId === 'base_frog')
    return '/avatars/previews/base_frog.png'
  if (baseId === 'base_knight')
    return '/avatars/previews/base_knight.png'
  if (baseId === 'base_astro')
    return '/avatars/previews/base_astro.png'
  if (baseId === 'base_axolotl')
    return '/avatars/previews/base_axolotl.png'
  return '/avatars/previews/base_human_form.png'
}

// ===========================================================================
// TAB A: Shared 22-Bone Skeleton (Person + Cat wearing same Shirt & Pants)
// ===========================================================================
async function mountStepA() {
  app.innerHTML = `
    <div class="layout">
      ${headerHtml('Form 1 · Realistic Human shared 22-bone skeleton · same School Shirt & Trousers GLBs')}
      <main class="stage" id="stage">
        <div class="labels" id="labels">
          <div class="avatar-tag">Human Classic · base_human_form.glb</div>
          <div class="avatar-tag">Human Soft · base_human_form_soft.glb</div>
        </div>
      </main>
      <footer class="controls">
        <div class="group">
          <span class="group-label">Clothes</span>
          <button id="btn-shirt" class="secondary active">Shirt: ON</button>
          <button id="btn-pants" class="secondary active">Pants (Tail Hole): ON</button>
        </div>
        <div class="group">
          <span class="group-label">Shirt</span>
          <div class="swatch-row" id="stepa-shirt-swatches">${renderSwatches(SHIRT_COLORS, DEFAULT_SHIRT_COLOR, 'shirt-color')}</div>
          <span class="group-label" style="margin-left:6px">Pants</span>
          <div class="swatch-row" id="stepa-pants-swatches">${renderSwatches(PANTS_COLORS, DEFAULT_PANTS_COLOR, 'pants-color')}</div>
        </div>
        <div class="group" id="anim-group">
          <span class="group-label">Anim</span>
          <button data-anim="idle" class="active">idle</button>
          <button data-anim="walk">walk</button>
          <button data-anim="sit_down">sit_down</button>
          <button data-anim="sitting">sitting</button>
          <button data-anim="wave">wave</button>
        </div>
        <div class="group" id="cam-group">
          <span class="group-label">View</span>
          <button data-cam="front" class="active">Front</button>
          <button data-cam="back">Back (Tail)</button>
          <button data-cam="threeq">3/4</button>
          <button id="btn-2d">2D Fallback</button>
        </div>
      </footer>
    </div>
  `
  wireHeaderTabs()

  const stage = document.querySelector<HTMLDivElement>('#stage')!
  const statsEl = document.querySelector<HTMLDivElement>('#stats')!
  const labelsEl = document.querySelector<HTMLDivElement>('#labels')!
  const btnShirt = document.querySelector<HTMLButtonElement>('#btn-shirt')!
  const btnPants = document.querySelector<HTMLButtonElement>('#btn-pants')!
  const btn2d = document.querySelector<HTMLButtonElement>('#btn-2d')!

  const shirtItem = getItemById('shirt_form_school')!
  const pantsItem = getItemById('pants_form_trousers')!
  const humanDef = getItemById('base_human_form')!
  const catDef = getItemById('base_human_form_soft')!

  let shirtOn = true
  let pantsOn = true
  let shirtColor = DEFAULT_SHIRT_COLOR
  let pantsColor = DEFAULT_PANTS_COLOR
  let force2d = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  let disposed = false
  let rafId = 0
  let renderer: THREE.WebGLRenderer | null = null
  let fallbackEl: HTMLDivElement | null = null

  const show2d = () => {
    if (renderer)
      renderer.domElement.style.display = 'none'
    labelsEl.style.display = 'none'
    if (!fallbackEl) {
      fallbackEl = document.createElement('div')
      fallbackEl.className = 'fallback-2d'
      fallbackEl.innerHTML = `
        <div class="fallback-card"><img src="${humanDef.preview}" alt="Person" /><strong>Person (2D)</strong></div>
        <div class="fallback-card"><img src="${catDef.preview}" alt="Cat" /><strong>Cat (2D)</strong></div>
      `
      stage.appendChild(fallbackEl)
    }
    fallbackEl.style.display = 'flex'
    statsEl.innerHTML = `<span>Mode: 2D Fallback</span>`
  }

  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'low-power' })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5))
    renderer.setSize(stage.clientWidth, Math.max(stage.clientHeight, 1))
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.05
    stage.insertBefore(renderer.domElement, labelsEl)
  }
  catch {
    show2d()
    return
  }

  const scene = new THREE.Scene()
  scene.background = new THREE.Color(0x1b1e28)
  scene.fog = new THREE.Fog(0x1b1e28, 5.5, 13.0)
  const camera = new THREE.PerspectiveCamera(36, stage.clientWidth / Math.max(stage.clientHeight, 1), 0.1, 30)
  camera.position.set(0, 1.05, 2.75)

  const controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.target.set(0, 0.52, 0)
  controls.maxPolarAngle = Math.PI * 0.49
  controls.update()

  scene.add(new THREE.HemisphereLight(0xf6f9ff, 0x3b4459, 1.3))
  const key = new THREE.DirectionalLight(0xffffff, 1.72)
  key.position.set(2.6, 4.0, 3.4)
  scene.add(key)
  const rim = new THREE.DirectionalLight(0xaad0ff, 0.9)
  rim.position.set(-2.4, 2.5, -2.8)
  scene.add(rim)

  const floor = new THREE.Mesh(
    new THREE.CircleGeometry(4.2, 48),
    new THREE.MeshStandardMaterial({ color: 0x262a34, roughness: 0.55, metalness: 0.12 }),
  )
  floor.rotation.x = -Math.PI / 2
  scene.add(floor)

  const ringSpecs: [number, number][] = [
    [-0.52, 0x5b2ce0],
    [0.52, 0x0fa3a3],
  ]
  for (const [rx, hex] of ringSpecs) {
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(0.28, 0.34, 32),
      new THREE.MeshBasicMaterial({ color: hex, transparent: true, opacity: 0.45 }),
    )
    ring.rotation.x = -Math.PI / 2
    ring.position.set(rx, 0.003, 0)
    scene.add(ring)
  }

  const shadowMat = new THREE.MeshBasicMaterial({ color: 0x2a3448, transparent: true, opacity: 0.16, depthWrite: false })
  for (const x of [-0.52, 0.52]) {
    const disc = new THREE.Mesh(new THREE.CircleGeometry(0.26, 24), shadowMat)
    disc.rotation.x = -Math.PI / 2
    disc.position.set(x, 0.002, 0)
    scene.add(disc)
  }

  const human = new AvatarInstance(humanDef, 'person')
  const cat = new AvatarInstance(catDef, 'cat')
  human.root.position.set(-0.52, 0, 0)
  cat.root.position.set(0.52, 0, 0)
  scene.add(human.root)
  scene.add(cat.root)

  const updateStats = () => {
    if (!renderer || force2d)
      return
    const cache = getCacheStats()
    statsEl.innerHTML = `
      <span>Cached GLBs: ${cache.cachedFiles} (${(cache.totalBytes / 1024).toFixed(1)} KB)</span>
      <span>Draw calls: ${renderer.info.render.calls}</span>
      <span>Tris: ${renderer.info.render.triangles.toLocaleString()}</span>
      <span>Hidden skin: ${human.getHiddenRegionNames().length}</span>
    `
  }

  const applyClothes = async () => {
    await Promise.all([
      human.equipSlot('shirt', shirtOn ? shirtItem : null, shirtColor),
      cat.equipSlot('shirt', shirtOn ? shirtItem : null, shirtColor),
      human.equipSlot('pants', pantsOn ? pantsItem : null, pantsColor),
      cat.equipSlot('pants', pantsOn ? pantsItem : null, pantsColor),
    ])
    human.refreshOutline()
    cat.refreshOutline()
    updateStats()
  }

  await Promise.all([human.init(), cat.init()])
  await applyClothes()

  document.querySelectorAll<HTMLButtonElement>('#stepa-shirt-swatches button').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#stepa-shirt-swatches button').forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      shirtColor = btn.dataset.shirtColor!
      human.setSlotColor('shirt', shirtColor)
      cat.setSlotColor('shirt', shirtColor)
    })
  })
  document.querySelectorAll<HTMLButtonElement>('#stepa-pants-swatches button').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#stepa-pants-swatches button').forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      pantsColor = btn.dataset.pantsColor!
      human.setSlotColor('pants', pantsColor)
      cat.setSlotColor('pants', pantsColor)
    })
  })

  btnShirt.addEventListener('click', () => {
    shirtOn = !shirtOn
    btnShirt.classList.toggle('active', shirtOn)
    btnShirt.textContent = `Shirt: ${shirtOn ? 'ON' : 'OFF'}`
    void applyClothes()
  })
  btnPants.addEventListener('click', () => {
    pantsOn = !pantsOn
    btnPants.classList.toggle('active', pantsOn)
    btnPants.textContent = `Pants (Tail Hole): ${pantsOn ? 'ON' : 'OFF'}`
    void applyClothes()
  })
  document.querySelectorAll<HTMLButtonElement>('#anim-group button').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#anim-group button').forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      const a = btn.dataset.anim as AvatarAnimName
      human.play(a)
      cat.play(a)
    })
  })
  const camPresets: Record<string, [number, number, number]> = {
    front: [0, 1.05, 2.75],
    back: [0, 0.92, -2.55],
    threeq: [1.65, 1.15, 2.25],
  }
  document.querySelectorAll<HTMLButtonElement>('#cam-group button[data-cam]').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#cam-group button[data-cam]').forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      const preset = btn.dataset.cam!
      const [x, y, z] = camPresets[preset]
      labelsEl.style.flexDirection = preset === 'back' ? 'row-reverse' : 'row'
      camera.position.set(x, y, z)
      controls.target.set(0, 0.52, 0)
      controls.update()
    })
  })
  btn2d.classList.toggle('active', force2d)
  if (force2d)
    show2d()
  btn2d.addEventListener('click', () => {
    force2d = !force2d
    btn2d.classList.toggle('active', force2d)
    if (force2d) {
      show2d()
    }
    else {
      if (fallbackEl)
        fallbackEl.style.display = 'none'
      if (renderer)
        renderer.domElement.style.display = 'block'
      labelsEl.style.display = 'flex'
      updateStats()
    }
  })

  const onResize = () => {
    if (!renderer)
      return
    camera.aspect = stage.clientWidth / Math.max(stage.clientHeight, 1)
    camera.updateProjectionMatrix()
    renderer.setSize(stage.clientWidth, Math.max(stage.clientHeight, 1))
  }
  window.addEventListener('resize', onResize)

  const clock = new THREE.Clock()
  let statT = 0
  const tick = () => {
    if (disposed)
      return
    rafId = requestAnimationFrame(tick)
    const dt = Math.min(clock.getDelta(), 0.05)
    if (!force2d && renderer) {
      human.update(dt)
      cat.update(dt)
      controls.update()
      renderer.render(scene, camera)
      statT += dt
      if (statT > 0.5) {
        statT = 0
        updateStats()
      }
    }
  }
  tick()

  cleanupCurrent = () => {
    disposed = true
    cancelAnimationFrame(rafId)
    window.removeEventListener('resize', onResize)
    human.dispose()
    cat.dispose()
    controls.dispose()
    renderer?.dispose()
  }
}

// ===========================================================================
// TAB C: Roblox-Style Student Avatar Editor (All 8 Slots + Save & Enter Class)
// ===========================================================================
async function mountEditor() {
  app.innerHTML = `
    <div class="layout">
      ${headerHtml('Form 1 · Clean Realistic Human Avatar Customizer & Live Classroom')}
      <div class="editor-body">
        <main class="stage editor-stage" id="stage">
          <div class="editor-cam-pills" id="ed-cam-pills">
            <button data-ed-cam="full" class="active">Full</button>
            <button data-ed-cam="head">Head</button>
            <button id="ed-2d" type="button">2D</button>
          </div>
          <div class="editor-float-bar">
            <div class="group" id="ed-anim-group" style="flex-wrap:nowrap">
              <button data-anim="idle" class="active">Idle</button>
              <button data-anim="walk">Walk</button>
              <button data-anim="sitting">Sit</button>
              <button data-anim="wave">Wave</button>
            </div>
            <span class="float-sep"></span>
            <button id="ed-boy" class="secondary">School Boy</button>
            <button id="ed-girl" class="secondary">School Girl</button>
            <button id="ed-hoodie" class="secondary">Hoodie</button>
            <button id="ed-casual" class="secondary">Casual</button>
            <span class="float-sep"></span>
            <button id="ed-random" class="secondary">Shuffle</button>
          </div>
        </main>
        <aside class="side-panel editor-panel">
          <div class="panel-card">
            <div class="panel-title">Student Name</div>
            <input id="ed-name" type="text" maxlength="20" placeholder="Enter your name" />
          </div>

          <div class="panel-card" style="flex:1;min-height:0">
            <div class="form-filter-bar" id="ed-form-filter">
              <button type="button" data-form="human-form" class="active">Form 1: Human</button>
              <button type="button" data-form="all">All Packs (72)</button>
            </div>
            <div class="slot-tabs" id="ed-slot-tabs"></div>
            <div id="ed-color-bar" class="editor-color-bar" style="display:none"></div>
            <div class="item-grid" id="ed-item-grid"></div>
          </div>

          <div class="editor-actions">
            <button id="ed-save" class="secondary active">Save Avatar</button>
            <button id="ed-enter-class" class="primary-cta">Save &amp; Enter Class →</button>
          </div>
        </aside>
      </div>
    </div>
  `
  wireHeaderTabs()

  const stage = document.querySelector<HTMLDivElement>('#stage')!
  const statsEl = document.querySelector<HTMLDivElement>('#stats')!
  const inpName = document.querySelector<HTMLInputElement>('#ed-name')!
  const slotTabsEl = document.querySelector<HTMLDivElement>('#ed-slot-tabs')!
  const colorBarEl = document.querySelector<HTMLDivElement>('#ed-color-bar')!
  const itemGridEl = document.querySelector<HTMLDivElement>('#ed-item-grid')!
  const btnSave = document.querySelector<HTMLButtonElement>('#ed-save')!
  const btnEnter = document.querySelector<HTMLButtonElement>('#ed-enter-class')!
  const btnRandom = document.querySelector<HTMLButtonElement>('#ed-random')!
  const btnBoy = document.querySelector<HTMLButtonElement>('#ed-boy')!
  const btnGirl = document.querySelector<HTMLButtonElement>('#ed-girl')!
  const btnHoodie = document.querySelector<HTMLButtonElement>('#ed-hoodie')!
  const btnCasual = document.querySelector<HTMLButtonElement>('#ed-casual')!
  const btn2d = document.querySelector<HTMLButtonElement>('#ed-2d')!

  await loadAvatarCatalog()
  const profile = await fetchStudentProfile('stu-me')
  let studentName = profile.studentName
  let loadout: AvatarLoadout = { ...profile.loadout }
  let shirtColor = profile.shirtColor
  let pantsColor = profile.pantsColor
  let skinColor = profile.skinColor ?? DEFAULT_SKIN_COLOR
  let hairColor = profile.hairColor ?? DEFAULT_HAIR_COLOR
  let eyeColor = profile.eyeColor ?? DEFAULT_EYE_COLOR
  let formFilter: 'human-form' | 'all' = 'human-form'
  let activeSlot: AvatarSlot = 'base'
  let force2d = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  let editorView: import('./editor/avatarEditorView').AvatarEditor3DView | null = null
  let fallbackEl: HTMLDivElement | null = null
  let noticeTimer: ReturnType<typeof setTimeout> | undefined
  let disposed = false

  inpName.value = studentName
  inpName.addEventListener('input', () => {
    studentName = inpName.value.trim().slice(0, 20) || 'Sokha'
  })

  function showNotice(text: string, warn = false) {
    document.querySelector('.notice')?.remove()
    const el = document.createElement('div')
    el.className = `notice${warn ? ' warn' : ''}`
    el.textContent = text
    stage.appendChild(el)
    if (noticeTimer)
      clearTimeout(noticeTimer)
    noticeTimer = setTimeout(() => el.remove(), 3000)
  }

  document.querySelectorAll<HTMLButtonElement>('#ed-form-filter button').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#ed-form-filter button').forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      formFilter = btn.dataset.form === 'all' ? 'all' : 'human-form'
      renderItemGrid()
    })
  })

  function currentColors() {
    return { shirtColor, pantsColor, skinColor, hairColor, eyeColor }
  }

  function renderSlotTabs() {
    slotTabsEl.innerHTML = AVATAR_SLOTS.map(s => `
      <button type="button" class="slot-tab${activeSlot === s.slot ? ' active' : ''}" data-slot="${s.slot}">${s.label}</button>
    `).join('')
    slotTabsEl.querySelectorAll<HTMLButtonElement>('.slot-tab').forEach((btn) => {
      btn.addEventListener('click', () => {
        activeSlot = btn.dataset.slot as AvatarSlot
        renderSlotTabs()
        renderColorBar()
        renderItemGrid()
        editorView?.focusSlot(activeSlot)
      })
    })
  }

  function renderColorBar() {
    if (activeSlot === 'base') {
      colorBarEl.style.display = 'flex'
      colorBarEl.innerHTML = `
        <div class="color-row"><span class="group-label">Skin</span><div class="swatch-row">${renderSwatches(SKIN_COLORS, skinColor, 'ed-skin-color')}</div></div>
        <div class="color-row"><span class="group-label">Eyes</span><div class="swatch-row">${renderSwatches(EYE_COLORS, eyeColor, 'ed-eye-color')}</div></div>
      `
      colorBarEl.querySelectorAll<HTMLButtonElement>('button[data-ed-skin-color]').forEach((btn) => {
        btn.addEventListener('click', () => {
          skinColor = btn.dataset.edSkinColor!
          editorView?.setAppearance({ skinColor })
          renderColorBar()
        })
      })
      colorBarEl.querySelectorAll<HTMLButtonElement>('button[data-ed-eye-color]').forEach((btn) => {
        btn.addEventListener('click', () => {
          eyeColor = btn.dataset.edEyeColor!
          editorView?.setAppearance({ eyeColor })
          renderColorBar()
        })
      })
    }
    else if (activeSlot === 'hair') {
      colorBarEl.style.display = 'flex'
      colorBarEl.innerHTML = `<div class="color-row"><span class="group-label">Hair</span><div class="swatch-row">${renderSwatches(HAIR_COLORS, hairColor, 'ed-hair-color')}</div></div>`
      colorBarEl.querySelectorAll<HTMLButtonElement>('button[data-ed-hair-color]').forEach((btn) => {
        btn.addEventListener('click', () => {
          hairColor = btn.dataset.edHairColor!
          editorView?.setAppearance({ hairColor })
          renderColorBar()
        })
      })
    }
    else if (activeSlot === 'shirt') {
      colorBarEl.style.display = 'flex'
      colorBarEl.innerHTML = `<div class="color-row"><span class="group-label">Color</span><div class="swatch-row">${renderSwatches(SHIRT_COLORS, shirtColor, 'ed-shirt-color')}</div></div>`
      colorBarEl.querySelectorAll<HTMLButtonElement>('button[data-ed-shirt-color]').forEach((btn) => {
        btn.addEventListener('click', () => {
          shirtColor = btn.dataset.edShirtColor!
          editorView?.setColor('shirt', shirtColor)
          renderColorBar()
        })
      })
    }
    else if (activeSlot === 'pants') {
      colorBarEl.style.display = 'flex'
      colorBarEl.innerHTML = `<div class="color-row"><span class="group-label">Color</span><div class="swatch-row">${renderSwatches(PANTS_COLORS, pantsColor, 'ed-pants-color')}</div></div>`
      colorBarEl.querySelectorAll<HTMLButtonElement>('button[data-ed-pants-color]').forEach((btn) => {
        btn.addEventListener('click', () => {
          pantsColor = btn.dataset.edPantsColor!
          editorView?.setColor('pants', pantsColor)
          renderColorBar()
        })
      })
    }
    else {
      colorBarEl.style.display = 'none'
      colorBarEl.innerHTML = ''
    }
  }

  function render2dPreview() {
    if (!fallbackEl) {
      fallbackEl = document.createElement('div')
      fallbackEl.className = 'fallback-2d'
      stage.appendChild(fallbackEl)
    }
    const baseId = loadout.base ?? 'base_human_form'
    const baseItem = getCatalogItemById(baseId)
    fallbackEl.innerHTML = `
      <div class="fallback-card">
        <img src="${basePreviewPath(baseId)}" alt="${baseItem?.name ?? baseId}" />
        <strong>${studentName} (${baseItem?.name ?? 'Avatar'})</strong>
      </div>
    `
    fallbackEl.style.display = 'flex'
    statsEl.innerHTML = `<span>Mode: 2D Preview</span>`
  }

  function renderItemGrid() {
    const meta = AVATAR_SLOTS.find(s => s.slot === activeSlot)!
    const allSlotItems = getItemsForSlot(activeSlot)
    const items = formFilter === 'human-form'
      ? allSlotItems.filter(i => i.form === 'human-form')
      : allSlotItems
    const currentId = loadout[activeSlot] ?? null
    const currentBase = getCatalogItemById(loadout.base ?? 'base_human_form')
    const baseHasEars = Boolean(currentBase?.hasAnimalEars)

    const noneCard = meta.optional
      ? `
        <button type="button" class="item-card${currentId === null ? ' active' : ''}" data-item-id="">
          <div class="item-thumb none-thumb">∅</div>
          <div class="item-name">None</div>
          <span class="free-pill">Clear</span>
        </button>
      `
      : ''

    const cards = items.map((item) => {
      const selected = currentId === item.id
      const thumb = item.preview
        ? `<img class="item-thumb-img" src="${item.preview}" alt="${item.name}" />`
        : `<div class="item-thumb">${item.slot === 'shirt' || item.slot === 'pants' ? '👕' : (item.slot === 'hat' ? '🎩' : (item.slot === 'glasses' ? '👓' : (item.slot === 'shoes' ? '👟' : (item.slot === 'hair' ? '💇' : '✨'))))}</div>`
      const earBadge = baseHasEars && item.animalEarOffset
        ? `<span class="ear-badge">Ear-fit</span>`
        : ''
      return `
        <button type="button" class="item-card${selected ? ' active' : ''}" data-item-id="${item.id}">
          ${earBadge}
          ${thumb}
          <div class="item-name">${item.name}</div>
          <span class="free-pill">${item.isFree ? 'Free' : `${item.price} coins`}</span>
        </button>
      `
    }).join('')

    const emptyHint = items.length === 0 && !meta.optional
      ? `<div style="grid-column:1/-1;color:var(--muted);font-size:0.76rem;padding:8px">No items in this pack yet — switch to All Packs.</div>`
      : ''

    itemGridEl.innerHTML = noneCard + cards + emptyHint
    itemGridEl.querySelectorAll<HTMLButtonElement>('.item-card').forEach((btn) => {
      btn.addEventListener('click', () => {
        const picked = btn.dataset.itemId || null
        if (activeSlot === 'base' && picked) {
          loadout.base = picked
          const baseItem = getCatalogItemById(picked)!
          renderItemGrid()
          if (force2d)
            render2dPreview()
          else
            void editorView?.setBaseAndLoadout(baseItem, loadout, getCatalogItemById, currentColors())
        }
        else {
          loadout[activeSlot] = picked
          const item = picked ? (getCatalogItemById(picked) ?? null) : null
          const tint = activeSlot === 'shirt' ? shirtColor : (activeSlot === 'pants' ? pantsColor : null)
          renderItemGrid()
          if (!force2d)
            void editorView?.updateSlot(activeSlot, item, tint)
        }
      })
    })
  }

  async function initEditor3d() {
    if (force2d || editorView || disposed)
      return
    try {
      const { AvatarEditor3DView } = await import('./editor/avatarEditorView')
      if (disposed || force2d)
        return
      if (fallbackEl)
        fallbackEl.style.display = 'none'
      editorView = new AvatarEditor3DView(stage, (s) => {
        statsEl.innerHTML = `
          <span>Cached GLBs: ${s.cachedFiles} (${(s.cachedBytes / 1024).toFixed(0)} KB)</span>
          <span>Calls: ${s.drawCalls}</span>
          <span>Tris: ${s.triangles.toLocaleString()}</span>
          <span>Hidden skin: ${s.hiddenRegions}</span>
        `
      })
      const baseItem = getCatalogItemById(loadout.base ?? 'base_human_form')!
      await editorView.setBaseAndLoadout(baseItem, loadout, getCatalogItemById, currentColors())
      editorView.focusSlot(activeSlot)
    }
    catch {
      force2d = true
      btn2d.classList.add('active')
      render2dPreview()
    }
  }

  renderSlotTabs()
  renderColorBar()
  renderItemGrid()
  btn2d.classList.toggle('active', force2d)
  if (force2d)
    render2dPreview()
  else
    await initEditor3d()

  btn2d.addEventListener('click', () => {
    force2d = !force2d
    btn2d.classList.toggle('active', force2d)
    if (force2d) {
      editorView?.dispose()
      editorView = null
      render2dPreview()
    }
    else {
      void initEditor3d()
    }
  })

  document.querySelectorAll<HTMLButtonElement>('#ed-anim-group button').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#ed-anim-group button').forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      editorView?.playAnim(btn.dataset.anim as AvatarAnimName)
    })
  })

  document.querySelectorAll<HTMLButtonElement>('#ed-cam-pills button[data-ed-cam]').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#ed-cam-pills button[data-ed-cam]').forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      editorView?.setCameraPreset(btn.dataset.edCam === 'head' ? 'head' : 'full')
    })
  })

  const applyPreset = (label: string, presetLoadout: AvatarLoadout, presetShirt = '#F4F6FA', presetPants = '#1F3258') => {
    const baseItem = getCatalogItemById(presetLoadout.base ?? 'base_human_form')
    if (!baseItem)
      return
    loadout = { ...presetLoadout }
    shirtColor = presetShirt
    pantsColor = presetPants
    activeSlot = 'base'
    renderSlotTabs()
    renderColorBar()
    renderItemGrid()
    if (force2d) {
      render2dPreview()
    }
    else {
      void editorView?.setBaseAndLoadout(baseItem, loadout, getCatalogItemById, currentColors())
      editorView?.setCameraPreset('full')
    }
    document.querySelectorAll('#ed-cam-pills button').forEach(b => b.classList.toggle('active', (b as HTMLButtonElement).dataset.edCam === 'full'))
    showNotice(`Equipped ${label}!`)
  }

  btnBoy.addEventListener('click', () => applyPreset('School Boy', {
    base: 'base_human_form',
    hair: 'hair_form_short',
    face: null,
    glasses: null,
    shirt: 'shirt_form_school',
    pants: 'pants_form_trousers',
    shoes: 'shoes_form_loafers',
    hat: null,
  }, '#F4F6FA', '#1F3258'))

  btnGirl.addEventListener('click', () => applyPreset('School Girl', {
    base: 'base_human_form_soft',
    hair: 'hair_form_ponytail',
    face: null,
    glasses: null,
    shirt: 'shirt_form_school',
    pants: 'pants_form_skirt',
    shoes: 'shoes_form_loafers',
    hat: null,
  }, '#F4F6FA', '#1F3258'))

  btnHoodie.addEventListener('click', () => applyPreset('Hoodie Look', {
    base: 'base_human_form',
    hair: 'hair_form_bob',
    face: null,
    glasses: 'glasses_form_round',
    shirt: 'shirt_form_hoodie',
    pants: 'pants_form_trousers',
    shoes: 'shoes_form_sneakers',
    hat: null,
  }, '#5B2CE0', '#2A2F3D'))

  btnCasual.addEventListener('click', () => applyPreset('Casual Shorts', {
    base: 'base_human_form',
    hair: 'hair_form_short',
    face: null,
    glasses: null,
    shirt: 'shirt_form_tee',
    pants: 'pants_form_shorts',
    shoes: 'shoes_form_sneakers',
    hat: null,
  }, '#0FA3A3', '#365F94'))

  btnRandom.addEventListener('click', () => {
    const pick = <T,>(arr: T[]): T => arr[Math.floor(Math.random() * arr.length)]
    const pool = (slot: AvatarSlot) => {
      const list = getItemsForSlot(slot)
      const filtered = formFilter === 'human-form' ? list.filter(i => i.form === 'human-form') : list
      return filtered.length ? filtered : list
    }
    const base = pick(pool('base'))
    const shirt = pick(pool('shirt'))
    const hairPool = pool('hair').filter(h => !(shirt.id === 'shirt_form_hoodie' && h.id === 'hair_form_long'))
    loadout = {
      base: base.id,
      hair: pick(base.hasAnimalEars ? [null] : hairPool.map(i => i.id)),
      face: null,
      glasses: pick([null, ...pool('glasses').map(i => i.id)]),
      shirt: shirt.id,
      pants: pick(pool('pants').map(i => i.id)),
      shoes: pick(pool('shoes').map(i => i.id)),
      hat: null,
    }
    shirtColor = pick(SHIRT_COLORS).hex
    pantsColor = pick(PANTS_COLORS).hex
    skinColor = pick(SKIN_COLORS).hex
    hairColor = pick(HAIR_COLORS).hex
    eyeColor = pick(EYE_COLORS).hex
    renderColorBar()
    renderItemGrid()
    if (force2d)
      render2dPreview()
    else
      void editorView?.setBaseAndLoadout(base, loadout, getCatalogItemById, currentColors())
    showNotice(`Shuffled ${base.name}!`)
  })

  async function doSave(): Promise<StudentAvatarProfile | null> {
    const res = await saveStudentProfile({
      studentId: 'stu-me',
      studentName: inpName.value.trim().slice(0, 20) || 'Sokha',
      loadout,
      shirtColor,
      pantsColor,
      skinColor,
      hairColor,
      eyeColor,
    })
    if (!res.ok || !res.profile) {
      showNotice(`Save failed: ${res.error || 'error'}`, true)
      return null
    }
    showNotice(`Saved ${res.profile.studentName}'s avatar!`)
    return res.profile
  }

  btnSave.addEventListener('click', () => {
    void doSave()
  })

  btnEnter.addEventListener('click', async () => {
    const saved = await doSave()
    if (!saved)
      return
    pendingAutoScanProfile = saved
    setTab('classroom')
  })

  cleanupCurrent = () => {
    disposed = true
    if (noticeTimer)
      clearTimeout(noticeTimer)
    editorView?.dispose()
    editorView = null
  }
}

// ===========================================================================
// TAB B: Live 3D Classroom (Door Spawn, Queue, Late Join, Duplicate Guard, 30)
// ===========================================================================
async function mountClassroom() {
  await loadAvatarCatalog()
  const savedProfile = await fetchStudentProfile('stu-me')

  app.innerHTML = `
    <div class="layout">
      ${headerHtml('Live scan-in walk to seat · multi-tab SSE sync · 30 avatars')}
      <div class="classroom-body">
        <main class="stage" id="stage"></main>
        <aside class="side-panel">
          <div class="panel-card saved-avatar-bar">
            <img src="${basePreviewPath(savedProfile.loadout.base ?? 'base_human')}" alt="${savedProfile.studentName}" />
            <div class="saved-meta">
              <strong>${savedProfile.studentName}</strong>
              <span>Saved custom outfit</span>
            </div>
            <button id="btn-edit-me" class="secondary">Edit</button>
          </div>
          <div class="panel-card">
            <div class="panel-title">Simulate QR / NFC Scan</div>
            <input id="inp-name" type="text" value="${savedProfile.studentName}" maxlength="20" placeholder="Student name" />
            <div class="row-inline">
              <button id="pick-saved" class="secondary active">My Avatar</button>
              <button id="pick-boy" class="secondary">School (Boy)</button>
              <button id="pick-girl" class="secondary">School (Girl)</button>
              <button id="pick-hoodie" class="secondary">Hoodie</button>
              <button id="pick-casual" class="secondary">Casual</button>
              <button id="pick-shorts" class="secondary">Shorts</button>
            </div>
            <div class="panel-title" style="margin-top:2px">Shirt Color</div>
            <div class="swatch-row" id="cls-shirt-swatches">${renderSwatches(SHIRT_COLORS, savedProfile.shirtColor, 'shirt-color')}</div>
            <div class="panel-title" style="margin-top:4px">Click Any Seat (A1–E6)</div>
            <div class="seat-grid" id="seat-grid"></div>
          </div>

          <div class="panel-card">
            <div class="panel-title">Quick Test Actions</div>
            <button id="btn-scan-random">Scan Random Empty Seat</button>
            <button id="btn-scan-two">Scan 2 Together (Queue)</button>
            <button id="btn-scan-dup">Scan Same Seat Twice</button>
            <button id="btn-fill-30">Fill All 30 Seats</button>
            <button id="btn-open-tab">Open Late Viewer Tab ↗</button>
            <button id="btn-reset" class="danger">Reset Class</button>
          </div>
        </aside>
      </div>
      <footer class="controls">
        <div class="group" id="cls-cam">
          <span class="group-label">Camera</span>
          <button data-cam="overview" class="active">Overview</button>
          <button data-cam="door">Door Watch</button>
          <button data-cam="front">From Board</button>
          <button data-cam="teacher">Teacher Walk</button>
        </div>
        <div class="group" id="cls-power">
          <span class="group-label">Power</span>
          <button data-power="smart-120" class="active" title="Native up to 120 FPS when moving/walking, auto-drops to 15 FPS when calm to save battery">Smart 120Hz</button>
          <button data-power="max-120" title="Always uncapped native refresh rate (up to 120 FPS on 120Hz screens)">Max 120 FPS</button>
          <button data-power="eco" title="30 FPS while moving, 0 FPS (0% GPU) when still">Eco Battery</button>
        </div>
        <div class="group">
          <button id="btn-joystick" class="secondary active" title="Show/hide on-screen movement joystick">Joystick: ON</button>
          <button id="btn-cls-2d">2D Fallback</button>
        </div>
      </footer>
    </div>
  `
  wireHeaderTabs()

  const stage = document.querySelector<HTMLDivElement>('#stage')!
  const statsEl = document.querySelector<HTMLDivElement>('#stats')!
  const seatGrid = document.querySelector<HTMLDivElement>('#seat-grid')!
  const inpName = document.querySelector<HTMLInputElement>('#inp-name')!
  const pickSaved = document.querySelector<HTMLButtonElement>('#pick-saved')!
  const pickBoy = document.querySelector<HTMLButtonElement>('#pick-boy')!
  const pickGirl = document.querySelector<HTMLButtonElement>('#pick-girl')!
  const pickHoodie = document.querySelector<HTMLButtonElement>('#pick-hoodie')!
  const pickCasual = document.querySelector<HTMLButtonElement>('#pick-casual')!
  const pickShorts = document.querySelector<HTMLButtonElement>('#pick-shorts')!
  const btn2d = document.querySelector<HTMLButtonElement>('#btn-cls-2d')!
  const btnJoystick = document.querySelector<HTMLButtonElement>('#btn-joystick')!

  const SAMPLE_NAMES = ['Sokha', 'Dara', 'Vanna', 'Bopha', 'Rith', 'Sreymom', 'Kosal', 'Maly', 'Narith', 'Pisey']
  let nameIdx = 1
  type QuickPick = 'saved' | 'boy' | 'girl' | 'hoodie' | 'casual' | 'shorts'
  let pickMode: QuickPick = 'saved'
  let selectedShirtColor = savedProfile.shirtColor
  let powerMode: 'smart-120' | 'max-120' | 'eco' = 'smart-120'
  let showJoystick = true
  let attendance = new Map<string, AttendanceRecord>()
  let lastSeatScanned = 'A1'
  let force2d = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  let view3d: import('./classroom/classroomView').Classroom3DView | null = null
  const joystick = new VirtualJoystick(stage, vec => view3d?.setJoystickInput(vec))
  const verticalPad = new VerticalPad(stage, v => view3d?.setVerticalInput(v))
  const syncTouchPads = () => {
    const visible = !force2d && showJoystick
    joystick.setVisible(visible)
    verticalPad.setVisible(visible)
  }
  syncTouchPads()
  let fallbackEl: HTMLDivElement | null = null
  let noticeTimer: ReturnType<typeof setTimeout> | undefined
  let disposed = false

  function showNotice(text: string, warn = false) {
    document.querySelector('.notice')?.remove()
    const el = document.createElement('div')
    el.className = `notice${warn ? ' warn' : ''}`
    el.textContent = text
    stage.appendChild(el)
    if (noticeTimer)
      clearTimeout(noticeTimer)
    noticeTimer = setTimeout(() => el.remove(), 3200)
  }

  function renderSeatGrid() {
    seatGrid.innerHTML = CLASSROOM_LAYOUT.seats.map((s) => {
      const rec = attendance.get(s.seatId)
      const cls = rec ? (rec.baseId !== 'base_human' ? 'seat-btn occupied' : 'seat-btn occupied-human') : 'seat-btn'
      return `<button class="${cls}" data-seat="${s.seatId}" title="${rec ? `${rec.studentName} (${rec.baseId})` : `Empty seat ${s.seatId}`}">${s.seatId}${rec?.shirtColor ? `<span class="seat-dot" style="background:${rec.shirtColor}"></span>` : ''}</button>`
    }).join('')
    seatGrid.querySelectorAll<HTMLButtonElement>('button[data-seat]').forEach((b) => {
      b.addEventListener('click', () => void scanSeat(b.dataset.seat!))
    })
  }

  function render2dFallbackGrid() {
    if (!fallbackEl) {
      fallbackEl = document.createElement('div')
      fallbackEl.className = 'fallback-grid'
      stage.appendChild(fallbackEl)
    }
    fallbackEl.innerHTML = CLASSROOM_LAYOUT.seats.map((s) => {
      const rec = attendance.get(s.seatId)
      if (!rec)
        return `<div class="fb-seat"><span class="seat-id">${s.seatId}</span><span class="stu-name" style="color:#94a3b8">Empty</span></div>`
      return `<div class="fb-seat"><span class="seat-id">${s.seatId}</span><img src="${basePreviewPath(rec.baseId)}" alt="${rec.studentName}" /><span class="stu-name">${rec.studentName}</span></div>`
    }).join('')
    fallbackEl.style.display = 'grid'
    statsEl.innerHTML = `<span>Mode: 2D Seat Grid</span><span>Present: ${attendance.size} / 30</span>`
  }

  async function init3dIfNeeded() {
    if (force2d || view3d || disposed)
      return
    try {
      const { Classroom3DView } = await import('./classroom/classroomView')
      if (disposed || force2d)
        return
      if (fallbackEl)
        fallbackEl.style.display = 'none'
      view3d = new Classroom3DView(stage, (s) => {
        let modeClass = 'stat-std'
        let modeLabel = 'Smart 120Hz · Burst'
        if (s.powerMode === 'smart-120') {
          if (s.powerState === 'idle') {
            modeClass = 'stat-low'
            modeLabel = 'Smart 120Hz · Battery Save (15fps)'
          }
          else if (s.powerState === 'sleeping') {
            modeClass = 'stat-low'
            modeLabel = 'Smart 120Hz · Sleeping (0% GPU)'
          }
        }
        else if (s.powerMode === 'max-120') {
          modeClass = 'stat-max'
          modeLabel = 'Max 120 FPS'
        }
        else {
          modeClass = 'stat-low'
          modeLabel = s.powerState === 'sleeping' ? 'Eco · Sleeping (0% GPU)' : 'Eco · 30fps'
        }
        statsEl.innerHTML = `
          <span class="${modeClass}">${modeLabel}</span>
          <span>FPS: ${s.powerState === 'sleeping' ? '0 (Sleeping)' : s.fps}</span>
          <span>Present: ${s.presentCount} / 30</span>
          ${s.walkingCount || s.queuedCount ? `<span>Walking: ${s.walkingCount} · Queue: ${s.queuedCount}</span>` : ''}
          <span>GLBs: ${s.cachedFiles} (${(s.cachedBytes / 1024).toFixed(0)} KB)</span>
          <span>Calls: ${s.drawCalls}</span>
          <span>Tris: ${s.triangles.toLocaleString()}</span>
        `
      }, powerMode)
      await view3d.syncBulkSeated(Array.from(attendance.values()))
    }
    catch {
      force2d = true
      btn2d.classList.add('active')
      render2dFallbackGrid()
    }
  }

  async function scanSeat(seatId: string, override?: Partial<AttendanceRecord>, enqueueLocally = false) {
    lastSeatScanned = seatId
    const useSaved = !override && pickMode === 'saved'
    const stuName = override?.studentName || inpName.value.trim() || seatId
    const presetMap: Record<Exclude<QuickPick, 'saved'>, { baseId: string, loadout: AvatarLoadout, shirtColor: string, pantsColor: string }> = {
      boy: {
        baseId: 'base_human_form',
        loadout: { base: 'base_human_form', hair: 'hair_form_short', shirt: 'shirt_form_school', pants: 'pants_form_trousers', shoes: 'shoes_form_loafers' },
        shirtColor: '#F4F6FA',
        pantsColor: '#1F3258',
      },
      girl: {
        baseId: 'base_human_form_soft',
        loadout: { base: 'base_human_form_soft', hair: 'hair_form_ponytail', shirt: 'shirt_form_school', pants: 'pants_form_skirt', shoes: 'shoes_form_loafers' },
        shirtColor: '#F4F6FA',
        pantsColor: '#1F3258',
      },
      hoodie: {
        baseId: 'base_human_form',
        loadout: { base: 'base_human_form', hair: 'hair_form_bob', glasses: 'glasses_form_round', shirt: 'shirt_form_hoodie', pants: 'pants_form_trousers', shoes: 'shoes_form_sneakers' },
        shirtColor: '#5B2CE0',
        pantsColor: '#2A2F3D',
      },
      casual: {
        baseId: 'base_human_form_soft',
        loadout: { base: 'base_human_form_soft', hair: 'hair_form_long', shirt: 'shirt_form_tee', pants: 'pants_form_skirt', shoes: 'shoes_form_sneakers' },
        shirtColor: '#EC4859',
        pantsColor: '#365F94',
      },
      shorts: {
        baseId: 'base_human_form',
        loadout: { base: 'base_human_form', hair: 'hair_form_short', shirt: 'shirt_form_tee', pants: 'pants_form_shorts', shoes: 'shoes_form_sneakers' },
        shirtColor: '#0FA3A3',
        pantsColor: '#2A2F3D',
      },
    }
    const chosen = (!override && !useSaved) ? presetMap[pickMode as Exclude<QuickPick, 'saved'>] : null
    const baseId = override?.baseId ?? (useSaved ? (savedProfile.loadout.base ?? 'base_human_form') : chosen!.baseId)
    const loadout = override?.loadout ?? (useSaved ? savedProfile.loadout : chosen!.loadout)
    const res = await fetch('/api/classroom/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        seatId,
        studentId: override?.studentId || `stu-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        studentName: stuName,
        baseId,
        shirtId: loadout ? (loadout.shirt ?? null) : 'shirt_form_school',
        pantsId: loadout ? (loadout.pants ?? null) : 'pants_form_trousers',
        shirtColor: override?.shirtColor ?? (useSaved ? savedProfile.shirtColor : selectedShirtColor),
        pantsColor: override?.pantsColor ?? (useSaved ? savedProfile.pantsColor : PANTS_COLORS[nameIdx % PANTS_COLORS.length].hex),
        skinColor: override?.skinColor ?? (useSaved ? (savedProfile.skinColor ?? DEFAULT_SKIN_COLOR) : SKIN_COLORS[nameIdx % SKIN_COLORS.length].hex),
        hairColor: override?.hairColor ?? (useSaved ? (savedProfile.hairColor ?? DEFAULT_HAIR_COLOR) : HAIR_COLORS[nameIdx % HAIR_COLORS.length].hex),
        eyeColor: override?.eyeColor ?? (useSaved ? (savedProfile.eyeColor ?? DEFAULT_EYE_COLOR) : EYE_COLORS[nameIdx % EYE_COLORS.length].hex),
        ...(loadout ? { loadout } : {}),
      }),
    })
    const data = await res.json() as { ok: boolean, alreadyCheckedIn?: boolean, error?: string, record?: AttendanceRecord }
    if (data.alreadyCheckedIn) {
      showNotice(`Seat ${seatId} already scanned — walk skipped`, true)
      return
    }
    if (!data.ok) {
      showNotice(`Scan blocked: ${data.error || 'error'}`, true)
      return
    }
    if (enqueueLocally && data.record && !attendance.has(data.record.seatId)) {
      attendance.set(data.record.seatId, data.record)
      renderSeatGrid()
      showNotice(`${data.record.studentName} entering → seat ${data.record.seatId}`)
      if (force2d)
        render2dFallbackGrid()
      else
        view3d?.enqueueArrival(data.record)
    }
    if (!override?.studentName && !useSaved) {
      inpName.value = SAMPLE_NAMES[nameIdx % SAMPLE_NAMES.length]
      nameIdx++
    }
  }

  const stateRes = await fetch('/api/classroom/state')
  const stateData = await stateRes.json() as { attendance: AttendanceRecord[] }
  attendance = new Map(stateData.attendance.map(r => [r.seatId, r]))
  renderSeatGrid()
  if (force2d)
    render2dFallbackGrid()
  else
    await init3dIfNeeded()

  const es = new EventSource('/api/classroom/events')
  es.onmessage = (ev) => {
    if (disposed)
      return
    const msg = JSON.parse(ev.data) as
      | { type: 'checkin', record: AttendanceRecord }
      | { type: 'bulk_sync', attendance: AttendanceRecord[] }
      | { type: 'reset' }
      | { type: 'connected' }

    if (msg.type === 'checkin') {
      if (attendance.has(msg.record.seatId))
        return
      attendance.set(msg.record.seatId, msg.record)
      renderSeatGrid()
      showNotice(`${msg.record.studentName} entering → seat ${msg.record.seatId}`)
      if (force2d)
        render2dFallbackGrid()
      else
        view3d?.enqueueArrival(msg.record)
    }
    else if (msg.type === 'bulk_sync') {
      attendance = new Map(msg.attendance.map(r => [r.seatId, r]))
      renderSeatGrid()
      showNotice(`Loaded ${attendance.size} seated students`)
      if (force2d)
        render2dFallbackGrid()
      else
        void view3d?.syncBulkSeated(msg.attendance)
    }
    else if (msg.type === 'reset') {
      attendance.clear()
      renderSeatGrid()
      showNotice('Class cleared')
      if (force2d)
        render2dFallbackGrid()
      else
        view3d?.clearAll()
    }
  }

  // If user came from Editor "Save & Enter Class ->", walk their custom avatar right through the door!
  if (pendingAutoScanProfile) {
    const p = pendingAutoScanProfile
    pendingAutoScanProfile = null
    const empty = CLASSROOM_LAYOUT.seats.find(s => !attendance.has(s.seatId))
    if (empty) {
      void scanSeat(empty.seatId, {
        studentName: p.studentName,
        baseId: p.loadout.base ?? 'base_human_form',
        loadout: p.loadout,
        shirtColor: p.shirtColor,
        pantsColor: p.pantsColor,
        skinColor: p.skinColor,
        hairColor: p.hairColor,
        eyeColor: p.eyeColor,
      }, true)
    }
    else {
      showNotice('All 30 seats full — click Reset Class to walk in with your new avatar!', true)
    }
  }

  document.querySelector('#btn-edit-me')?.addEventListener('click', () => setTab('editor'))

  const setPickBtn = (mode: QuickPick, el: HTMLButtonElement) => {
    pickMode = mode
    ;[pickSaved, pickBoy, pickGirl, pickHoodie, pickCasual, pickShorts].forEach(b => b.classList.remove('active'))
    el.classList.add('active')
  }
  pickSaved.addEventListener('click', () => setPickBtn('saved', pickSaved))
  pickBoy.addEventListener('click', () => setPickBtn('boy', pickBoy))
  pickGirl.addEventListener('click', () => setPickBtn('girl', pickGirl))
  pickHoodie.addEventListener('click', () => setPickBtn('hoodie', pickHoodie))
  pickCasual.addEventListener('click', () => setPickBtn('casual', pickCasual))
  pickShorts.addEventListener('click', () => setPickBtn('shorts', pickShorts))

  document.querySelectorAll<HTMLButtonElement>('#cls-power button[data-power]').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#cls-power button[data-power]').forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      powerMode = btn.dataset.power as 'smart-120' | 'max-120' | 'eco'
      view3d?.setPowerMode(powerMode)
      if (powerMode === 'smart-120')
        showNotice('Smart 120Hz: native 120 FPS bursts, drops to 15 FPS when calm')
      else if (powerMode === 'max-120')
        showNotice('Max 120 FPS: uncapped native refresh rate while tab is visible')
      else
        showNotice('Eco Battery: 30 FPS moving, 0 FPS (0% GPU) when still')
    })
  })

  document.querySelectorAll<HTMLButtonElement>('#cls-shirt-swatches button').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#cls-shirt-swatches button').forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      selectedShirtColor = btn.dataset.shirtColor!
    })
  })

  btnJoystick.addEventListener('click', () => {
    showJoystick = !showJoystick
    btnJoystick.classList.toggle('active', showJoystick)
    btnJoystick.textContent = `Joystick: ${showJoystick ? 'ON' : 'OFF'}`
    syncTouchPads()
  })

  btn2d.classList.toggle('active', force2d)
  btn2d.addEventListener('click', () => {
    force2d = !force2d
    btn2d.classList.toggle('active', force2d)
    syncTouchPads()
    if (force2d) {
      view3d?.dispose()
      view3d = null
      render2dFallbackGrid()
    }
    else {
      void init3dIfNeeded()
    }
  })

  document.querySelector('#btn-scan-random')?.addEventListener('click', () => {
    const empty = CLASSROOM_LAYOUT.seats.filter(s => !attendance.has(s.seatId))
    if (!empty.length) {
      showNotice('All 30 seats are occupied', true)
      return
    }
    const pick = empty[Math.floor(Math.random() * empty.length)]
    void scanSeat(pick.seatId)
  })

  document.querySelector('#btn-scan-two')?.addEventListener('click', () => {
    const empty = CLASSROOM_LAYOUT.seats.filter(s => !attendance.has(s.seatId))
    if (empty.length < 2) {
      showNotice('Need at least 2 empty seats — click Reset Class', true)
      return
    }
    const a = empty[0]
    const b = empty[Math.min(7, empty.length - 1)]
    void Promise.all([
      scanSeat(a.seatId, {
        studentName: SAMPLE_NAMES[nameIdx % SAMPLE_NAMES.length],
        baseId: 'base_human',
        shirtColor: SHIRT_COLORS[3].hex,
      }),
      scanSeat(b.seatId, {
        studentName: SAMPLE_NAMES[(nameIdx + 1) % SAMPLE_NAMES.length],
        baseId: 'base_shiba',
        shirtColor: SHIRT_COLORS[4].hex,
      }),
    ])
    nameIdx += 2
  })

  document.querySelector('#btn-scan-dup')?.addEventListener('click', () => {
    void scanSeat(lastSeatScanned)
  })

  document.querySelector('#btn-fill-30')?.addEventListener('click', () => {
    void fetch('/api/classroom/fill-30', { method: 'POST' })
  })

  document.querySelector('#btn-open-tab')?.addEventListener('click', () => {
    window.open('/?tab=classroom', '_blank')
  })

  document.querySelector('#btn-reset')?.addEventListener('click', () => {
    void fetch('/api/classroom/reset', { method: 'POST' })
  })

  document.querySelectorAll<HTMLButtonElement>('#cls-cam button[data-cam]').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#cls-cam button[data-cam]').forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      const cam = btn.dataset.cam as 'overview' | 'door' | 'front' | 'teacher'
      view3d?.setCameraPreset(cam)
      if (cam === 'teacher') {
        if (!showJoystick) {
          showJoystick = true
          btnJoystick.classList.add('active')
          btnJoystick.textContent = 'Joystick: ON'
          syncTouchPads()
        }
        showNotice('Teacher Walk: Move joystick + Up/Down height, drag screen to look (WASD + E/Q)')
      }
    })
  })

  cleanupCurrent = () => {
    disposed = true
    es.close()
    if (noticeTimer)
      clearTimeout(noticeTimer)
    joystick.dispose()
    verticalPad.dispose()
    view3d?.dispose()
    view3d = null
  }
}

setTab(activeTab)
