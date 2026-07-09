<template>
  <svg :viewBox="viewBox" class="route-svg q-pa-sm">
    <line
      v-for="seg in routeSegments"
      :key="seg.key"
      :x1="seg.x1"
      :y1="seg.y1"
      :x2="seg.x2"
      :y2="seg.y2"
      :stroke="seg.color"
      :stroke-width="strokeWidth"
      stroke-linecap="round"
    />
    <circle
      v-for="n in nodes"
      :key="n.node_id"
      :cx="n.x"
      :cy="n.y"
      :r="nodeRadius"
      :fill="n.demand === 0 ? '#e53935' : '#43a047'"
    />
    <text
      v-for="n in nodes"
      :key="`label-${n.node_id}`"
      :x="n.x"
      :y="n.y + labelOffsetY"
      text-anchor="middle"
      class="node-label"
    >
      {{ nodeLabel(n) }}
    </text>
  </svg>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { entityFillColor } from '@/utils/entityColors'

interface RouteNode {
  node_id: number
  x: number
  y: number
  demand: number
  name?: string
}

interface RouteSegment {
  key: string
  vehicle_id: number
  x1: number
  y1: number
  x2: number
  y2: number
  color: string
}

const strokeWidth = 0.5
const nodeRadius = 1.5
const labelOffsetY = 3.8

const props = defineProps<{
  payload: {
    nodes?: RouteNode[]
    routes?: { vehicle_id: number; node_ids: number[] }[]
  }
}>()

const nodes = computed(() => props.payload.nodes || [])
const nodeMap = computed(() => Object.fromEntries(nodes.value.map((n) => [n.node_id, n])))

const viewBox = computed(() => {
  if (!nodes.value.length) return '0 0 100 100'
  const xs = nodes.value.map((n) => n.x)
  const ys = nodes.value.map((n) => n.y)
  const padX = 5
  const padTop = 5
  const padBottom = 8
  const minX = Math.min(...xs) - padX
  const minY = Math.min(...ys) - padTop
  const width = Math.max(...xs) - Math.min(...xs) + padX * 2
  const height = Math.max(...ys) - Math.min(...ys) + padTop + padBottom
  return `${minX} ${minY} ${width} ${height}`
})

function nodeLabel(n: RouteNode): string {
  const name = n.name?.trim()
  return name || `node-${n.node_id}`
}

function edgeKey(a: number, b: number): string {
  return a < b ? `${a}-${b}` : `${b}-${a}`
}

function perpendicularOffset(
  x1: number,
  y1: number,
  x2: number,
  y2: number,
  distance: number,
): { ox: number; oy: number } {
  const dx = x2 - x1
  const dy = y2 - y1
  const len = Math.hypot(dx, dy)
  if (len === 0) return { ox: 0, oy: 0 }
  return {
    ox: (-dy / len) * distance,
    oy: (dx / len) * distance,
  }
}

const routeSegments = computed((): RouteSegment[] => {
  const raw: Array<{
    vehicle_id: number
    x1: number
    y1: number
    x2: number
    y2: number
    nodeA: number
    nodeB: number
  }> = []

  for (const route of props.payload.routes || []) {
    const ids = route.node_ids
    for (let i = 0; i < ids.length - 1; i += 1) {
      const a = nodeMap.value[ids[i]]
      const b = nodeMap.value[ids[i + 1]]
      if (!a || !b) continue
      raw.push({
        vehicle_id: route.vehicle_id,
        x1: a.x,
        y1: a.y,
        x2: b.x,
        y2: b.y,
        nodeA: ids[i],
        nodeB: ids[i + 1],
      })
    }
  }

  const groups = new Map<string, typeof raw>()
  for (const seg of raw) {
    const key = edgeKey(seg.nodeA, seg.nodeB)
    const list = groups.get(key) || []
    list.push(seg)
    groups.set(key, list)
  }

  const result: RouteSegment[] = []
  for (const [, segs] of groups) {
    const count = segs.length
    segs.forEach((seg, index) => {
      const offset = (index - (count - 1) / 2) * strokeWidth
      const { ox, oy } = perpendicularOffset(seg.x1, seg.y1, seg.x2, seg.y2, offset)
      result.push({
        key: `${seg.vehicle_id}-${seg.nodeA}-${seg.nodeB}-${index}`,
        vehicle_id: seg.vehicle_id,
        x1: seg.x1 + ox,
        y1: seg.y1 + oy,
        x2: seg.x2 + ox,
        y2: seg.y2 + oy,
        color: entityFillColor(seg.vehicle_id),
      })
    })
  }
  return result
})
</script>

<style scoped>
.route-svg {
  width: 100%;
  max-height: 300px;
  background: #fafafa;
}

.node-label {
  font-size: 2.4px;
  fill: #424242;
  pointer-events: none;
  user-select: none;
}
</style>
