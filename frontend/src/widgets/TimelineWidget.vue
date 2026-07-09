<template>
  <div class="timeline-widget q-pa-sm" @click="clearSelection">
    <div v-for="res in resources" :key="res.resource_id" class="resource-row q-mb-sm">
      <div class="resource-label text-caption">{{ res.label }}</div>
      <div class="resource-track">
        <div
          v-for="(iv, idx) in blockedFor(res.resource_id)"
          :key="`blocked-${idx}`"
          class="interval-bar interval-bar--blocked"
          :style="blockedBarStyle(iv)"
          title="固定無効区間"
        />
        <div
          v-for="(iv, idx) in intervalsFor(res.resource_id)"
          :key="`op-${idx}`"
          class="interval-bar interval-bar--task"
          :class="{
            'interval-bar--fixed': iv.kind === 'fixed',
            'interval-bar--highlighted': isHighlighted(iv),
          }"
          :style="taskBarStyle(iv)"
          :title="barTitle(iv)"
          @click.stop="selectTask(iv.task_id)"
        >
          <div class="interval-label">
            <span>タスクID: {{ iv.task_id ?? '—' }}</span>
            <span>工程順序: {{ iv.sequence ?? '—' }}</span>
            <span>所要時間: {{ duration(iv) }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { entityFillColor } from '@/utils/entityColors'

interface TimelineBar {
  resource_id: number
  start_time: number
  end_time: number
  task_id?: number
  sequence?: number
  label?: string
  kind?: 'operation' | 'fixed' | 'blocked'
}

const props = defineProps<{
  payload: {
    horizon?: number
    resources?: { resource_id: number; label: string }[]
    intervals?: TimelineBar[]
    blocked_intervals?: TimelineBar[]
  }
}>()

const resources = computed(() => props.payload.resources || [])
const intervals = computed(() => props.payload.intervals || [])
const blockedIntervals = computed(() => props.payload.blocked_intervals || [])
const horizon = computed(() => props.payload.horizon || 100)
const selectedTaskId = ref<number | null>(null)

function selectTask(taskId: number | undefined) {
  if (taskId == null) return
  selectedTaskId.value = taskId
}

function clearSelection() {
  selectedTaskId.value = null
}

function isHighlighted(iv: TimelineBar) {
  return iv.task_id != null && selectedTaskId.value === iv.task_id
}

function intervalsFor(rid: number) {
  return intervals.value.filter((i) => i.resource_id === rid)
}

function blockedFor(rid: number) {
  return blockedIntervals.value.filter((i) => i.resource_id === rid)
}

function barPosition(iv: TimelineBar) {
  const left = (iv.start_time / horizon.value) * 100
  const width = ((iv.end_time - iv.start_time) / horizon.value) * 100
  return { left: `${left}%`, width: `${Math.max(width, 1)}%` }
}

/** task_id を色相環上に分散（黄金角） */
function taskFillColor(taskId: number): string {
  return entityFillColor(taskId)
}

function taskBarStyle(iv: TimelineBar) {
  const fill = iv.task_id != null ? taskFillColor(iv.task_id) : '#4a4a4a'
  return {
    ...barPosition(iv),
    backgroundColor: fill,
  }
}

function blockedBarStyle(iv: TimelineBar) {
  return {
    ...barPosition(iv),
    backgroundColor: '#999',
  }
}

function duration(iv: TimelineBar) {
  return iv.end_time - iv.start_time
}

function barTitle(iv: TimelineBar) {
  const prefix = iv.kind === 'fixed' ? '固定工程 / ' : ''
  const name = iv.label ? `${iv.label} / ` : ''
  const taskId = iv.task_id ?? '—'
  const sequence = iv.sequence ?? '—'
  return `${prefix}${name}タスクID: ${taskId}, 工程順序: ${sequence}, 所要時間: ${duration(iv)}`
}
</script>

<style scoped>
.resource-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.resource-track {
  position: relative;
  flex: 1;
  height: 44px;
  background: #eee;
  border-radius: 4px;
}

.interval-bar {
  position: absolute;
  top: 2px;
  height: 40px;
  border-radius: 3px;
  overflow: hidden;
  box-sizing: border-box;
  border: 1px solid #fff;
}

.interval-bar--task {
  z-index: 2;
  padding: 2px 4px;
  cursor: pointer;
}

.interval-bar--fixed {
  border: 2px solid #e53935;
}

.interval-bar--highlighted {
  outline: 2px solid #4dd0e1;
  outline-offset: 0;
  z-index: 3;
}

.interval-bar--blocked {
  z-index: 1;
  padding: 0;
}

.interval-label {
  display: flex;
  flex-direction: column;
  justify-content: center;
  height: 100%;
  color: #fff;
  font-size: 9px;
  line-height: 1.25;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.resource-label {
  min-width: 80px;
  flex-shrink: 0;
}
</style>
