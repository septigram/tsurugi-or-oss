import { describe, expect, it } from 'vitest'

import { DEFAULT_CAMERA, autoDistance } from './camera'
import { computeScale, containerCenter, projectPoint } from './projection'

describe('packing3d projection', () => {
  it('projects container center near canvas center', () => {
    const center = containerCenter(600, 240, 200)
    const canvasW = 400
    const canvasH = 320
    const scale = computeScale(600, 240, 200, DEFAULT_CAMERA, canvasW, canvasH)
    const p = projectPoint(center, center, DEFAULT_CAMERA, scale, canvasW, canvasH)
    expect(Math.abs(p.screen.x - canvasW / 2)).toBeLessThan(2)
    expect(Math.abs(p.screen.y - canvasH / 2)).toBeLessThan(2)
  })

  it('autoDistance scales with container span', () => {
    expect(autoDistance(600, 240, 200)).toBeGreaterThan(autoDistance(100, 100, 100))
  })
})
