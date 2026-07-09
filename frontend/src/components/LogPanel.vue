<template>
  <div ref="scrollEl" class="log-scroll q-pa-sm" @scroll="onScroll">
    <div v-for="item in items" :key="item.seq as number" class="log-line text-caption">
      <span class="text-grey">{{ item.ts }}</span>
      <span class="q-ml-sm">{{ item.event }}</span>
      <span class="q-ml-sm">{{ formatFields(item) }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { api } from '@/api/client'

const MAX_LOG_LINES = 1000
const SCROLL_THRESHOLD = 8

const items = ref<Record<string, unknown>[]>([])
const scrollEl = ref<HTMLElement | null>(null)
const stickToBottom = ref(true)
let cursor = 0
let timer: ReturnType<typeof setInterval> | null = null

function isAtBottom(el: HTMLElement): boolean {
  return el.scrollHeight - el.scrollTop - el.clientHeight <= SCROLL_THRESHOLD
}

function onScroll() {
  const el = scrollEl.value
  if (!el) return
  stickToBottom.value = isAtBottom(el)
}

function formatFields(item: Record<string, unknown>) {
  const { seq, ts, event, ...rest } = item
  return JSON.stringify(rest)
}

function trimItems() {
  if (items.value.length > MAX_LOG_LINES) {
    items.value = items.value.slice(-MAX_LOG_LINES)
  }
}

async function scrollToBottom() {
  if (!stickToBottom.value) return
  await nextTick()
  const el = scrollEl.value
  if (el) el.scrollTop = el.scrollHeight
}

async function poll() {
  try {
    const res = await api.recentLogs(cursor)
    if (res.items.length) {
      items.value.push(...res.items)
      trimItems()
      cursor = res.next_cursor
      await scrollToBottom()
    }
  } catch { /* ignore */ }
}

onMounted(() => {
  timer = setInterval(poll, 2000)
  poll()
})
onUnmounted(() => { if (timer) clearInterval(timer) })
</script>

<style scoped>
.log-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  font-family: monospace;
  background: #1e1e1e;
  color: #d4d4d4;
}

.log-line {
  border-bottom: 1px solid #333;
  padding: 2px 0;
  word-break: break-all;
}
</style>
