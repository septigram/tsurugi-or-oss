import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { SessionChatMessage } from '@/api/client'

export interface ChatMessage {
  role: 'user' | 'assistant' | 'preview'
  content: string
  messageId?: string
  createdAt?: string
  meta?: string
  widgetPayload?: Record<string, unknown>
  /** role === 'preview' のとき課題プレビュー表示用 */
  sessionId?: string
  problemSchemaId?: string
  /** プレビューインスタンスごとの一意 ID */
  previewId?: string
  /** マウント時のデータ読込トリガ（インスタンス固定） */
  previewToken?: number
  /** このプレビューから求解済み */
  solved?: boolean
  /** 生成時（または求解時）に固定した入力データ */
  inputSnapshot?: Record<string, Record<string, unknown>[]>
}

function newPreviewId(): string {
  return `preview-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`
}

export const useChatStore = defineStore('chat', () => {
  const messages = ref<ChatMessage[]>([])
  const selectedProvider = ref<string>('')
  const selectedModel = ref<string>('')
  const streaming = ref(false)

  function addMessage(msg: ChatMessage) {
    messages.value.push(msg)
  }

  function appendToLastAssistant(text: string) {
    for (let i = messages.value.length - 1; i >= 0; i -= 1) {
      if (messages.value[i].role === 'assistant') {
        messages.value[i].content += text
        return
      }
    }
  }

  function setLastAssistantContent(content: string) {
    for (let i = messages.value.length - 1; i >= 0; i -= 1) {
      if (messages.value[i].role === 'assistant') {
        messages.value[i].content = content
        return
      }
    }
  }

  /** set_input 成功ごとに新しいプレビューを追加（既存は残す） */
  function insertPreview(sessionId: string, problemSchemaId: string): string {
    const previewId = newPreviewId()
    const preview: ChatMessage = {
      role: 'preview',
      content: '',
      sessionId,
      problemSchemaId,
      previewId,
      previewToken: Date.now(),
      solved: false,
    }
    const lastIdx = messages.value.length - 1
    if (lastIdx >= 0 && messages.value[lastIdx].role === 'assistant') {
      messages.value.splice(lastIdx, 0, preview)
    } else {
      messages.value.push(preview)
    }
    return previewId
  }

  function markPreviewSolved(previewId: string) {
    const target = messages.value.find((m) => m.role === 'preview' && m.previewId === previewId)
    if (target) {
      target.solved = true
    }
  }

  function insertSolveResult(
    previewId: string,
    msg: Pick<ChatMessage, 'content' | 'widgetPayload' | 'meta'>,
  ) {
    const idx = messages.value.findIndex((m) => m.role === 'preview' && m.previewId === previewId)
    const insertAt = idx >= 0 ? idx + 1 : messages.value.length
    messages.value.splice(insertAt, 0, {
      role: 'assistant',
      content: msg.content,
      widgetPayload: msg.widgetPayload,
      meta: msg.meta,
    })
  }

  function resetSession(sessionId: string, problemSchemaId: string | null | undefined) {
    messages.value = []
    if (problemSchemaId) {
      messages.value.push({
        role: 'preview',
        content: '',
        sessionId,
        problemSchemaId,
        previewId: newPreviewId(),
        previewToken: Date.now(),
        solved: false,
      })
    }
  }

  function mapApiMessage(row: SessionChatMessage, sessionId: string): ChatMessage {
    const metadata = row.metadata_json ?? undefined
    if (metadata?.message_kind === 'preview') {
      const problemSchemaId =
        typeof metadata.problem_schema_id === 'string' ? metadata.problem_schema_id : undefined
      const previewId =
        typeof metadata.preview_id === 'string' ? metadata.preview_id : row.message_id
      const inputSnapshot = metadata.input_snapshot as Record<string, Record<string, unknown>[]> | undefined
      return {
        role: 'preview',
        content: '',
        messageId: row.message_id,
        createdAt: row.created_at,
        sessionId,
        problemSchemaId,
        previewId,
        previewToken: Date.parse(row.created_at) || Date.now(),
        solved: metadata.solved === true,
        inputSnapshot,
      }
    }
    const widgetPayload = metadata?.widget_payload as Record<string, unknown> | undefined
    const meta = typeof metadata?.meta === 'string' ? metadata.meta : undefined
    const role = row.role === 'user' || row.role === 'assistant' ? row.role : 'assistant'
    return {
      role,
      content: row.content,
      messageId: row.message_id,
      createdAt: row.created_at,
      meta,
      widgetPayload,
    }
  }

  function appendSyntheticPreview(sessionId: string, problemSchemaId: string) {
    messages.value.push({
      role: 'preview',
      content: '',
      sessionId,
      problemSchemaId,
      previewId: newPreviewId(),
      previewToken: Date.now(),
      solved: false,
    })
  }

  function loadSessionHistory(
    rows: SessionChatMessage[],
    sessionId: string,
    problemSchemaId: string | null | undefined,
  ) {
    const mapped = rows.map((row) => mapApiMessage(row, sessionId))
    for (let i = 0; i < mapped.length; i += 1) {
      const current = mapped[i]
      if (current.role === 'preview' && !current.solved) {
        const next = mapped[i + 1]
        if (next?.role === 'assistant' && next.widgetPayload) {
          current.solved = true
        }
      }
    }
    messages.value = mapped
    if (!problemSchemaId) return
    const last = messages.value[messages.value.length - 1]
    const hasUnsolvedPreviewAtEnd = last?.role === 'preview' && !last.solved
    if (!hasUnsolvedPreviewAtEnd) {
      appendSyntheticPreview(sessionId, problemSchemaId)
    }
  }

  return {
    messages,
    selectedProvider,
    selectedModel,
    streaming,
    addMessage,
    appendToLastAssistant,
    setLastAssistantContent,
    insertPreview,
    markPreviewSolved,
    insertSolveResult,
    resetSession,
    loadSessionHistory,
  }
})
