import DOMPurify from 'dompurify'
import { marked } from 'marked'

marked.use({
  gfm: true,
  breaks: false,
})

/** チャット用 Markdown 前処理（連続空行の正規化のみ） */
export function normalizeChatMarkdown(source: string): string {
  if (!source) return ''
  return source.replace(/\r\n/g, '\n').replace(/\n{3,}/g, '\n\n').trimEnd()
}

export function renderChatMarkdown(text: string): string {
  const normalized = normalizeChatMarkdown(text)
  if (!normalized) return ''
  return DOMPurify.sanitize(marked.parse(normalized, { async: false }) as string)
}

export function formatSolveMeta(durationMs: number): string {
  return `${(durationMs / 1000).toFixed(1)} s`
}

export function formatAssistantMeta(durationMs: number, model: string, usage?: { prompt_tokens_peak?: number; context_limit?: number }): string {
  const sec = (durationMs / 1000).toFixed(1)
  const usageStr = usage?.prompt_tokens_peak && usage?.context_limit
    ? ` ${usage.prompt_tokens_peak} / ${usage.context_limit}`
    : ''
  return `${sec} s ${model}${usageStr}`
}
