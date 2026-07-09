<template>
  <q-dialog :model-value="modelValue" @update:model-value="emit('update:modelValue', $event)">
    <q-card style="min-width: 360px">
      <q-card-section>
        <div class="text-h6">CSV アップロード</div>
        <div class="text-caption text-grey-7">{{ logicalTable }}</div>
      </q-card-section>
      <q-card-section class="q-pt-none">
        <q-file
          v-model="selectedFile"
          label="CSV ファイルを選択"
          accept=".csv,text/csv"
          outlined
          dense
        />
        <div v-if="result" class="q-mt-sm">
          <div class="text-body2">投入: {{ result.inserted }} 行</div>
          <div v-if="result.errors.length" class="text-negative text-caption q-mt-xs">
            <div v-for="(err, i) in result.errors" :key="i">
              行 {{ err.row }}: {{ err.message }}
            </div>
          </div>
        </div>
      </q-card-section>
      <q-card-actions align="right">
        <q-btn flat label="閉じる" @click="close" />
        <q-btn
          color="primary"
          label="アップロード"
          :disable="!selectedFile"
          :loading="uploading"
          @click="onUpload"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { api } from '@/api/client'
import { useQuasar } from 'quasar'

const props = defineProps<{
  modelValue: boolean
  sessionId: string
  logicalTable: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  uploaded: []
}>()

const $q = useQuasar()
const selectedFile = ref<File | null>(null)
const uploading = ref(false)
const result = ref<{ inserted: number; errors: { row: number; message: string }[] } | null>(null)

function close() {
  selectedFile.value = null
  result.value = null
  emit('update:modelValue', false)
}

async function onUpload() {
  if (!selectedFile.value) return
  uploading.value = true
  result.value = null
  try {
    result.value = await api.uploadInputCsv(props.sessionId, props.logicalTable, selectedFile.value)
    $q.notify({ type: 'positive', message: `${result.value.inserted} 行を投入しました` })
    emit('uploaded')
  } catch (e) {
    $q.notify({ type: 'negative', message: (e as Error).message })
  } finally {
    uploading.value = false
  }
}
</script>
