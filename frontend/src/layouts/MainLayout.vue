<template>
  <q-layout view="hHh lpR lFr">
    <q-header elevated class="text-white" :class="uiStore.serverReachable ? 'bg-primary' : 'bg-negative'">
      <q-toolbar>
        <q-toolbar-title>
          <span class="app-title" @click="goHome">tsurugi-or</span>
          <span v-if="!uiStore.serverReachable" class="server-error-msg">サーバに接続できません</span>
        </q-toolbar-title>
        <PanelSwitchButton v-model="uiStore.showQuickFilter" variant="l" label="クイックフィルタ" />
        <PanelSwitchButton v-model="uiStore.showLogPanel" variant="b" label="サーバーログ" />
      </q-toolbar>
    </q-header>

    <q-page-container>
      <div class="workspace">
        <div class="body-row row no-wrap">
          <aside v-show="uiStore.showQuickFilter" class="left-panel">
            <SessionNavPanel :current-id="currentSessionId" />
          </aside>
          <main class="col main-panel">
            <router-view />
          </main>
        </div>
        <div v-show="uiStore.showLogPanel" class="log-panel-shell">
          <LogPanel />
        </div>
      </div>
    </q-page-container>
  </q-layout>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useUiStore } from '@/stores/uiStore'
import { api } from '@/api/client'
import PanelSwitchButton from '@/components/PanelSwitchButton.vue'
import SessionNavPanel from '@/components/SessionNavPanel.vue'
import LogPanel from '@/components/LogPanel.vue'

const uiStore = useUiStore()
const route = useRoute()
const currentSessionId = computed(() => route.params.id as string | undefined)

function goHome() {
  window.location.href = '/'
}

onMounted(async () => {
  try {
    await api.health()
    uiStore.serverReachable = true
  } catch {
    uiStore.serverReachable = false
  }
})
</script>

<style scoped>
.workspace {
  height: calc(100vh - 50px);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.body-row {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.left-panel {
  width: 220px;
  flex-shrink: 0;
  border-right: 1px solid rgba(0, 0, 0, 0.12);
  background: #fafafa;
  overflow: auto;
  min-height: 0;
}

.main-panel {
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.main-panel > :deep(*) {
  flex: 1 1 0;
  min-height: 0;
}

.log-panel-shell {
  height: 30vh;
  flex-shrink: 0;
  border-top: 1px solid rgba(0, 0, 0, 0.12);
  background: #1e1e1e;
  overflow: hidden;
  min-height: 120px;
  display: flex;
  flex-direction: column;
}

.server-error-msg {
  margin-left: 12px;
  font-size: small;
  font-weight: 600;
  color: #fff;
}

.app-title {
  cursor: pointer;
}

.app-title:hover {
  text-decoration: underline;
}
</style>
