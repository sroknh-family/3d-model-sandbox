import fs from 'node:fs'
import path from 'node:path'
import type { IncomingMessage, ServerResponse } from 'node:http'
import type { Plugin } from 'vite'
import { CLASSROOM_LAYOUT, type AttendanceRecord } from '../src/classroom/layout'
import {
  DEFAULT_EYE_COLOR,
  DEFAULT_HAIR_COLOR,
  DEFAULT_PANTS_COLOR,
  DEFAULT_SHIRT_COLOR,
  DEFAULT_SKIN_COLOR,
  EYE_COLORS,
  HAIR_COLORS,
  normalizeHex,
  PANTS_COLORS,
  SHIRT_COLORS,
  SKIN_COLORS,
} from '../src/avatar/palette'
import type { AvatarItemDef, AvatarLoadout, StudentAvatarProfile } from '../src/avatar/types'

interface ClassroomStateFile {
  attendance: Record<string, AttendanceRecord>
}

interface StudentProfilesFile {
  profiles: Record<string, StudentAvatarProfile>
}

const DEMO_NAMES = [
  'Sokha', 'Dara', 'Vanna', 'Bopha', 'Rith', 'Sreymom',
  'Kosal', 'Maly', 'Narith', 'Pisey', 'Sothea', 'Chanda',
  'Ratanak', 'Sovann', 'Kanha', 'Visal', 'Leakhena', 'Pich',
  'Chamroeun', 'Chenda', 'Sophal', 'Sreyneang', 'Vireak', 'Nita',
  'Mony', 'Kea', 'Bunna', 'Sina', 'Thy', 'Rachana',
]

function readBody(req: IncomingMessage): Promise<string> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = []
    req.on('data', c => chunks.push(Buffer.from(c)))
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf-8')))
    req.on('error', reject)
  })
}

function sendJson(res: ServerResponse, status: number, body: unknown) {
  res.statusCode = status
  res.setHeader('Content-Type', 'application/json')
  res.setHeader('Cache-Control', 'no-store')
  res.end(JSON.stringify(body))
}

export function classroomApiPlugin(): Plugin {
  const dataDir = path.resolve(process.cwd(), 'data')
  const statePath = path.join(dataDir, 'classroom-state.json')
  const catalogPath = path.join(dataDir, 'avatar-catalog.json')
  const profilesPath = path.join(dataDir, 'student-profiles.json')
  const sseClients = new Set<ServerResponse>()

  function loadCatalog(): AvatarItemDef[] {
    try {
      if (fs.existsSync(catalogPath)) {
        const parsed = JSON.parse(fs.readFileSync(catalogPath, 'utf-8')) as AvatarItemDef[]
        if (Array.isArray(parsed))
          return parsed
      }
    }
    catch {
      // Fallback empty
    }
    return []
  }

  function loadProfiles(): StudentProfilesFile {
    try {
      if (fs.existsSync(profilesPath)) {
        const parsed = JSON.parse(fs.readFileSync(profilesPath, 'utf-8')) as StudentProfilesFile
        if (parsed && typeof parsed.profiles === 'object' && parsed.profiles !== null)
          return parsed
      }
    }
    catch {
      // Fallback empty
    }
    return { profiles: {} }
  }

  function saveProfiles(file: StudentProfilesFile) {
    fs.mkdirSync(dataDir, { recursive: true })
    fs.writeFileSync(profilesPath, JSON.stringify(file, null, 2), 'utf-8')
  }

  function defaultProfile(studentId: string): StudentAvatarProfile {
    return {
      studentId,
      studentName: 'Sokha',
      loadout: {
        base: 'base_human_form',
        hair: 'hair_form_short',
        face: null,
        glasses: null,
        shirt: 'shirt_form_school',
        pants: 'pants_form_trousers',
        shoes: 'shoes_form_loafers',
        hat: null,
      },
      shirtColor: '#F4F6FA',
      pantsColor: '#1F3258',
      skinColor: DEFAULT_SKIN_COLOR,
      hairColor: DEFAULT_HAIR_COLOR,
      eyeColor: DEFAULT_EYE_COLOR,
      updatedAt: new Date().toISOString(),
    }
  }

  function loadState(): ClassroomStateFile {
    try {
      if (fs.existsSync(statePath)) {
        const parsed = JSON.parse(fs.readFileSync(statePath, 'utf-8')) as ClassroomStateFile
        if (parsed && typeof parsed.attendance === 'object' && parsed.attendance !== null)
          return parsed
      }
    }
    catch {
      // Fallback to empty state
    }
    return { attendance: {} }
  }

  function saveState(state: ClassroomStateFile) {
    fs.mkdirSync(dataDir, { recursive: true })
    fs.writeFileSync(statePath, JSON.stringify(state, null, 2), 'utf-8')
  }

  function sanitizeLoadout(raw: AvatarLoadout | undefined, catalog: AvatarItemDef[]): { ok: true, loadout: AvatarLoadout } | { ok: false, error: string } {
    const byId = new Map(catalog.map(i => [i.id, i]))
    const out: AvatarLoadout = {
      base: 'base_human',
      hair: null,
      face: null,
      glasses: null,
      shirt: null,
      pants: null,
      shoes: null,
      hat: null,
    }
    if (!raw || typeof raw !== 'object')
      return { ok: true, loadout: out }

    const slots: (keyof AvatarLoadout)[] = ['base', 'hair', 'face', 'glasses', 'shirt', 'pants', 'shoes', 'hat']
    for (const slot of slots) {
      const id = raw[slot]
      if (id === null || id === undefined || id === '') {
        if (slot !== 'base')
          out[slot] = null
        continue
      }
      const item = byId.get(String(id))
      if (!item || !item.isActive || item.slot !== slot) {
        return { ok: false, error: `INVALID_ITEM_${slot.toUpperCase()}:${String(id)}` }
      }
      out[slot] = item.id
    }
    return { ok: true, loadout: out }
  }

  function broadcast(payload: unknown) {
    const msg = `data: ${JSON.stringify(payload)}\n\n`
    for (const client of Array.from(sseClients)) {
      try {
        client.write(msg)
      }
      catch {
        sseClients.delete(client)
      }
    }
  }

  return {
    name: 'classroom-api-sse',
    configureServer(server) {
      const seatSet = new Set(CLASSROOM_LAYOUT.seats.map(s => s.seatId))

      const heartbeat = setInterval(() => {
        for (const client of Array.from(sseClients)) {
          try {
            client.write(': ping\n\n')
          }
          catch {
            sseClients.delete(client)
          }
        }
      }, 15_000)

      server.httpServer?.on('close', () => clearInterval(heartbeat))

      server.middlewares.use(async (req, res, next) => {
        const url = new URL(req.url || '/', 'http://localhost')
        const pathname = url.pathname

        if (pathname === '/api/avatar/catalog' && req.method === 'GET') {
          const items = loadCatalog().filter(i => i.isActive)
          sendJson(res, 200, { items })
          return
        }

        if (pathname === '/api/avatar/profile' && req.method === 'GET') {
          const studentId = (url.searchParams.get('studentId') || 'stu-me').trim().slice(0, 48)
          const store = loadProfiles()
          const profile = store.profiles[studentId] ?? defaultProfile(studentId)
          sendJson(res, 200, { ok: true, profile })
          return
        }

        if (pathname === '/api/avatar/profile' && req.method === 'POST') {
          try {
            const raw = await readBody(req)
            const body = JSON.parse(raw || '{}') as Partial<StudentAvatarProfile>
            const studentId = String(body.studentId || 'stu-me').trim().slice(0, 48)
            const catalog = loadCatalog()
            const check = sanitizeLoadout(body.loadout, catalog)
            if (!check.ok) {
              sendJson(res, 400, { ok: false, error: check.error })
              return
            }
            const profile: StudentAvatarProfile = {
              studentId,
              studentName: String(body.studentName || 'Sokha').trim().slice(0, 24) || 'Sokha',
              loadout: check.loadout,
              shirtColor: normalizeHex(body.shirtColor, DEFAULT_SHIRT_COLOR),
              pantsColor: normalizeHex(body.pantsColor, DEFAULT_PANTS_COLOR),
              skinColor: normalizeHex(body.skinColor, DEFAULT_SKIN_COLOR),
              hairColor: normalizeHex(body.hairColor, DEFAULT_HAIR_COLOR),
              eyeColor: normalizeHex(body.eyeColor, DEFAULT_EYE_COLOR),
              updatedAt: new Date().toISOString(),
            }
            const store = loadProfiles()
            store.profiles[studentId] = profile
            saveProfiles(store)
            sendJson(res, 200, { ok: true, profile })
          }
          catch {
            sendJson(res, 400, { ok: false, error: 'BAD_JSON' })
          }
          return
        }

        if (pathname === '/api/classroom/state' && req.method === 'GET') {
          const state = loadState()
          sendJson(res, 200, {
            seats: CLASSROOM_LAYOUT.seats,
            attendance: Object.values(state.attendance),
            serverTime: new Date().toISOString(),
          })
          return
        }

        if (pathname === '/api/classroom/events' && req.method === 'GET') {
          res.writeHead(200, {
            'Content-Type': 'text/event-stream',
            'Cache-Control': 'no-cache, no-transform',
            'Connection': 'keep-alive',
          })
          res.write(`data: ${JSON.stringify({ type: 'connected', ts: Date.now() })}\n\n`)
          sseClients.add(res)
          req.on('close', () => sseClients.delete(res))
          return
        }

        if (pathname === '/api/classroom/scan' && req.method === 'POST') {
          try {
            const raw = await readBody(req)
            const body = JSON.parse(raw || '{}') as Partial<AttendanceRecord>
            const seatId = String(body.seatId ?? '').toUpperCase().trim()
            if (!seatSet.has(seatId)) {
              sendJson(res, 400, { ok: false, error: 'INVALID_SEAT', message: `Unknown seat ${seatId}` })
              return
            }

            const state = loadState()
            const existingAtSeat = state.attendance[seatId]
            if (existingAtSeat) {
              sendJson(res, 200, { ok: true, alreadyCheckedIn: true, record: existingAtSeat })
              return
            }

            const studentId = String(body.studentId || `stu-${seatId.toLowerCase()}-${Date.now()}`).trim()
            const alreadySeated = Object.values(state.attendance).find(r => r.studentId === studentId)
            if (alreadySeated) {
              sendJson(res, 409, {
                ok: false,
                error: 'STUDENT_ALREADY_SEATED',
                seatId: alreadySeated.seatId,
                record: alreadySeated,
              })
              return
            }

            const catalog = loadCatalog()
            const validBaseIds = new Set(catalog.filter(i => i.slot === 'base' && i.isActive).map(i => i.id))
            const baseId = validBaseIds.has(String(body.baseId)) ? String(body.baseId) : 'base_human'

            let sanitizedLoadout: AvatarLoadout | undefined
            if (body.loadout) {
              const check = sanitizeLoadout({ ...body.loadout, base: baseId }, catalog)
              if (check.ok)
                sanitizedLoadout = check.loadout
            }

            const shirtId = sanitizedLoadout ? (sanitizedLoadout.shirt ?? null) : (body.shirtId === null ? null : (body.shirtId || 'shirt_school_white'))
            const pantsId = sanitizedLoadout ? (sanitizedLoadout.pants ?? null) : (body.pantsId === null ? null : (body.pantsId || 'pants_school_navy'))

            const record: AttendanceRecord = {
              seatId,
              studentId,
              studentName: String(body.studentName || seatId).trim().slice(0, 24),
              baseId,
              shirtId,
              pantsId,
              shirtColor: normalizeHex(body.shirtColor, DEFAULT_SHIRT_COLOR),
              pantsColor: normalizeHex(body.pantsColor, DEFAULT_PANTS_COLOR),
              skinColor: normalizeHex(body.skinColor, DEFAULT_SKIN_COLOR),
              hairColor: normalizeHex(body.hairColor, DEFAULT_HAIR_COLOR),
              eyeColor: normalizeHex(body.eyeColor, DEFAULT_EYE_COLOR),
              ...(sanitizedLoadout ? { loadout: sanitizedLoadout } : {}),
              checkedInAt: new Date().toISOString(),
            }
            state.attendance[seatId] = record
            saveState(state)
            broadcast({ type: 'checkin', record })
            sendJson(res, 200, { ok: true, alreadyCheckedIn: false, record })
          }
          catch {
            sendJson(res, 400, { ok: false, error: 'BAD_JSON' })
          }
          return
        }

        if (pathname === '/api/classroom/fill-30' && req.method === 'POST') {
          const state = loadState()
          const usedNames = new Set(Object.values(state.attendance).map(r => r.studentName))
          const freeNames = DEMO_NAMES.filter(n => !usedNames.has(n))
          let ni = 0
          CLASSROOM_LAYOUT.seats.forEach((seat, idx) => {
            if (state.attendance[seat.seatId])
              return
            const name = freeNames[ni] ?? DEMO_NAMES[idx % DEMO_NAMES.length]
            ni++
            // Diverse realistic Human Form classroom cast!
            const isSoft = idx % 2 === 1
            const baseId = isSoft ? 'base_human_form_soft' : 'base_human_form'
            const hairChoices = isSoft
              ? ['hair_form_bob', 'hair_form_long', 'hair_form_ponytail']
              : ['hair_form_short', 'hair_form_bob']
            const hairId = hairChoices[idx % hairChoices.length]
            const mod = idx % 5
            let shirtId = 'shirt_form_school'
            let pantsId = isSoft ? 'pants_form_skirt' : 'pants_form_trousers'
            let shoesId = 'shoes_form_loafers'
            let shirtColor = '#F4F6FA'
            let pantsColor = '#1F3258'
            if (mod === 1) {
              // Avoid hoodie + long hair overlap: swap to bob/ponytail or school shirt
              shirtId = hairId === 'hair_form_long' ? 'shirt_form_school' : 'shirt_form_hoodie'
              pantsId = isSoft ? 'pants_form_skirt' : 'pants_form_trousers'
              shoesId = 'shoes_form_sneakers'
              shirtColor = SHIRT_COLORS[(idx + 1) % SHIRT_COLORS.length].hex
              pantsColor = PANTS_COLORS[idx % PANTS_COLORS.length].hex
            }
            else if (mod === 2) {
              shirtId = 'shirt_form_tee'
              pantsId = 'pants_form_shorts'
              shoesId = 'shoes_form_sneakers'
              shirtColor = SHIRT_COLORS[(idx + 2) % SHIRT_COLORS.length].hex
              pantsColor = '#2A2F3D'
            }
            else if (mod === 3) {
              shirtId = 'shirt_form_school'
              pantsId = 'pants_form_trousers'
              shoesId = 'shoes_form_loafers'
              shirtColor = '#F4F6FA'
              pantsColor = '#1F3258'
            }
            else if (mod === 4) {
              shirtId = 'shirt_form_tee'
              pantsId = isSoft ? 'pants_form_skirt' : 'pants_form_trousers'
              shoesId = 'shoes_form_sneakers'
              shirtColor = SHIRT_COLORS[(idx + 4) % SHIRT_COLORS.length].hex
              pantsColor = '#365F94'
            }
            const loadout: AvatarLoadout = {
              base: baseId,
              hair: hairId,
              face: null,
              glasses: idx % 6 === 2 ? 'glasses_form_round' : null,
              shirt: shirtId,
              pants: pantsId,
              shoes: shoesId,
              hat: null,
            }
            state.attendance[seat.seatId] = {
              seatId: seat.seatId,
              studentId: `demo-${seat.seatId.toLowerCase()}`,
              studentName: name,
              baseId,
              shirtId,
              pantsId,
              shirtColor,
              pantsColor,
              skinColor: SKIN_COLORS[idx % SKIN_COLORS.length].hex,
              hairColor: HAIR_COLORS[(idx * 2) % HAIR_COLORS.length].hex,
              eyeColor: EYE_COLORS[idx % EYE_COLORS.length].hex,
              loadout,
              checkedInAt: new Date().toISOString(),
            }
          })
          saveState(state)
          const list = Object.values(state.attendance)
          broadcast({ type: 'bulk_sync', attendance: list })
          sendJson(res, 200, { ok: true, count: list.length, attendance: list })
          return
        }

        if (pathname === '/api/classroom/reset' && req.method === 'POST') {
          saveState({ attendance: {} })
          broadcast({ type: 'reset' })
          sendJson(res, 200, { ok: true })
          return
        }

        next()
      })
    },
  }
}
