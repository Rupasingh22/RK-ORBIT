import React, { useEffect, useState } from 'react'
import { Bot, History, Plus, Send, ShieldCheck, Sparkles } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { Badge, PageHeader } from '../components/ui/Primitives'

interface SourceRef {
  type: string
  id: string
  label: string
  data_source?: string
}

interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  sources?: SourceRef[]
  mode?: string
}

interface ConversationSummary {
  id: string
  title: string
  created_at: string
  updated_at: string
}

const WELCOME_MESSAGE: ChatMessage = {
  role: 'assistant',
  content:
    'Hello! I am the RK-ORBIT AI Operations Assistant. I inspect only your authorized tenant records and remain strictly **read-only** (I never execute infrastructure changes directly). How can I help investigate your environment?',
  mode: 'demo',
}

const SUGGESTIONS = [
  'Summarize active alerts and degraded resources',
  'Run root cause analysis on current failures',
  'What are our top cost drivers and idle resources?',
  'Show recent deployments and rollback references',
  'Draft a change plan for the idle dev instance',
]

function renderInlineMarkdown(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|_[^_]+_)/g)
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={i} className="font-semibold text-white">
          {part.slice(2, -2)}
        </strong>
      )
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={i} className="rounded bg-slate-800/90 px-1.5 py-0.5 font-mono text-[12px] text-cyan-300">
          {part.slice(1, -1)}
        </code>
      )
    }
    if (part.startsWith('_') && part.endsWith('_') && part.length > 2) {
      return (
        <em key={i} className="italic text-slate-300">
          {part.slice(1, -1)}
        </em>
      )
    }
    return <React.Fragment key={i}>{part}</React.Fragment>
  })
}

export function AssistantPage() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME_MESSAGE])
  const [input, setInput] = useState('')
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [loadingHistory, setLoadingHistory] = useState(true)

  const loadConversation = async (id: string) => {
    try {
      const detail = await apiRequest<{
        id: string
        title: string
        messages: { role: 'user' | 'assistant'; content: string; sources?: SourceRef[]; mode?: string }[]
      }>(`/ai/conversations/${id}`)
      setConversationId(detail.id)
      setMessages(detail.messages.length > 0 ? detail.messages : [WELCOME_MESSAGE])
    } catch {
      setMessages([WELCOME_MESSAGE])
    }
  }

  const refreshConversations = async (autoLoadLatest = false) => {
    try {
      const list = await apiRequest<ConversationSummary[]>('/ai/conversations')
      setConversations(list)
      if (autoLoadLatest && list.length > 0) {
        await loadConversation(list[0].id)
      }
    } catch {
      // keep welcome message on history fetch error
    } finally {
      setLoadingHistory(false)
    }
  }

  useEffect(() => {
    refreshConversations(true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const startNewChat = () => {
    setConversationId(null)
    setMessages([WELCOME_MESSAGE])
  }

  const ask = async (question: string) => {
    const q = question.trim()
    if (!q || loading) return
    setInput('')
    setMessages((prev) => [...prev, { role: 'user', content: q }])
    setLoading(true)
    try {
      const res = await apiRequest<{
        conversation_id: string
        answer: string
        sources: SourceRef[]
        mode: string
      }>('/ai/ask', {
        method: 'POST',
        body: JSON.stringify({ question: q, conversation_id: conversationId }),
      })
      setConversationId(res.conversation_id)
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: res.answer, sources: res.sources, mode: res.mode },
      ])
      await refreshConversations(false)
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: err instanceof Error ? err.message : 'Assistant request failed', mode: 'error' },
      ])
    } finally {
      setLoading(false)
    }
  }

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    ask(input)
  }

  return (
    <div className="flex h-[calc(100vh-8.5rem)] flex-col">
      <PageHeader
        title="AI Operations Assistant"
        subtitle="Permission-aware, source-grounded diagnostics with root cause analysis & prompt-injection guardrails"
        actions={
          <div className="flex items-center gap-2">
            <button type="button" onClick={startNewChat} className="btn-secondary text-xs">
              <Plus className="h-3.5 w-3.5" />
              New Chat
            </button>
            <Badge variant="success">
              <ShieldCheck className="h-3 w-3" /> Read-Only Enforced
            </Badge>
          </div>
        }
      />

      <div className="grid flex-1 grid-cols-1 gap-4 overflow-hidden lg:grid-cols-4">
        <aside className="panel hidden flex-col overflow-hidden lg:flex">
          <div className="flex items-center gap-2 border-b border-slate-800 px-4 py-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            <History className="h-3.5 w-3.5 text-cyan-400" />
            History ({conversations.length})
          </div>
          <div className="flex-1 space-y-1 overflow-y-auto p-2">
            {loadingHistory && <p className="px-2 py-3 text-xs text-slate-500">Loading history…</p>}
            {!loadingHistory && conversations.length === 0 && (
              <p className="px-2 py-3 text-xs text-slate-500">No saved conversations yet.</p>
            )}
            {conversations.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => loadConversation(c.id)}
                className={`w-full rounded-lg border px-3 py-2 text-left text-xs transition ${
                  c.id === conversationId
                    ? 'border-cyan-500/40 bg-cyan-500/10 text-cyan-200'
                    : 'border-transparent text-slate-300 hover:border-slate-700 hover:bg-navy-950/70'
                }`}
              >
                <p className="truncate font-medium">{c.title}</p>
              </button>
            ))}
          </div>
        </aside>

        <div className="panel flex flex-1 flex-col overflow-hidden lg:col-span-3">
          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {messages.map((m, idx) => (
              <div key={idx} className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                {m.role === 'assistant' && (
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-cyan-500/30 bg-cyan-500/15 text-cyan-300">
                    <Bot className="h-4 w-4" />
                  </div>
                )}
                <div
                  className={`max-w-2xl rounded-xl border px-4 py-3 text-sm leading-relaxed ${
                    m.role === 'user'
                      ? 'border-blue-500/40 bg-blue-600/20 text-slate-100'
                      : 'border-slate-800 bg-navy-950/90 text-slate-200'
                  }`}
                >
                  <div className="whitespace-pre-wrap">{renderInlineMarkdown(m.content)}</div>
                  {m.sources && m.sources.length > 0 && (
                    <div className="mt-3 border-t border-slate-800 pt-2">
                      <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                        Sources Referenced
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {m.sources.map((s) => (
                          <Badge key={`${s.type}-${s.id}`} variant={s.type === 'policy' ? 'danger' : 'cyan'}>
                            {s.label}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}
                  {m.mode && (
                    <p className="mt-2 text-[10px] uppercase tracking-wider text-slate-500">mode: {m.mode}</p>
                  )}
                </div>
              </div>
            ))}
            {loading && <p className="text-xs text-cyan-400">Analyzing authorized infrastructure records…</p>}
          </div>

          <div className="border-t border-slate-800 bg-navy-950/70 p-4">
            <div className="mb-3 flex flex-wrap gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => ask(s)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-navy-900 px-3 py-1 text-[11px] text-slate-300 transition hover:border-cyan-500/50 hover:text-cyan-300"
                >
                  <Sparkles className="h-3 w-3 text-cyan-400" />
                  {s}
                </button>
              ))}
            </div>
            <form onSubmit={onSubmit} className="flex gap-2">
              <input
                id="assistant-prompt"
                name="question"
                aria-label="Ask the AI Operations Assistant"
                className="input-field flex-1"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask about alerts, root cause analysis, cost spikes, idle resources, deployments…"
              />
              <button type="submit" disabled={loading || !input.trim()} className="btn-primary">
                <Send className="h-4 w-4" />
                Send
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  )
}
