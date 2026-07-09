<template>
  <q-dialog :model-value="modelValue" persistent @update:model-value="emit('update:modelValue', $event)">
    <q-card style="min-width: 360px; max-width: 90vw">
      <q-card-section>
        <div class="text-h6">{{ mode === 'edit' ? '行を編集' : '行を追加' }}</div>
        <div class="text-caption text-grey-7">{{ logicalTable }}</div>
      </q-card-section>
      <q-card-section class="q-pt-none q-gutter-sm">
        <template v-for="col in columns" :key="col.name">
          <q-input
            v-if="col.type === 'string' || col.type === 'text'"
            v-model="form[col.name]"
            :label="col.label"
            dense
            outlined
          />
          <q-input
            v-else-if="col.type === 'integer' || col.type === 'int' || col.type === 'float' || col.type === 'number'"
            v-model="form[col.name]"
            :label="col.label"
            type="number"
            dense
            outlined
          />
          <q-toggle
            v-else-if="col.type === 'boolean'"
            v-model="boolForm[col.name]"
            :label="col.label"
          />
          <q-input
            v-else
            v-model="form[col.name]"
            :label="col.label"
            dense
            outlined
          />
        </template>
      </q-card-section>
      <q-card-actions align="right">
        <q-btn flat label="キャンセル" @click="emit('update:modelValue', false)" />
        <q-btn color="primary" label="保存" :loading="saving" @click="onSave" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup lang="ts">
import { reactive, watch, ref } from 'vue'

export interface InputColumnDef {
  name: string
  type: string
  label: string
}

const props = defineProps<{
  modelValue: boolean
  logicalTable: string
  columns: InputColumnDef[]
  mode: 'create' | 'edit'
  initialRow?: Record<string, unknown>
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  save: [payload: Record<string, unknown>]
}>()

const form = reactive<Record<string, string>>({})
const boolForm = reactive<Record<string, boolean>>({})
const saving = ref(false)

function resetForm() {
  for (const col of props.columns) {
    if (col.type === 'boolean') {
      const raw = props.mode === 'edit' && props.initialRow ? props.initialRow[col.name] : false
      boolForm[col.name] = Boolean(raw)
      continue
    }
    if (props.mode === 'edit' && props.initialRow) {
      const raw = props.initialRow[col.name]
      form[col.name] = raw === null || raw === undefined ? '' : String(raw)
    } else {
      form[col.name] = ''
    }
  }
}

function coerceValue(name: string, type: string, raw: unknown): unknown {
  if (type === 'boolean') return boolForm[name] ?? false
  if (raw === '' || raw === null || raw === undefined) return null
  if (type === 'integer' || type === 'int') return parseInt(String(raw), 10)
  if (type === 'float' || type === 'number') return parseFloat(String(raw))
  return String(raw)
}

function onSave() {
  const payload: Record<string, unknown> = {}
  for (const col of props.columns) {
    const raw = col.type === 'boolean' ? boolForm[col.name] : form[col.name]
    payload[col.name] = coerceValue(col.name, col.type, raw)
  }
  emit('save', payload)
}

watch(
  () => [props.modelValue, props.mode, props.initialRow] as const,
  ([open]) => {
    if (open) resetForm()
  },
  { immediate: true },
)

defineExpose({ setSaving: (v: boolean) => { saving.value = v } })
</script>
