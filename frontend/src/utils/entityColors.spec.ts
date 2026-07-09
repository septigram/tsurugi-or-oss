import { describe, expect, it } from 'vitest'
import { entityFillColor, entityHue } from './entityColors'

describe('entityColors', () => {
  it('uses golden-angle hue', () => {
    expect(entityHue(0)).toBe(0)
    expect(entityHue(1)).toBeCloseTo(137.508, 2)
  })

  it('returns hsl fill color', () => {
    expect(entityFillColor(2)).toBe(`hsl(${entityHue(2)}, 50%, 30%)`)
  })
})
