import { DOOR_POS, type DeskDef, type SeatDef } from './layout.ts'

export interface Waypoint2D {
  x: number
  z: number
}

/**
 * Generates a collision-free corridor + aisle waypoint path from the front-left
 * classroom door directly behind the target seat's row and onto the chair anchor.
 * Zero desk crossings for all 30 seats (A1..E6).
 */
export function buildWalkPathToSeat(seat: SeatDef): Waypoint2D[] {
  const start: Waypoint2D = { x: DOOR_POS.x, z: DOOR_POS.z }
  const corridorTurn: Waypoint2D = { x: seat.aisleX, z: DOOR_POS.z }
  const rowAisle: Waypoint2D = { x: seat.aisleX, z: seat.rowBackZ }
  const behindSeat: Waypoint2D = { x: seat.x, z: seat.rowBackZ }
  const chair: Waypoint2D = { x: seat.x, z: seat.z }
  return [start, corridorTurn, rowAisle, behindSeat, chair]
}

/** Pure AABB segment intersection test (used by pathfinder.test.mjs). */
export function segmentHitsDesk(a: Waypoint2D, b: Waypoint2D, desk: DeskDef, pad = 0.04): boolean {
  const minX = desk.x - desk.width * 0.5 - pad
  const maxX = desk.x + desk.width * 0.5 + pad
  const minZ = desk.z - desk.depth * 0.5 - pad
  const maxZ = desk.z + desk.depth * 0.5 + pad

  let t0 = 0
  let t1 = 1
  const dx = b.x - a.x
  const dz = b.z - a.z

  const checks: Array<[number, number]> = [
    [-dx, a.x - minX],
    [dx, maxX - a.x],
    [-dz, a.z - minZ],
    [dz, maxZ - a.z],
  ]

  for (const [p, q] of checks) {
    if (Math.abs(p) < 1e-8) {
      if (q < 0)
        return false
    }
    else {
      const r = q / p
      if (p < 0) {
        if (r > t1)
          return false
        if (r > t0)
          t0 = r
      }
      else {
        if (r < t0)
          return false
        if (r < t1)
          t1 = r
      }
    }
  }
  return t0 <= t1
}

/**
 * Releases simultaneous arrivals one-by-one from the doorway so students
 * never spawn stacked on top of each other.
 */
export class EntranceQueue<T> {
  private items: T[] = []
  private cooldown = 0
  private readonly spacingSec: number

  constructor(spacingSec = 0.95) {
    this.spacingSec = spacingSec
  }

  enqueue(item: T): void {
    this.items.push(item)
  }

  get size(): number {
    return this.items.length
  }

  clear(): void {
    this.items = []
    this.cooldown = 0
  }

  /** Advance timer by dt seconds; returns next item when doorway clears. */
  tick(dt: number): T | null {
    if (this.cooldown > 0) {
      this.cooldown -= dt
      if (this.cooldown > 0)
        return null
    }
    if (this.items.length === 0)
      return null
    this.cooldown = this.spacingSec
    return this.items.shift() ?? null
  }
}
