import type { AvatarItemDef, AvatarSlot, StudentAvatarProfile } from './types'
import { DEFAULT_EYE_COLOR, DEFAULT_HAIR_COLOR, DEFAULT_PANTS_COLOR, DEFAULT_SKIN_COLOR } from './palette'
import fallbackCatalog from '../../data/avatar-catalog.json'

export interface SlotTabMeta {
  slot: AvatarSlot
  label: string
  optional: boolean
}

export const AVATAR_SLOTS: SlotTabMeta[] = [
  { slot: 'base', label: 'Base', optional: false },
  { slot: 'hair', label: 'Hair', optional: true },
  { slot: 'face', label: 'Face', optional: true },
  { slot: 'glasses', label: 'Glasses', optional: true },
  { slot: 'shirt', label: 'Shirt', optional: true },
  { slot: 'pants', label: 'Pants', optional: true },
  { slot: 'shoes', label: 'Shoes', optional: true },
  { slot: 'hat', label: 'Hat', optional: true },
]

let catalogItems: AvatarItemDef[] = (fallbackCatalog as AvatarItemDef[]).filter(i => i.isActive)
let catalogLoaded = false

export async function loadAvatarCatalog(force = false): Promise<AvatarItemDef[]> {
  if (catalogLoaded && !force)
    return catalogItems
  try {
    const res = await fetch('/api/avatar/catalog', { cache: 'no-store' })
    if (res.ok) {
      const data = await res.json() as { items?: AvatarItemDef[] }
      if (Array.isArray(data.items) && data.items.length > 0) {
        catalogItems = data.items.filter(i => i.isActive)
        catalogLoaded = true
      }
    }
  }
  catch {
    // Keep bundled fallback catalog if offline
  }
  return catalogItems
}

export function getCatalogItems(): AvatarItemDef[] {
  return catalogItems
}

export function getCatalogItemById(id: string | null | undefined): AvatarItemDef | undefined {
  if (!id)
    return undefined
  return catalogItems.find(item => item.id === id)
}

export function getItemsForSlot(slot: AvatarSlot): AvatarItemDef[] {
  return catalogItems.filter(item => item.slot === slot && item.isActive)
}

export function makeDefaultProfile(studentId = 'stu-me'): StudentAvatarProfile {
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
    pantsColor: DEFAULT_PANTS_COLOR,
    skinColor: DEFAULT_SKIN_COLOR,
    hairColor: DEFAULT_HAIR_COLOR,
    eyeColor: DEFAULT_EYE_COLOR,
    updatedAt: new Date().toISOString(),
  }
}

export async function fetchStudentProfile(studentId = 'stu-me'): Promise<StudentAvatarProfile> {
  try {
    const res = await fetch(`/api/avatar/profile?studentId=${encodeURIComponent(studentId)}`, { cache: 'no-store' })
    if (res.ok) {
      const data = await res.json() as { profile?: StudentAvatarProfile }
      if (data.profile)
        return data.profile
    }
  }
  catch {
    // Fallback to starter profile
  }
  return makeDefaultProfile(studentId)
}

export async function saveStudentProfile(
  profile: Pick<StudentAvatarProfile, 'studentId' | 'studentName' | 'loadout' | 'shirtColor' | 'pantsColor' | 'skinColor' | 'hairColor' | 'eyeColor'>,
): Promise<{ ok: boolean, profile?: StudentAvatarProfile, error?: string }> {
  const res = await fetch('/api/avatar/profile', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(profile),
  })
  return await res.json() as { ok: boolean, profile?: StudentAvatarProfile, error?: string }
}
