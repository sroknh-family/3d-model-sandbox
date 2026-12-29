export type AvatarSlot
  = | 'base'
    | 'hair'
    | 'face'
    | 'glasses'
    | 'shirt'
    | 'pants'
    | 'shoes'
    | 'hat'

export type AvatarAnimName = 'idle' | 'walk' | 'sit_down' | 'sitting' | 'wave'

export type AvatarFormTag = 'human-form' | 'roblox' | 'stylized'

export interface AvatarItemDef {
  id: string
  name: string
  nameKm?: string
  slot: AvatarSlot
  file: string
  preview?: string
  price: number
  isFree: boolean
  isActive: boolean
  /** Optional style family tag used for clean Editor filtering. */
  form?: AvatarFormTag
  /** Base body region_* mesh names hidden when this item is equipped. */
  hides?: string[]
  /** Offset applied when worn on an animal base with top ears [x, y, z] in Three.js Y-up. */
  animalEarOffset?: [number, number, number]
  /** True for animal bases whose top ears trigger hat offset. */
  hasAnimalEars?: boolean
  /** True if primary garment material supports color swatch tinting. */
  tintable?: boolean
}

export type AvatarLoadout = Partial<Record<AvatarSlot, string | null>>

export interface StudentAvatarProfile {
  studentId: string
  studentName: string
  loadout: AvatarLoadout
  shirtColor: string
  pantsColor: string
  skinColor?: string
  hairColor?: string
  eyeColor?: string
  updatedAt: string
}
