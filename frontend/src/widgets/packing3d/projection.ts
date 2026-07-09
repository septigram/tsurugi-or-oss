/** 3D vector utilities and orthographic projection. */

import type { CameraState } from './camera'

export interface Vec3 {
  x: number
  y: number
  z: number
}

export interface Vec2 {
  x: number
  y: number
}

export interface ProjectedPoint {
  screen: Vec2
  depth: number
}

function rotateY(p: Vec3, angle: number): Vec3 {
  const c = Math.cos(angle)
  const s = Math.sin(angle)
  return { x: p.x * c + p.z * s, y: p.y, z: -p.x * s + p.z * c }
}

function rotateX(p: Vec3, angle: number): Vec3 {
  const c = Math.cos(angle)
  const s = Math.sin(angle)
  return { x: p.x, y: p.y * c - p.z * s, z: p.y * s + p.z * c }
}

export function projectPoint(
  point: Vec3,
  center: Vec3,
  camera: CameraState,
  scale: number,
  canvasWidth: number,
  canvasHeight: number,
): ProjectedPoint {
  const rel = {
    x: point.x - center.x,
    y: point.y - center.y,
    z: point.z - center.z,
  }
  const rotated = rotateX(rotateY(rel, -camera.azimuth), -camera.elevation)
  const screen = {
    x: canvasWidth / 2 + rotated.x * scale,
    y: canvasHeight / 2 - rotated.y * scale,
  }
  return { screen, depth: rotated.z }
}

export function containerCenter(depth: number, width: number, height: number): Vec3 {
  return { x: depth / 2, y: width / 2, z: height / 2 }
}

export function computeScale(
  depth: number,
  width: number,
  height: number,
  camera: CameraState,
  canvasWidth: number,
  canvasHeight: number,
  padding = 40,
): number {
  const center = containerCenter(depth, width, height)
  const corners: Vec3[] = [
    { x: 0, y: 0, z: 0 },
    { x: depth, y: 0, z: 0 },
    { x: 0, y: width, z: 0 },
    { x: depth, y: width, z: 0 },
    { x: 0, y: 0, z: height },
    { x: depth, y: 0, z: height },
    { x: 0, y: width, z: height },
    { x: depth, y: width, z: height },
  ]
  let maxSpan = 1
  for (const corner of corners) {
    const rel = {
      x: corner.x - center.x,
      y: corner.y - center.y,
      z: corner.z - center.z,
    }
    const rotated = rotateX(rotateY(rel, -camera.azimuth), -camera.elevation)
    maxSpan = Math.max(maxSpan, Math.abs(rotated.x), Math.abs(rotated.y))
  }
  const usable = Math.min(canvasWidth, canvasHeight) - padding * 2
  return usable / (2 * maxSpan)
}

export function boxVertices(box: {
  x: number
  y: number
  z: number
  width: number
  height: number
  depth: number
}): Vec3[] {
  const { x, y, z, width: w, height: h, depth: d } = box
  return [
    { x, y, z },
    { x: x + d, y, z },
    { x: x + d, y: y + w, z },
    { x, y: y + w, z },
    { x, y, z: z + h },
    { x: x + d, y, z: z + h },
    { x: x + d, y: y + w, z: z + h },
    { x, y: y + w, z: z + h },
  ]
}

export const BOX_FACES: number[][] = [
  [0, 1, 2, 3],
  [4, 5, 6, 7],
  [0, 1, 5, 4],
  [1, 2, 6, 5],
  [2, 3, 7, 6],
  [3, 0, 4, 7],
]

export const CONTAINER_EDGES: [number, number][] = [
  [0, 1],
  [1, 2],
  [2, 3],
  [3, 0],
  [4, 5],
  [5, 6],
  [6, 7],
  [7, 4],
  [0, 4],
  [1, 5],
  [2, 6],
  [3, 7],
]
