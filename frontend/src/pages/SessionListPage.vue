<template>
  <div class="page-content page-content--scroll q-pa-md">
    <div class="text-h5 q-mb-md">セッション一覧</div>
    <p class="text-grey">左ペインからセッションを選択するか、新規作成してください。</p>
    <q-list bordered v-if="sessionStore.sessions.length">
      <q-item v-for="s in sessionStore.sessions" :key="s.session_id" clickable :to="`/sessions/${s.session_id}`">
        <q-item-section>
          <q-item-label>{{ s.title }}</q-item-label>
          <q-item-label caption>{{ s.problem_schema_id }} — {{ s.created_at }}</q-item-label>
        </q-item-section>
      </q-item>
    </q-list>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useSessionStore } from '@/stores/sessionStore'

const sessionStore = useSessionStore()
onMounted(() => sessionStore.fetchSessions())
</script>

<style scoped>
.page-content {
  height: 100%;
  min-height: 0;
}

.page-content--scroll {
  overflow: auto;
}
</style>
