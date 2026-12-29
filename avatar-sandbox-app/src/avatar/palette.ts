export interface SwatchColor {
  id: string
  label: string
  hex: string
}

export const SHIRT_COLORS: SwatchColor[] = [
  { id: 'white', label: 'White', hex: '#F4F6FA' },
  { id: 'violet', label: 'Violet', hex: '#5B2CE0' },
  { id: 'teal', label: 'Teal', hex: '#0FA3A3' },
  { id: 'coral', label: 'Coral', hex: '#EC4859' },
  { id: 'amber', label: 'Amber', hex: '#F5A623' },
  { id: 'sky', label: 'Sky', hex: '#2589F5' },
  { id: 'mint', label: 'Mint', hex: '#2BC44D' },
]

export const PANTS_COLORS: SwatchColor[] = [
  { id: 'navy', label: 'Navy', hex: '#1F3258' },
  { id: 'charcoal', label: 'Slate', hex: '#2A2F3D' },
  { id: 'denim', label: 'Denim', hex: '#365F94' },
  { id: 'forest', label: 'Forest', hex: '#1E5B45' },
  { id: 'plum', label: 'Plum', hex: '#4B276B' },
]

export const SKIN_COLORS: SwatchColor[] = [
  { id: 'porcelain', label: 'Porcelain', hex: '#FFE2CE' },
  { id: 'warm-light', label: 'Warm Light', hex: '#F4C8AA' },
  { id: 'golden', label: 'Golden', hex: '#E0AA80' },
  { id: 'tan', label: 'Warm Tan', hex: '#C6895B' },
  { id: 'bronze', label: 'Bronze', hex: '#9A643F' },
  { id: 'espresso', label: 'Deep Espresso', hex: '#68422B' },
]

export const HAIR_COLORS: SwatchColor[] = [
  { id: 'black', label: 'Jet Black', hex: '#1F1D24' },
  { id: 'espresso', label: 'Espresso', hex: '#342724' },
  { id: 'chestnut', label: 'Chestnut', hex: '#6B402A' },
  { id: 'auburn', label: 'Auburn', hex: '#9A4B2E' },
  { id: 'honey', label: 'Honey Blonde', hex: '#CFA05E' },
  { id: 'ash', label: 'Silver Ash', hex: '#7D8291' },
  { id: 'burgundy', label: 'Berry Plum', hex: '#6E2B48' },
]

export const EYE_COLORS: SwatchColor[] = [
  { id: 'brown', label: 'Warm Brown', hex: '#4B2E20' },
  { id: 'sapphire', label: 'Sapphire', hex: '#2B5BB5' },
  { id: 'amber', label: 'Golden Amber', hex: '#BA7E2C' },
  { id: 'emerald', label: 'Emerald', hex: '#2F8A62' },
  { id: 'violet', label: 'Amethyst', hex: '#6E46B8' },
]

export const DEFAULT_SHIRT_COLOR = SHIRT_COLORS[0].hex
export const DEFAULT_PANTS_COLOR = PANTS_COLORS[0].hex
export const DEFAULT_SKIN_COLOR = SKIN_COLORS[1].hex
export const DEFAULT_HAIR_COLOR = HAIR_COLORS[1].hex
export const DEFAULT_EYE_COLOR = EYE_COLORS[0].hex

/** Bright pennant & notebook accents for the classroom environment. */
export const CLASSROOM_ACCENT_HEX = [
  '#EC4859',
  '#F5A623',
  '#2BC44D',
  '#2589F5',
  '#5B2CE0',
  '#0FA3A3',
] as const

export function normalizeHex(hex: string | null | undefined, fallback: string): string {
  if (!hex)
    return fallback
  const trimmed = hex.trim()
  return /^#[0-9a-fA-F]{6}$/.test(trimmed) ? trimmed.toUpperCase() : fallback
}
