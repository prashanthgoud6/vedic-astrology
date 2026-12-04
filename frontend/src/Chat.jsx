import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import { streamChat } from './api'

const SUGGESTIONS = [
  'What does my Moon sign say about me?',
  'What is my current dasha period about?',
  'Which placement is strongest in my chart?',
]

export default function Chat({ birth }) {
  // Each message is { role: 'user' | 'assistant', text }.
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const endRef = useRef(null)

  // Keep the newest message in view.
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'nearest' })
  }, [messages, busy])

  async function ask(question) {
    const text = question.trim()
    if (!text || busy) return
    const conversation = [...messages, { role: 'user', text }]
    setMessages(conversation)
    setDraft('')
    setError('')
    setBusy(true)
    try {
      // Show the answer growing as each piece arrives.
      await streamChat(birth, conversation, (answer) => {
        setMessages([...conversation, { role: 'assistant', text: answer }])
      })
    } catch (failure) {
      // Take the unanswered question back out and put it in the box to retry.
      setMessages(messages)
      setDraft(text)
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card">
      <h2>Ask about your chart</h2>
      <p className="muted">Ask anything about your placements or dasha periods. Follow-up questions work too.</p>

      {messages.length === 0 && (
        <div className="suggestions">
          {SUGGESTIONS.map((suggestion) => (
            <button key={suggestion} type="button" onClick={() => ask(suggestion)} disabled={busy}>
              {suggestion}
            </button>
          ))}
        </div>
      )}

      {(messages.length > 0 || busy) && (
        <div className="messages" aria-live="polite">
          {messages.map((message, index) => (
            <div key={index} className={`message ${message.role}`}>
              {message.role === 'assistant' ? <Markdown>{message.text}</Markdown> : message.text}
            </div>
          ))}
          {busy && messages.at(-1)?.role === 'user' && <div className="message assistant muted">Thinking…</div>}
          <div ref={endRef} />
        </div>
      )}

      {error && <p className="error">{error}</p>}

      <form
        className="ask"
        onSubmit={(event) => {
          event.preventDefault()
          ask(draft)
        }}
      >
        <input
          type="text"
          maxLength={500}
          placeholder="Type your question"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          aria-label="Your question"
        />
        <button className="primary" type="submit" disabled={busy || !draft.trim()}>
          Ask
        </button>
      </form>
    </section>
  )
}
