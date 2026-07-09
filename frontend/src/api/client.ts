const API_BASE = '/api'

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    const detail = err.detail
    const message =
      (typeof detail === 'object' && detail?.message) ||
      (typeof detail === 'string' ? detail : undefined) ||
      err.message ||
      res.statusText
    throw new Error(message)
  }
  if (res.status === 204) return undefined as T
  return res.json()
}

export interface Session {
  session_id: string
  title: string
  problem_schema_id: string | null
  created_at: string
  row_version: number
}

export interface ProblemSchema {
  problem_schema_id: string
  display_name: string
  description: string
  default_solver: string
  solution_type: string
}

export interface SessionChatMessage {
  message_id: string
  role: string
  content: string
  created_at: string
  metadata_json?: Record<string, unknown> | null
}

export const api = {
  health: () => request<{ status: string }>('/health'),
  listSessions: () => request<Session[]>('/sessions'),
  createSession: (title: string, problem_schema_id?: string) =>
    request<Session>('/sessions', {
      method: 'POST',
      body: JSON.stringify({ title, problem_schema_id }),
    }),
  deleteSession: (id: string) => request<void>(`/sessions/${id}`, { method: 'DELETE' }),
  listSchemas: () => request<ProblemSchema[]>('/problem-schemas'),
  getSchema: (id: string) => request<Record<string, unknown>>(`/problem-schemas/${id}`),
  listInput: (sessionId: string, table: string) =>
    request<Record<string, unknown>[]>(`/sessions/${sessionId}/input/${table}`),
  createInput: (sessionId: string, table: string, data: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/sessions/${sessionId}/input/${table}`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  updateInput: (
    sessionId: string,
    table: string,
    rowId: number,
    data: Record<string, unknown>,
    rowVersion: number,
  ) =>
    request<Record<string, unknown>>(`/sessions/${sessionId}/input/${table}/${rowId}`, {
      method: 'PUT',
      body: JSON.stringify({ ...data, row_version: rowVersion }),
    }),
  deleteInput: (sessionId: string, table: string, rowId: number) =>
    request<void>(`/sessions/${sessionId}/input/${table}/${rowId}`, { method: 'DELETE' }),
  uploadInputCsv: async (sessionId: string, table: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    const res = await fetch(`${API_BASE}/sessions/${sessionId}/input/${table}/csv`, {
      method: 'POST',
      body: form,
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({}))
      const detail = err.detail
      const message =
        (typeof detail === 'object' && detail?.message) ||
        (typeof detail === 'string' ? detail : undefined) ||
        err.message ||
        res.statusText
      throw new Error(message)
    }
    return res.json() as Promise<{ inserted: number; errors: { row: number; message: string }[] }>
  },
  templateCsvUrl: (schemaId: string, logicalTable: string) =>
    `${API_BASE}/problem-schemas/${encodeURIComponent(schemaId)}/templates/${encodeURIComponent(logicalTable)}.csv`,
  solve: (sessionId: string, problem_schema: string, solver?: string) =>
    request<Record<string, unknown>>(`/sessions/${sessionId}/solve`, {
      method: 'POST',
      body: JSON.stringify({ problem_schema, solver }),
    }),
  listModels: () =>
    request<{
      items: { provider: string; model: string; label: string }[]
      providers: string[]
      default: { provider: string; model: string }
    }>('/ai/models'),
  listSessionMessages: (sessionId: string) =>
    request<SessionChatMessage[]>(`/sessions/${sessionId}/messages`),
  recentLogs: (after: number) => request<{ items: Record<string, unknown>[]; next_cursor: number }>(`/logs/recent?after=${after}`),
}

export async function streamChat(
  sessionId: string,
  messages: { role: string; content: string }[],
  llmProvider?: string,
  model?: string,
  onEvent?: (event: string, data: Record<string, unknown>) => void,
): Promise<void> {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify({ messages, llm_provider: llmProvider, model }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    const detail = (err as { detail?: { message?: string } | string }).detail
    const message =
      (typeof detail === 'object' && detail?.message) ||
      (typeof detail === 'string' ? detail : undefined) ||
      `Chat failed: ${res.status}`
    throw new Error(message)
  }
  const reader = res.body?.getReader()
  if (!reader) {
    throw new Error('チャット応答ストリームを取得できませんでした')
  }
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split('\n\n')
    buffer = parts.pop() || ''
    for (const part of parts) {
      const lines = part.split('\n')
      let event = 'message'
      let data = ''
      for (const line of lines) {
        if (line.startsWith('event: ')) event = line.slice(7)
        if (line.startsWith('data: ')) data = line.slice(6)
      }
      if (!data) continue
      const parsed = JSON.parse(data) as Record<string, unknown>
      onEvent?.(event, parsed)
      if (event === 'error') {
        throw new Error(String(parsed.message || 'チャットエラー'))
      }
    }
  }
}
