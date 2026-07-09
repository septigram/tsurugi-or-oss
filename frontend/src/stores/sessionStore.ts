import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, type Session } from '@/api/client'

export const useSessionStore = defineStore('session', () => {
  const sessions = ref<Session[]>([])
  const loading = ref(false)

  async function fetchSessions() {
    loading.value = true
    try {
      sessions.value = await api.listSessions()
    } finally {
      loading.value = false
    }
  }

  async function createSession(title: string, problemSchemaId?: string) {
    const s = await api.createSession(title, problemSchemaId)
    sessions.value.unshift(s)
    return s
  }

  return { sessions, loading, fetchSessions, createSession }
})
