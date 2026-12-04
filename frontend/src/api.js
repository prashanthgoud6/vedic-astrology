// All calls to the Python backend live here.

async function request(path, options) {
  let response
  try {
    response = await fetch(`/api${path}`, options)
  } catch {
    throw new Error('Could not reach the server. Is the backend running?')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    // FastAPI puts a readable message in "detail" for errors we raise ourselves.
    const detail = typeof body?.detail === 'string' ? body.detail : 'Please check the details you entered.'
    throw new Error(detail)
  }
  return body
}

function post(path, payload) {
  return request(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function searchPlaces(query) {
  return request(`/places?q=${encodeURIComponent(query)}`)
}

export function fetchChart(birth) {
  return post('/chart', birth)
}

export function fetchReading(birth, question) {
  return post('/reading', { ...birth, question: question || null })
}

// Sends the conversation and calls onText with each piece of the answer as
// it arrives. Resolves with the full answer.
export async function streamChat(birth, messages, onText) {
  let response
  try {
    response = await fetch('/api/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...birth, messages }),
    })
  } catch {
    throw new Error('Could not reach the server. Is the backend running?')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'The question could not be answered.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let answer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    const piece = decoder.decode(value, { stream: true })
    if (piece) {
      answer += piece
      onText(answer)
    }
  }
  if (!answer.trim()) throw new Error('The AI service returned an empty answer.')
  return answer
}
