<template>
  <div class="packing3d-widget">
    <div
      ref="canvasWrap"
      class="packing3d-canvas-wrap"
      :class="{ 'packing3d-canvas-wrap--grabbing': dragging }"
      @pointerdown="onPointerDown"
      @pointermove="onPointerMove"
      @pointerup="onPointerUp"
      @pointerleave="onPointerUp"
      @wheel.prevent="onWheel"
    >
      <canvas ref="canvasEl" class="packing3d-canvas" />
      <div
        v-if="tooltip"
        class="packing3d-tooltip"
        :style="{ left: `${tooltip.x}px`, top: `${tooltip.y}px` }"
      >
        <div>箱 ID: {{ tooltip.boxId }}</div>
        <div>サイズ: {{ tooltip.width }} × {{ tooltip.height }} × {{ tooltip.depth }} (W×H×D)</div>
      </div>
    </div>
    <div v-if="metrics" class="packing3d-metrics text-caption text-grey-8 q-mt-xs">
      手前の空き深さ: {{ metrics.front_free_depth }}
      / 使用奥行: {{ metrics.max_occupied_x }}
      / 体積率: {{ volumePercent }}%
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

import {
  DEFAULT_CAMERA,
  autoDistance,
  rotateCamera,
  zoomCamera,
  type CameraState,
} from './packing3d/camera'
import { pickBoxAt, projectTooltipPosition } from './packing3d/picking'
import { computeScale } from './packing3d/projection'
import { drawScene, type RenderBox } from './packing3d/render'

const props = defineProps<{
  payload: {
    container?: { width: number; height: number; depth: number }
    boxes?: RenderBox[]
    metrics?: {
      max_occupied_x?: number
      front_free_depth?: number
      packed_count?: number
      volume_utilization?: number
    }
  }
}>()

const canvasEl = ref<HTMLCanvasElement | null>(null)
const canvasWrap = ref<HTMLDivElement | null>(null)
const camera = ref<CameraState>({ ...DEFAULT_CAMERA })
const dragging = ref(false)
const dragStart = ref({ x: 0, y: 0 })
const pointerStart = ref({ x: 0, y: 0 })
const selectedBoxId = ref<number | null>(null)
const tooltip = ref<{
  x: number
  y: number
  boxId: number
  width: number
  height: number
  depth: number
} | null>(null)

const container = computed(() => props.payload.container ?? { width: 0, height: 0, depth: 0 })
const boxes = computed(() => props.payload.boxes ?? [])
const metrics = computed(() => props.payload.metrics)
const volumePercent = computed(() =>
  Math.round((metrics.value?.volume_utilization ?? 0) * 1000) / 10,
)

let minDistance = 1
let maxDistance = 1
let resizeObserver: ResizeObserver | null = null

function syncCameraDistance() {
  const c = container.value
  const base = autoDistance(c.depth, c.width, c.height)
  minDistance = base * 0.5
  maxDistance = base * 3
  camera.value = { ...DEFAULT_CAMERA, distance: base }
}

function resizeCanvas() {
  const canvas = canvasEl.value
  const wrap = canvasWrap.value
  if (!canvas || !wrap) return
  const widthPx = Math.max(1, wrap.clientWidth)
  const heightPx = 320
  const dpr = window.devicePixelRatio || 1
  const nextWidth = Math.max(1, Math.floor(widthPx * dpr))
  const nextHeight = Math.max(1, Math.floor(heightPx * dpr))
  if (canvas.width !== nextWidth) {
    canvas.width = nextWidth
  }
  if (canvas.height !== nextHeight) {
    canvas.height = nextHeight
  }
  render()
}

function render() {
  const canvas = canvasEl.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  const c = container.value
  const scale = computeScale(c.depth, c.width, c.height, camera.value, canvas.width, canvas.height)
  drawScene(ctx, boxes.value, c, camera.value, scale, selectedBoxId.value)
}

function onPointerDown(event: PointerEvent) {
  if (event.button !== 0) return
  dragging.value = true
  dragStart.value = { x: event.clientX, y: event.clientY }
  pointerStart.value = { x: event.clientX, y: event.clientY }
  ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
}

function onPointerMove(event: PointerEvent) {
  if (!dragging.value) return
  const dx = event.clientX - dragStart.value.x
  const dy = event.clientY - dragStart.value.y
  dragStart.value = { x: event.clientX, y: event.clientY }
  camera.value = rotateCamera(
    camera.value,
    -dx * 0.01,
    dy * 0.01,
    minDistance,
    maxDistance,
  )
  render()
}

function onPointerUp(event: PointerEvent) {
  if (!dragging.value) return
  dragging.value = false
  const dx = event.clientX - pointerStart.value.x
  const dy = event.clientY - pointerStart.value.y
  if (Math.hypot(dx, dy) < 5) {
    handleClick(event)
  }
}

function handleClick(event: PointerEvent) {
  const canvas = canvasEl.value
  if (!canvas) return
  const c = container.value
  const scale = computeScale(c.depth, c.width, c.height, camera.value, canvas.width, canvas.height)
  const picked = pickBoxAt(event.clientX, event.clientY, canvas, boxes.value, c, camera.value, scale)
  if (!picked) {
    selectedBoxId.value = null
    tooltip.value = null
    render()
    return
  }
  selectedBoxId.value = picked.box_id
  const pos = projectTooltipPosition(picked, c, camera.value, scale, canvas)
  tooltip.value = {
    x: pos.x,
    y: pos.y,
    boxId: picked.box_id,
    width: picked.width,
    height: picked.height,
    depth: picked.depth,
  }
  render()
}

function onWheel(event: WheelEvent) {
  const factor = event.deltaY > 0 ? 1.1 : 0.9
  camera.value = zoomCamera(camera.value, factor, minDistance, maxDistance)
  render()
}

watch(
  () => props.payload,
  () => {
    syncCameraDistance()
    selectedBoxId.value = null
    tooltip.value = null
    resizeCanvas()
  },
  { deep: true },
)

onMounted(() => {
  syncCameraDistance()
  resizeCanvas()
  if (canvasWrap.value) {
    resizeObserver = new ResizeObserver(() => resizeCanvas())
    resizeObserver.observe(canvasWrap.value)
  }
})

onUnmounted(() => {
  resizeObserver?.disconnect()
})
</script>

<style scoped>
.packing3d-widget {
  width: 100%;
}

.packing3d-canvas-wrap {
  position: relative;
  width: 100%;
  min-height: 320px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  border-radius: 4px;
  background: #fafafa;
  cursor: grab;
  touch-action: none;
}

.packing3d-canvas-wrap--grabbing {
  cursor: grabbing;
}

.packing3d-canvas {
  display: block;
  width: 100%;
  height: 320px;
}

.packing3d-tooltip {
  position: fixed;
  z-index: 2000;
  background: rgba(33, 33, 33, 0.92);
  color: #fff;
  padding: 6px 10px;
  border-radius: 4px;
  font-size: 12px;
  pointer-events: none;
  white-space: nowrap;
}

.packing3d-metrics {
  line-height: 1.4;
}
</style>
