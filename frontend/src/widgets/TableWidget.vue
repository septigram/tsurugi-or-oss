<template>
  <q-table
    dense flat bordered
    :rows="tableRows"
    :columns="columns"
    row-key="id"
    hide-pagination
    :pagination="{ rowsPerPage: 20 }"
  />
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  payload: {
    columns?: { name: string; label?: string }[]
    rows?: unknown[][]
  }
}>()

const columns = computed(() =>
  (props.payload.columns || []).map((c) => ({
    name: c.name,
    label: c.label || c.name,
    field: c.name,
    align: 'left' as const,
  })),
)

const tableRows = computed(() => {
  const cols = props.payload.columns || []
  return (props.payload.rows || []).map((row, i) => {
    const obj: Record<string, unknown> = { id: i }
    cols.forEach((c, j) => { obj[c.name] = (row as unknown[])[j] })
    return obj
  })
})
</script>
