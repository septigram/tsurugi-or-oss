/** Golden-angle hue for task / vehicle IDs (shared by timeline & route widgets). */

export function entityHue(id: number): number {
  return (id * 137.508) % 360
}

export function entityFillColor(id: number): string {
  // Use comma-separated hsl() for broad parser compatibility (canvas/d3).
  return `hsl(${entityHue(id)}, 50%, 30%)`
}
