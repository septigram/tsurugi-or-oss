<template>
  <div class="problem-preview">
    <div class="preview-title-row q-mb-sm">
      <div class="text-h6 preview-title">{{ schema?.display_name || problemSchemaId }}</div>
      <q-btn
        v-if="schema?.description"
        flat
        dense
        no-caps
        class="description-toggle"
        :label="showDescription ? '詳細を非表示' : '詳細を表示'"
        @click="showDescription = !showDescription"
      />
    </div>
    <div v-if="schema?.description && showDescription" class="text-body2 q-mb-md text-grey-8">
      {{ schema.description }}
    </div>
    <div v-if="isFrozen" class="text-caption text-grey-7 q-mb-sm">
      表示中の入力データは、このプレビュー記録時点のスナップショットです。
    </div>
    <div v-if="inputTables.length" class="q-mb-md">
      <div class="text-subtitle2 q-mb-xs">入力データ概要</div>
      <q-list dense bordered separator class="input-table-list">
        <q-expansion-item
          v-for="item in inputTables"
          :key="item.logicalName"
          v-model="item.expanded"
          expand-separator
          :label="item.displayName"
          :caption="`${item.rowCount} 行`"
          header-class="input-table-header"
        >
          <div class="q-pa-sm">
            <div v-if="item.description" class="text-caption text-grey-7 q-mb-sm">
              {{ item.description }}
            </div>
            <div class="text-caption text-weight-medium q-mb-xs">列の意味</div>
            <q-markup-table dense flat bordered class="column-legend q-mb-sm">
              <thead>
                <tr>
                  <th class="text-left">列名</th>
                  <th class="text-left">表示名</th>
                  <th class="text-left">型</th>
                  <th class="text-left">説明</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="col in item.columns" :key="col.name">
                  <td>{{ col.name }}</td>
                  <td>{{ col.label }}</td>
                  <td>{{ col.type }}</td>
                  <td>{{ col.description || '—' }}</td>
                </tr>
              </tbody>
            </q-markup-table>
            <div v-if="item.rowCount === 0" class="text-grey-7 q-py-sm">データがありません</div>
            <q-table
              v-else
              dense
              flat
              bordered
              :rows="item.dataRows"
              :columns="item.tableColumns"
              row-key="row_id"
              hide-pagination
              :pagination="{ rowsPerPage: 10 }"
            >
              <template v-if="!isFrozen" #body-cell-actions="cell">
                <q-td :props="cell">
                  <q-btn
                    flat
                    dense
                    size="sm"
                    icon="edit"
                    aria-label="編集"
                    @click="openEditRow(item, cell.row as Record<string, unknown>)"
                  />
                  <q-btn
                    flat
                    dense
                    size="sm"
                    icon="delete"
                    color="negative"
                    aria-label="削除"
                    @click="confirmDeleteRow(item, cell.row as Record<string, unknown>)"
                  />
                </q-td>
              </template>
            </q-table>
            <div v-if="!isFrozen" class="row q-gutter-sm q-mt-sm items-center">
              <q-btn dense outline color="primary" label="行を追加" @click="openCreateRow(item)" />
              <q-btn dense outline color="primary" label="CSV アップロード" @click="openCsvUpload(item)" />
              <q-btn
                v-if="problemSchemaId"
                dense
                flat
                color="primary"
                label="テンプレート DL"
                type="a"
                :href="api.templateCsvUrl(problemSchemaId, item.logicalName)"
                target="_blank"
                rel="noopener"
              />
            </div>
          </div>
        </q-expansion-item>
      </q-list>
    </div>
    <div v-else-if="loading" class="text-grey-7 q-mb-md">読み込み中...</div>
    <InputRowFormDialog
      v-model="formOpen"
      :logical-table="formTable"
      :columns="formColumns"
      :mode="formMode"
      :initial-row="formInitialRow"
      @save="onFormSave"
    />
    <InputCsvUpload
      v-model="csvOpen"
      :session-id="sessionId"
      :logical-table="csvTable"
      @uploaded="onCsvUploaded"
    />
    <div class="solve-row">
      <q-btn
        :label="solved ? '求解済み' : '求解'"
        color="secondary"
        :loading="solving"
        :disable="!problemSchemaId || solved"
        @click="runSolve"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useQuasar } from 'quasar'
import { api } from '@/api/client'
import { formatSolveMeta } from '@/utils/markdown'
import InputRowFormDialog from '@/components/InputRowFormDialog.vue'
import InputCsvUpload from '@/components/InputCsvUpload.vue'

const props = defineProps<{
  sessionId: string
  problemSchemaId: string | null | undefined
  reloadToken?: number
  solved?: boolean
  inputSnapshot?: Record<string, Record<string, unknown>[]>
}>()

const isFrozen = computed(
  () => props.solved === true || (props.inputSnapshot != null && Object.keys(props.inputSnapshot).length > 0),
)

const emit = defineEmits<{
  solved: [payload: { content: string; widgetPayload?: Record<string, unknown>; meta?: string }]
}>()

interface ColumnDef {
  name: string
  type: string
  label: string
  description: string
}

interface InputTableItem {
  logicalName: string
  displayName: string
  description: string
  rowCount: number
  columns: ColumnDef[]
  tableColumns: { name: string; label: string; field: string; align: 'left' }[]
  dataRows: Record<string, unknown>[]
  expanded: boolean
}

const schema = ref<{ display_name?: string; description?: string } | null>(null)
const showDescription = ref(false)
const inputTables = ref<InputTableItem[]>([])
const loading = ref(false)
const solving = ref(false)
const $q = useQuasar()

const formOpen = ref(false)
const formMode = ref<'create' | 'edit'>('create')
const formTable = ref('')
const formColumns = ref<ColumnDef[]>([])
const formInitialRow = ref<Record<string, unknown> | undefined>()
const editingRowId = ref<number | null>(null)
const editingRowVersion = ref<number | null>(null)

const csvOpen = ref(false)
const csvTable = ref('')

function buildTableColumns(columns: ColumnDef[], readonly: boolean) {
  const dataCols = columns.map((col) => ({
    name: col.name,
    label: col.label,
    field: col.name,
    align: 'left' as const,
  }))
  if (readonly) {
    return dataCols
  }
  return [
    ...dataCols,
    { name: 'actions', label: '', field: 'actions', align: 'left' as const },
  ]
}

async function loadPreview() {
  if (!props.problemSchemaId) {
    schema.value = null
    inputTables.value = []
    return
  }
  loading.value = true
  try {
    const detail = await api.getSchema(props.problemSchemaId)
    schema.value = detail as typeof schema.value
    const tables =
      (detail.input_tables as {
        logical_name: string
        display_name?: string
        description?: string
        columns?: { name: string; type: string; label?: string; description?: string }[]
      }[]) || []
    const frozen = isFrozen.value
    const snapshot = props.inputSnapshot
    const items: InputTableItem[] = []
    for (const table of tables) {
      const columns = (table.columns || []).map((col) => ({
        name: col.name,
        type: col.type,
        label: col.label || col.name,
        description: col.description || '',
      }))
      const rows =
        frozen && snapshot
          ? (snapshot[table.logical_name] ?? [])
          : await api.listInput(props.sessionId, table.logical_name)
      items.push({
        logicalName: table.logical_name,
        displayName: table.display_name || table.logical_name,
        description: table.description || '',
        rowCount: rows.length,
        columns,
        tableColumns: buildTableColumns(columns, frozen),
        dataRows: rows,
        expanded: false,
      })
    }
    inputTables.value = items
  } catch {
    schema.value = null
    inputTables.value = []
  } finally {
    loading.value = false
  }
}

function openCreateRow(item: InputTableItem) {
  formMode.value = 'create'
  formTable.value = item.logicalName
  formColumns.value = item.columns
  formInitialRow.value = undefined
  editingRowId.value = null
  editingRowVersion.value = null
  formOpen.value = true
}

function openEditRow(item: InputTableItem, row: Record<string, unknown>) {
  formMode.value = 'edit'
  formTable.value = item.logicalName
  formColumns.value = item.columns
  formInitialRow.value = row
  editingRowId.value = Number(row.row_id)
  editingRowVersion.value = Number(row.row_version)
  formOpen.value = true
}

function openCsvUpload(item: InputTableItem) {
  csvTable.value = item.logicalName
  csvOpen.value = true
}

function confirmDeleteRow(item: InputTableItem, row: Record<string, unknown>) {
  const rowId = Number(row.row_id)
  $q.dialog({
    title: '行の削除',
    message: `${item.displayName} の行（row_id=${rowId}）を削除しますか？`,
    cancel: { label: 'キャンセル', flat: true },
    ok: { label: '削除', color: 'negative', flat: true },
    persistent: true,
  }).onOk(() => {
    void deleteRow(item, rowId)
  })
}

async function deleteRow(item: InputTableItem, rowId: number) {
  try {
    await api.deleteInput(props.sessionId, item.logicalName, rowId)
    $q.notify({ type: 'positive', message: '行を削除しました' })
    await loadPreview()
  } catch (e) {
    $q.notify({ type: 'negative', message: (e as Error).message })
  }
}

async function onFormSave(payload: Record<string, unknown>) {
  try {
    if (formMode.value === 'create') {
      await api.createInput(props.sessionId, formTable.value, payload)
      $q.notify({ type: 'positive', message: '行を追加しました' })
    } else if (editingRowId.value != null && editingRowVersion.value != null) {
      await api.updateInput(
        props.sessionId,
        formTable.value,
        editingRowId.value,
        payload,
        editingRowVersion.value,
      )
      $q.notify({ type: 'positive', message: '行を更新しました' })
    }
    formOpen.value = false
    await loadPreview()
  } catch (e) {
    const msg = (e as Error).message
    if (msg.includes('row_version') || msg.includes('conflict') || msg.includes('409')) {
      $q.notify({
        type: 'warning',
        message: '他の操作で更新されています。一覧を再読込します',
      })
      formOpen.value = false
      await loadPreview()
    } else {
      $q.notify({ type: 'negative', message: msg })
    }
  }
}

async function onCsvUploaded() {
  csvOpen.value = false
  await loadPreview()
}

async function runSolve() {
  if (!props.problemSchemaId || props.solved || solving.value) return
  solving.value = true
  const started = performance.now()
  try {
    const res = await api.solve(props.sessionId, props.problemSchemaId)
    const elapsedMs = Math.round(performance.now() - started)
    const infeasibleHint =
      res.status === 'INFEASIBLE'
        ? '\n\n入力データが空、または車両容量不足の可能性があります。デモデータの再投入（`docker compose run --rm db-init`）を試してください。'
        : ''
    emit('solved', {
      content: `求解完了: status=${res.status}, objective=${res.objective_value ?? 'null'}${infeasibleHint}`,
      widgetPayload: res.widget_payload as Record<string, unknown>,
      meta: formatSolveMeta(elapsedMs),
    })
  } catch (e) {
    const elapsedMs = Math.round(performance.now() - started)
    emit('solved', {
      content: `求解エラー: ${(e as Error).message}`,
      meta: formatSolveMeta(elapsedMs),
    })
  } finally {
    solving.value = false
  }
}

onMounted(loadPreview)
watch(
  () => props.problemSchemaId,
  () => {
    showDescription.value = false
  },
)
watch(
  () => [props.sessionId, props.problemSchemaId, props.reloadToken, props.inputSnapshot, props.solved] as const,
  () => {
    loadPreview()
  },
)
</script>

<style scoped>
.problem-preview {
  background: #f5f5f5;
  border-radius: 8px;
  padding: 12px;
}

.preview-title-row {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.preview-title {
  margin: 0;
  line-height: 1.3;
}

.description-toggle {
  font-size: 12px;
  min-height: 0;
  padding: 0 4px;
  color: rgba(0, 0, 0, 0.55);
}

.description-toggle:hover {
  color: var(--q-primary);
}

.input-table-list {
  background: #fff;
}

.input-table-header {
  cursor: pointer;
}

.column-legend th,
.column-legend td {
  white-space: normal;
}

.solve-row {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 8px;
}

.solve-done-hint {
  flex: 1 1 100%;
  text-align: right;
}
</style>
