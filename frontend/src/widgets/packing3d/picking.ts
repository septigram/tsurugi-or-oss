/** Hit testing for projected box faces. */

import type { CameraState } from './camera'
import { collectFaces, type RenderBox } from './render'
import { containerCenter, projectPoint } from './projection'

function pointInPolygon(x: number, y: number, polygon: { x: number; y: number }[]): boolean {
  let inside = false
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const xi = polygon[i].x
    const yi = polygon[i].y
    const xj = polygon[j].x
    const yj = polygon[j].y
    const intersect = yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi
    if (intersect) inside = !inside
  }
  return inside
}

export function pickBoxAt(
  clientX: number,
  clientY: number,
  canvas: HTMLCanvasElement,
  boxes: RenderBox[],
  container: { width: number; height: number; depth: number },
  camera: CameraState,
  scale: number,
): RenderBox | null {
  const rect = canvas.getBoundingClientRect()
  const x = ((clientX - rect.left) / rect.width) * canvas.width
  const y = ((clientY - rect.top) / rect.height) * canvas.height

  const faces = collectFaces(boxes, container, camera, scale, canvas.width, canvas.height)
  let best: { boxId: number; depth: number } | null = null
  for (const face of faces) {
    if (!pointInPolygon(x, y, face.points)) continue
    if (!best || face.depth > best.depth) {
      best = { boxId: face.boxId, depth: face.depth }
    }
  }
  if (!best) return null
  return boxes.find((b) => b.box_id === best!.boxId) ?? null
}

export function projectTooltipPosition(
  box: RenderBox,
  container: { width: number; height: number; depth: number },
  camera: CameraState,
  scale: number,
  canvas: HTMLCanvasElement,
  offsetX = 12,
  offsetY = 12,
): { x: number; y: number } {
  const center = containerCenter(container.depth, container.width, container.height)
  const mid = {
    x: box.x + box.depth / 2,
    y: box.y + box.width / 2,
    z: box.z + box.height / 2,
  }
  const p = projectPoint(mid, center, camera, scale, canvas.width, canvas.height).screen
  const rect = canvas.getBoundingClientRect()
  return {
    x: rect.left + (p.x / canvas.width) * rect.width + offsetX,
    y: rect.top + (p.y / canvas.height) * rect.height + offsetY,
  }
}
