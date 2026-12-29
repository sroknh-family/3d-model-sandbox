import assert from 'node:assert/strict'
import { CLASSROOM_LAYOUT } from '../src/classroom/layout.ts'
import { buildWalkPathToSeat, segmentHitsDesk, EntranceQueue } from '../src/classroom/pathfinder.ts'

// 1. Every one of the 30 seats must have a collision-free path avoiding all 15 desks!
assert.equal(CLASSROOM_LAYOUT.seats.length, 30, 'Expected 30 seats (A1..E6)')
assert.equal(CLASSROOM_LAYOUT.desks.length, 15, 'Expected 15 double desks')

let collisions = 0
for (const seat of CLASSROOM_LAYOUT.seats) {
  const path = buildWalkPathToSeat(seat)
  assert.ok(path.length >= 4, `Seat ${seat.seatId} path too short`)
  const last = path[path.length - 1]
  assert.equal(last.x, seat.x)
  assert.equal(last.z, seat.z)

  for (let i = 0; i < path.length - 1; i++) {
    for (const desk of CLASSROOM_LAYOUT.desks) {
      if (segmentHitsDesk(path[i], path[i + 1], desk, 0.03)) {
        console.error(`COLLISION: seat ${seat.seatId} seg ${i} hits ${desk.id}`)
        collisions++
      }
    }
  }
}
assert.equal(collisions, 0, `Expected 0 desk collisions, got ${collisions}`)
console.log('PASS 1: All 30 seat walk paths avoid all 15 desks (0 collisions)')

// 2. Simultaneous scans release sequentially with doorway spacing
const q = new EntranceQueue(0.95)
q.enqueue('A1')
q.enqueue('B2')
assert.equal(q.tick(0.0), 'A1', 'First student enters immediately')
assert.equal(q.tick(0.5), null, 'Second student waits during cooldown')
assert.equal(q.tick(0.5), 'B2', 'Second student enters after spacing expires')
assert.equal(q.tick(1.0), null, 'Queue empty after both enter')
console.log('PASS 2: EntranceQueue spaces simultaneous arrivals sequentially')
