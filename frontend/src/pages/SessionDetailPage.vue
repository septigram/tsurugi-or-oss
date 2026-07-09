<template>
  <div class="page-content">
    <ChatPanel
      class="chat-panel-root"
      :session-id="id"
      :problem-schema-id="session?.problem_schema_id"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import ChatPanel from '@/components/ChatPanel.vue'
import { api, type Session } from '@/api/client'
import { useSessionStore } from '@/stores/sessionStore'

const props = defineProps<{ id: string }>()
const sessionStore = useSessionStore()
const loadedSession = ref<Session | null>(null)

const session = computed(
  () =>
    sessionStore.sessions.find((s) => s.session_id === props.id) ||
    loadedSession.value,
)

async function ensureSessionLoaded() {
  if (!sessionStore.sessions.length) {
    await sessionStore.fetchSessions()
  }
  if (!session.value) {
    const sessions = await api.listSessions()
    loadedSession.value = sessions.find((s) => s.session_id === props.id) || null
  }
}

onMounted(ensureSessionLoaded)
watch(() => props.id, ensureSessionLoaded)
</script>

<style scoped>
.page-content {
  flex: 1 1 0;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.chat-panel-root {
  flex: 1;
  min-height: 0;
}
</style>
