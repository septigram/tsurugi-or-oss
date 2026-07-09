import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useUiStore = defineStore('ui', () => {
  const showQuickFilter = ref(true)
  const showLogPanel = ref(false)
  const serverReachable = ref(true)

  return { showQuickFilter, showLogPanel, serverReachable }
})
