<template>
  <div class="session-nav q-pa-sm">
    <q-btn label="新規セッション" color="primary" class="full-width q-mb-md" @click="showCreate = true" />
    <div class="text-caption text-grey-7 q-mb-xs">デモセッション</div>
    <q-list bordered separator class="q-mb-md">
      <q-item
        v-for="demo in demoSessions"
        :key="demo.session_id"
        clickable
        :active="demo.session_id === currentId"
        @click="$router.push(`/sessions/${demo.session_id}`)"
      >
        <q-item-section>
          <q-item-label>{{ demo.title }}</q-item-label>
          <q-item-label caption>{{ demo.problem_schema_id }}</q-item-label>
        </q-item-section>
      </q-item>
    </q-list>
    <div class="text-caption text-grey-7 q-mb-xs">セッション一覧</div>
    <q-list bordered separator>
      <q-item
        v-for="s in sessionStore.sessions"
        :key="s.session_id"
        clickable
        :active="s.session_id === currentId"
        @click="$router.push(`/sessions/${s.session_id}`)"
      >
        <q-item-section>
          <q-item-label>{{ s.title }}</q-item-label>
          <q-item-label caption>{{ s.problem_schema_id }}</q-item-label>
        </q-item-section>
      </q-item>
    </q-list>
    <q-dialog v-model="showCreate">
      <q-card style="min-width: 320px">
        <q-card-section>
          <div class="text-h6">新規セッション</div>
          <q-input v-model="newTitle" label="タイトル" class="q-mt-sm" />
          <q-select v-model="newSchema" :options="schemaOptions" label="問題スキーマ" class="q-mt-sm" emit-value map-options />
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat label="キャンセル" v-close-popup />
          <q-btn color="primary" label="作成" @click="create" />
        </q-card-actions>
      </q-card>
    </q-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/sessionStore'
import { api } from '@/api/client'

defineProps<{ currentId?: string }>()
const sessionStore = useSessionStore()
const router = useRouter()
const showCreate = ref(false)
const newTitle = ref('')
const newSchema = ref('')
const schemaOptions = ref<{ label: string; value: string }[]>([])

const demoSessions = [
  {
    session_id: 'demo-sched-001',
    title: '製造ラインスケジュール計画デモ',
    problem_schema_id: 'scheduling.interval_job_shop',
  },
  {
    session_id: 'demo-sched-002',
    title: '製造ラインスケジュール計画（固定あり）デモ',
    problem_schema_id: 'scheduling.interval_job_shop_reschedule',
  },
  {
    session_id: 'demo-vrp-001',
    title: '車両配送経路 デモ',
    problem_schema_id: 'routing.basic_vrp',
  },
  {
    session_id: 'demo-pack-001',
    title: 'コンテナ箱詰め',
    problem_schema_id: 'packing.container_3d',
  },
]

onMounted(async () => {
  await sessionStore.fetchSessions()
  const schemas = await api.listSchemas()
  schemaOptions.value = schemas.map((s) => ({ label: s.display_name, value: s.problem_schema_id }))
  if (schemas.length) newSchema.value = schemas[0].problem_schema_id
})

async function create() {
  const s = await sessionStore.createSession(newTitle.value || '新規セッション', newSchema.value)
  showCreate.value = false
  router.push(`/sessions/${s.session_id}`)
}
</script>
