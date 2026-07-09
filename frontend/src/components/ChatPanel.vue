<template>
  <div class="chat-panel column fit">
    <div class="chat-toolbar row items-center q-pa-sm q-gutter-sm">
      <q-select v-model="chatStore.selectedProvider" :options="providerOptions" label="プロバイダ" dense outlined style="min-width:120px" />
      <q-select v-model="chatStore.selectedModel" :options="modelOptions" label="モデル" dense outlined style="min-width:180px" />
    </div>
    <div ref="messagesEl" class="messages-scroll q-pa-sm">
      <div v-for="(msg, i) in chatStore.messages" :key="messageKey(msg, i)" class="q-mb-md">
        <template v-if="msg.role === 'preview'">
          <div class="text-caption text-grey-7 q-mb-xs chat-meta">課題プレビュー</div>
          <div class="chat-assistant-block">
            <ProblemPreviewWidget
              v-if="msg.sessionId && msg.problemSchemaId && msg.previewId"
              :session-id="msg.sessionId"
              :problem-schema-id="msg.problemSchemaId"
              :reload-token="msg.previewToken"
              :solved="msg.solved === true"
              :input-snapshot="msg.inputSnapshot"
              @solved="(payload) => onPreviewSolved(msg.previewId!, payload)"
            />
          </div>
        </template>
        <template v-else>
          <div class="text-caption text-grey-7 q-mb-xs chat-meta row justify-between items-baseline">
            <span v-if="msg.createdAt" class="chat-meta-time">{{ formatMessageTime(msg.createdAt) }}</span>
            <span v-else class="chat-meta-time" />
            <span class="chat-meta-role">{{ msg.role === 'user' ? 'あなた' : 'アシスタント' }}</span>
          </div>
          <div v-if="msg.role === 'user'" class="chat-bubble chat-bubble--user">
            {{ msg.content }}
          </div>
          <div v-else class="chat-assistant-block">
            <div v-if="msg.content" class="chat-bubble chat-bubble--assistant">
              <div class="chat-markdown" v-html="renderChatMarkdown(msg.content)" />
            </div>
            <div
              v-if="msg.widgetPayload?.solution_type"
              class="widget-with-meta"
            >
              <TimelineWidget v-if="msg.widgetPayload.solution_type === 'timeline'" :payload="msg.widgetPayload as any" />
              <Route2dWidget v-if="msg.widgetPayload.solution_type === 'route_2d'" :payload="msg.widgetPayload as any" />
              <TableWidget v-if="msg.widgetPayload.solution_type === 'table'" :payload="msg.widgetPayload as any" />
              <Packing3dWidget v-if="msg.widgetPayload.solution_type === 'packing_3d'" :payload="msg.widgetPayload as any" />
              <div v-if="msg.meta" class="chat-duration widget-duration">{{ msg.meta }}</div>
            </div>
            <div v-if="msg.meta && !msg.widgetPayload?.solution_type" class="chat-duration">{{ msg.meta }}</div>
          </div>
        </template>
      </div>
    </div>
    <div class="input-row row q-pa-sm q-gutter-sm items-end">
      <q-input
        v-model="inputText"
        class="col"
        dense
        outlined
        type="textarea"
        autogrow
        :rows="1"
        placeholder="メッセージを入力..."
        @keydown.enter="onInputKeydown"
      />
      <q-btn label="送信（Ctrl+Enter）" color="primary" :loading="chatStore.streaming" @click="send" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref, computed, watch } from 'vue'
import { useChatStore } from '@/stores/chatStore'
import { api, streamChat } from '@/api/client'
import { renderChatMarkdown, formatAssistantMeta, formatSolveMeta } from '@/utils/markdown'
import { formatMessageTime } from '@/utils/datetime'
import TimelineWidget from '@/widgets/TimelineWidget.vue'
import Route2dWidget from '@/widgets/Route2dWidget.vue'
import TableWidget from '@/widgets/TableWidget.vue'
import Packing3dWidget from '@/widgets/Packing3dWidget.vue'
import ProblemPreviewWidget from '@/components/ProblemPreviewWidget.vue'

const props = defineProps<{ sessionId: string; problemSchemaId?: string | null }>()
const chatStore = useChatStore()
const inputText = ref('')
const models = ref<{ provider: string; model: string; label: string }[]>([])
const providers = ref<string[]>([])
const messagesEl = ref<HTMLElement | null>(null)

const providerOptions = computed(() =>
  providers.value.length ? providers.value : [...new Set(models.value.map((m) => m.provider))],
)
const modelOptions = computed(() =>
  models.value.filter((m) => m.provider === chatStore.selectedProvider).map((m) => m.model),
)

watch(
  () => props.sessionId,
  (sessionId) => {
    void loadHistory(sessionId)
  },
  { immediate: true },
)

watch(
  () => props.problemSchemaId,
  (problemSchemaId, prev) => {
    if (problemSchemaId !== prev && props.sessionId) {
      void loadHistory(props.sessionId)
    }
  },
)

function messageKey(msg: (typeof chatStore.messages)[number], index: number) {
  if (msg.messageId) {
    return msg.messageId
  }
  if (msg.role === 'preview' && msg.previewId) {
    return msg.previewId
  }
  return `${msg.role}-${index}`
}

async function loadHistory(sessionId: string) {
  if (chatStore.streaming) return
  try {
    const rows = await api.listSessionMessages(sessionId)
    chatStore.loadSessionHistory(rows, sessionId, props.problemSchemaId)
  } catch (e) {
    console.warn('[chat] failed to load history', e)
    chatStore.resetSession(sessionId, props.problemSchemaId)
  }
}

async function onPreviewSolved(
  previewId: string,
  payload: {
    content: string
    widgetPayload?: Record<string, unknown>
    meta?: string
  },
) {
  chatStore.markPreviewSolved(previewId)
  chatStore.insertSolveResult(previewId, payload)
  await loadHistory(props.sessionId)
}

watch(
  () => chatStore.selectedProvider,
  (provider) => {
    const available = models.value.filter((m) => m.provider === provider).map((m) => m.model)
    if (available.length && !available.includes(chatStore.selectedModel)) {
      chatStore.selectedModel = available[0]
    }
  },
)

onMounted(async () => {
  try {
    const res = await api.listModels()
    models.value = res.items
    providers.value = res.providers ?? []
    chatStore.selectedProvider = res.default.provider
    chatStore.selectedModel = res.default.model
  } catch (e) {
    console.warn('[chat] LLM モデル一覧の取得に失敗:', e)
  }
})

function onInputKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && event.ctrlKey) {
    event.preventDefault()
    send()
  }
}

function scrollPreviewIntoView() {
  requestAnimationFrame(() => {
    const root = messagesEl.value
    if (!root) return
    const previews = root.querySelectorAll('.problem-preview')
    const last = previews[previews.length - 1] as HTMLElement | undefined
    if (!last) return
    const top = last.offsetTop - root.offsetTop
    root.scrollTo({ top: Math.max(0, top - 8), behavior: 'smooth' })
  })
}

async function send() {
  if (!inputText.value.trim() || chatStore.streaming) return
  const text = inputText.value
  inputText.value = ''
  chatStore.addMessage({ role: 'user', content: text })
  chatStore.addMessage({ role: 'assistant', content: '' })
  chatStore.streaming = true
  let durationMs = 0
  let model = chatStore.selectedModel
  let usage: { prompt_tokens_peak?: number; context_limit?: number } = {}
  let tokenCount = 0
  console.info('[chat] send', {
    sessionId: props.sessionId,
    provider: chatStore.selectedProvider,
    model: chatStore.selectedModel,
    chars: text.length,
  })
  try {
    await streamChat(
      props.sessionId,
      chatStore.messages
        .filter((m) => m.role !== 'preview' && m.content)
        .map((m) => ({ role: m.role, content: m.content })),
      chatStore.selectedProvider,
      chatStore.selectedModel,
      (event, data) => {
        console.debug('[chat] event', event, data)
        if (event === 'token') {
          tokenCount += 1
          chatStore.appendToLastAssistant(data.content as string)
        }
        if (event === 'replace') {
          chatStore.setLastAssistantContent((data.content as string) ?? '')
        }
        if (event === 'preview') {
          const sid = (data.session_id as string) || props.sessionId
          const schemaId = data.problem_schema_id as string
          if (sid && schemaId) {
            chatStore.insertPreview(sid, schemaId)
            scrollPreviewIntoView()
          } else {
            console.warn('[chat] preview event missing ids', data)
          }
        }
        if (event === 'widget') {
          let target: (typeof chatStore.messages)[number] | undefined
          for (let i = chatStore.messages.length - 1; i >= 0; i -= 1) {
            if (chatStore.messages[i].role === 'assistant') {
              target = chatStore.messages[i]
              break
            }
          }
          if (target) {
            const wp = data.widget_payload as Record<string, unknown> | undefined
            if (wp && Object.keys(wp).length > 0) {
              target.widgetPayload = wp
            }
            const dm = data.duration_ms as number | undefined
            if (dm != null) {
              target.meta = formatSolveMeta(dm)
            }
          }
        }
        if (event === 'done') { durationMs = data.duration_ms as number; model = data.model as string }
        if (event === 'usage') usage = data as typeof usage
      },
    )
    const lastAssistant = [...chatStore.messages].reverse().find((m) => m.role === 'assistant')
    if (lastAssistant && !lastAssistant.content.trim()) {
      lastAssistant.content = '（応答が空でした。下部のサーバーログで chat_api / mcp_tool / chat_error を確認してください）'
    }
    if (lastAssistant && !lastAssistant.widgetPayload?.solution_type) {
      lastAssistant.meta = formatAssistantMeta(durationMs, model, usage)
    }
    console.info('[chat] done', { durationMs, tokenCount })
  } catch (e) {
    console.error('[chat] error', e)
    chatStore.appendToLastAssistant(`\n\nエラー: ${(e as Error).message}`)
  } finally {
    chatStore.streaming = false
    await loadHistory(props.sessionId)
  }
}
</script>

<style scoped>
.chat-panel {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.chat-toolbar {
  flex: 0 0 auto;
  border-bottom: 1px solid #e0e0e0;
  background: #fff;
}

.messages-scroll {
  flex: 1 1 0;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
}

.input-row {
  flex: 0 0 auto;
  border-top: 1px solid #e0e0e0;
  background: #fff;
}

.messages-scroll :deep(.problem-preview) {
  max-height: min(55vh, 480px);
  overflow-y: auto;
}

.chat-meta {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.chat-meta-time {
  flex: 1 1 auto;
  min-width: 0;
}

.chat-meta-role {
  flex: 0 0 auto;
  margin-left: auto;
}

.chat-bubble {
  word-break: break-word;
  overflow-wrap: anywhere;
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.5;
}

.chat-bubble--user {
  white-space: pre-wrap;
  background: #e3f2fd;
  margin-left: 24px;
}

.chat-bubble--assistant {
  white-space: normal;
  background: #f5f5f5;
}

.chat-markdown {
  white-space: normal;
}

.chat-assistant-block {
  margin-right: 24px;
}

.chat-duration {
  margin-top: 4px;
  text-align: right;
  font-size: 11px;
  color: rgba(0, 0, 0, 0.45);
  line-height: 1;
}

.widget-with-meta {
  position: relative;
}

.widget-duration {
  margin-top: 4px;
}

.chat-markdown :deep(p) {
  margin: 0 0 0.5em;
}

.chat-markdown :deep(p:last-child) {
  margin-bottom: 0;
}

.chat-markdown :deep(:is(h1, h2, h3, h4, h5, h6)) {
  margin: 0.35em 0 0.2em;
  font-weight: 600;
  line-height: 1.4;
}

.chat-markdown :deep(:is(h1, h2, h3, h4, h5, h6):first-child) {
  margin-top: 0;
}

.chat-markdown :deep(h1) {
  font-size: 1.15em;
}

.chat-markdown :deep(h2) {
  font-size: 1.1em;
}

.chat-markdown :deep(h3) {
  font-size: 1.05em;
}

.chat-markdown :deep(h4),
.chat-markdown :deep(h5),
.chat-markdown :deep(h6) {
  font-size: 1em;
}

.chat-markdown :deep(ul),
.chat-markdown :deep(ol) {
  margin: 0.25em 0 0.5em;
  padding-left: 1.25em;
}

.chat-markdown :deep(li) {
  margin: 0.15em 0;
}

.chat-markdown :deep(code) {
  font-family: Consolas, monospace;
  font-size: 0.9em;
  background: rgba(0, 0, 0, 0.06);
  padding: 0.1em 0.35em;
  border-radius: 3px;
}

.chat-markdown :deep(pre) {
  margin: 0.5em 0;
  padding: 0.5em 0.75em;
  background: rgba(0, 0, 0, 0.06);
  border-radius: 4px;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-word;
}

.chat-markdown :deep(strong) {
  font-weight: 600;
}

.chat-markdown :deep(a) {
  color: #1976d2;
  text-decoration: underline;
}

.chat-markdown :deep(table) {
  width: 100%;
  margin: 0.5em 0;
  border-collapse: collapse;
  font-size: 0.9em;
}

.chat-markdown :deep(th),
.chat-markdown :deep(td) {
  border: 1px solid rgba(0, 0, 0, 0.12);
  padding: 0.35em 0.6em;
  text-align: left;
  vertical-align: top;
}

.chat-markdown :deep(th) {
  background: rgba(0, 0, 0, 0.04);
  font-weight: 600;
}
</style>
