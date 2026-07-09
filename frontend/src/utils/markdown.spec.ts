import { describe, it, expect, vi } from 'vitest'

vi.mock('dompurify', () => ({
  default: { sanitize: (html: string) => html },
}))

import { formatAssistantMeta, formatSolveMeta, normalizeChatMarkdown, renderChatMarkdown } from './markdown'

describe('formatSolveMeta', () => {
  it('formats solve duration in seconds', () => {
    expect(formatSolveMeta(2300)).toBe('2.3 s')
    expect(formatSolveMeta(500)).toBe('0.5 s')
  })
})

describe('formatAssistantMeta', () => {
  it('formats duration and model', () => {
    const s = formatAssistantMeta(3200, 'gpt-4o-mini', { prompt_tokens_peak: 100, context_limit: 8192 })
    expect(s).toContain('3.2 s')
    expect(s).toContain('gpt-4o-mini')
    expect(s).toContain('100 / 8192')
  })
})

describe('normalizeChatMarkdown', () => {
  it('collapses excessive blank lines', () => {
    expect(normalizeChatMarkdown('a\n\n\n\nb')).toBe('a\n\nb')
  })

  it('trims trailing whitespace', () => {
    expect(normalizeChatMarkdown('hello\n\n')).toBe('hello')
  })
})

describe('renderChatMarkdown', () => {
  it('does not turn single newlines into br tags', () => {
    const html = renderChatMarkdown('行1\n行2\n行3')
    expect(html).not.toContain('<br')
    expect(html).toContain('<p>')
  })

  it('renders paragraph breaks for double newlines', () => {
    const html = renderChatMarkdown('段落1\n\n段落2')
    expect(html.match(/<p>/g)?.length).toBe(2)
  })

  it('renders headings without oversized default styles', () => {
    const html = renderChatMarkdown('## 見出し\n\n本文')
    expect(html).toContain('<h2>見出し</h2>')
    expect(html).toContain('<p>本文</p>')
  })
})
