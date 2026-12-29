export interface SeatDef {
  seatId: string
  row: number
  col: number
  deskGroup: number
  code: string
  /** Seated avatar chair anchor (world X, Z). Avatar faces -Z (front chalkboard). */
  x: number
  z: number
  /** Nearest vertical aisle X used to walk cleanly around desks. */
  aisleX: number
  /** Safe Z corridor directly behind this seat's row (between chairs and next row's desk). */
  rowBackZ: number
}

export interface DeskDef {
  id: string
  row: number
  group: number
  x: number
  z: number
  width: number
  depth: number
  height: number
}

import type { AvatarLoadout } from '../avatar/types'

export interface AttendanceRecord {
  seatId: string
  studentId: string
  studentName: string
  baseId: string
  shirtId: string | null
  pantsId: string | null
  shirtColor?: string
  pantsColor?: string
  skinColor?: string
  hairColor?: string
  eyeColor?: string
  loadout?: AvatarLoadout
  checkedInAt: string
}

export const ROOM_WIDTH = 8.4
export const ROOM_DEPTH = 7.4
export const FRONT_CORRIDOR_Z = -2.20
export const DOOR_POS = { x: -3.75, z: -2.20 }
export const DOOR_FACING_YAW = Math.PI * 0.5 // facing +X into corridor

const ROW_LABELS = ['A', 'B', 'C', 'D', 'E'] as const
// 3 double-desk columns centered at X = -2.10, 0.00, +2.10
// Wide vertical aisles sit cleanly between them at X = -3.22, -1.05, +1.05, +3.22
const GROUP_CENTERS_X = [-2.10, 0.00, 2.10] as const
const DESK_W = 1.24
const DESK_D = 0.44
const DESK_H = 0.48
const CHAIR_OFFSET_Z = 0.36
const ROW_BACK_OFFSET_Z = 0.66
const ROW_START_Z = -1.45
const ROW_SPACING_Z = 1.15

function nearestAisleX(group: number, seatInPair: number): number {
  if (group === 0)
    return seatInPair === 0 ? -3.22 : -1.05
  if (group === 1)
    return seatInPair === 0 ? -1.05 : 1.05
  return seatInPair === 0 ? 1.05 : 3.22
}

export function buildClassroomLayout(): { seats: SeatDef[], desks: DeskDef[] } {
  const seats: SeatDef[] = []
  const desks: DeskDef[] = []

  for (let r = 0; r < 5; r++) {
    const deskZ = ROW_START_Z + r * ROW_SPACING_Z
    const chairZ = deskZ + CHAIR_OFFSET_Z
    const rowBackZ = deskZ + ROW_BACK_OFFSET_Z

    for (let g = 0; g < 3; g++) {
      const gx = GROUP_CENTERS_X[g]
      desks.push({
        id: `D-${ROW_LABELS[r]}${g + 1}`,
        row: r,
        group: g,
        x: gx,
        z: deskZ,
        width: DESK_W,
        depth: DESK_D,
        height: DESK_H,
      })

      for (let pair = 0; pair < 2; pair++) {
        const col = g * 2 + pair
        const seatId = `${ROW_LABELS[r]}${col + 1}`
        const seatX = gx + (pair === 0 ? -0.32 : 0.32)
        seats.push({
          seatId,
          row: r,
          col,
          deskGroup: g,
          code: `SEAT-${seatId}`,
          x: Number(seatX.toFixed(3)),
          z: Number(chairZ.toFixed(3)),
          aisleX: nearestAisleX(g, pair),
          rowBackZ: Number(rowBackZ.toFixed(3)),
        })
      }
    }
  }

  return { seats, desks }
}

export const CLASSROOM_LAYOUT = buildClassroomLayout()
export const CHAIR_SEAT_HEIGHT = 0.23
export const AVATAR_SEATED_YAW = Math.PI // Facing -Z front chalkboard
