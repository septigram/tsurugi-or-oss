/** Canvas rendering for container wireframe and boxes. */

import { color as d3Color } from 'd3-color'
import { entityFillColor } from '../../utils/entityColors'

import type { CameraState } from './camera'
import {
  BOX_FACES,
  CONTAINER_EDGES,
  boxVertices,
  containerCenter,
  projectPoint,
  type Vec3,
} from './projection'

export interface RenderBox {
  box_id: number
  type_id: number
  x: number
  y: number
  z: number
  width: number
  height: number
  depth: number
}

export interface FaceDraw {
  boxId: number
  points: { x: number; y: number }[]
  depth: number
  fill: string
  stroke: string
}

function boxColors(typeId: number, alpha: number): { fill: string; stroke: string } {
  const edgeBase = entityFillColor(typeId)
  const c = d3Color(edgeBase)
  if (!c) {
    return {
      fill: `rgba(160,160,160,${alpha})`,
      stroke: 'rgb(120,120,120)',
    }
  }
  return {
    // Face is a brighter version of the edge color.
    fill: c.brighter(1.2).copy({ opacity: alpha }).formatRgb(),
    stroke: c.formatRgb(),
  }
}

export function collectFaces(
  boxes: RenderBox[],
  container: { width: number; height: number; depth: number },
  camera: CameraState,
  scale: number,
  canvasWidth: number,
  canvasHeight: number,
): FaceDraw[] {
  const center = containerCenter(container.depth, container.width, container.height)
  const faces: FaceDraw[] = []
  for (const box of boxes) {
    const colors = boxColors(box.type_id, 0.42)
    const verts = boxVertices(box)
    for (const face of BOX_FACES) {
      const projected = face.map((idx) =>
        projectPoint(verts[idx], center, camera, scale, canvasWidth, canvasHeight),
      )
      const depth = projected.reduce((sum, p) => sum + p.depth, 0) / projected.length
      faces.push({
        boxId: box.box_id,
        points: projected.map((p) => p.screen),
        depth,
        fill: colors.fill,
        stroke: colors.stroke,
      })
    }
  }
  faces.sort((a, b) => a.depth - b.depth)
  return faces
}

export function drawScene(
  ctx: CanvasRenderingContext2D,
  boxes: RenderBox[],
  container: { width: number; height: number; depth: number },
  camera: CameraState,
  scale: number,
  selectedBoxId: number | null,
): void {
  const { width: cw, height: ch } = ctx.canvas
  ctx.clearRect(0, 0, cw, ch)

  const center = containerCenter(container.depth, container.width, container.height)
  const faces = collectFaces(boxes, container, camera, scale, cw, ch)
  for (const face of faces) {
    ctx.beginPath()
    face.points.forEach((p, i) => {
      if (i === 0) ctx.moveTo(p.x, p.y)
      else ctx.lineTo(p.x, p.y)
    })
    ctx.closePath()
    ctx.fillStyle = face.fill
    ctx.fill()
    ctx.strokeStyle = face.stroke
    ctx.lineWidth = selectedBoxId === face.boxId ? 2 : 1
    ctx.stroke()
  }

  const cVerts = boxVertices({
    x: 0,
    y: 0,
    z: 0,
    width: container.width,
    height: container.height,
    depth: container.depth,
  })
  ctx.strokeStyle = '#212121'
  ctx.lineWidth = 2
  for (const [a, b] of CONTAINER_EDGES) {
    const pa = projectPoint(cVerts[a], center, camera, scale, cw, ch).screen
    const pb = projectPoint(cVerts[b], center, camera, scale, cw, ch).screen
    ctx.beginPath()
    ctx.moveTo(pa.x, pa.y)
    ctx.lineTo(pb.x, pb.y)
    ctx.stroke()
  }
}

export function containerVertices(container: {
  width: number
  height: number
  depth: number
}): Vec3[] {
  return boxVertices({
    x: 0,
    y: 0,
    z: 0,
    width: container.width,
    height: container.height,
    depth: container.depth,
  })
}
