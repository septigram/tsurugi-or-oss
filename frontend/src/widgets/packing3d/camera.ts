/** Spherical camera for orthographic 3D view. */

export interface CameraState {
  azimuth: number
  elevation: number
  distance: number
}

export const DEFAULT_CAMERA: CameraState = {
  azimuth: (45 * Math.PI) / 180,
  elevation: (30 * Math.PI) / 180,
  distance: 1,
}

const ELEVATION_MIN = (5 * Math.PI) / 180
const ELEVATION_MAX = (85 * Math.PI) / 180

export function clampCamera(camera: CameraState, minDistance: number, maxDistance: number): CameraState {
  return {
    azimuth: camera.azimuth,
    elevation: Math.min(ELEVATION_MAX, Math.max(ELEVATION_MIN, camera.elevation)),
    distance: Math.min(maxDistance, Math.max(minDistance, camera.distance)),
  }
}

export function rotateCamera(
  camera: CameraState,
  deltaAzimuth: number,
  deltaElevation: number,
  minDistance: number,
  maxDistance: number,
): CameraState {
  return clampCamera(
    {
      azimuth: camera.azimuth + deltaAzimuth,
      elevation: camera.elevation + deltaElevation,
      distance: camera.distance,
    },
    minDistance,
    maxDistance,
  )
}

export function zoomCamera(
  camera: CameraState,
  factor: number,
  minDistance: number,
  maxDistance: number,
): CameraState {
  return clampCamera(
    { ...camera, distance: camera.distance * factor },
    minDistance,
    maxDistance,
  )
}

export function autoDistance(containerDepth: number, containerWidth: number, containerHeight: number): number {
  const span = Math.max(containerDepth, containerWidth, containerHeight)
  return span * 1.8
}
