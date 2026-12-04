import { useEffect, useState } from 'react'
import { searchPlaces } from './api'

function placeLabel(place) {
  return [place.name, place.region, place.country].filter(Boolean).join(', ')
}

export default function BirthForm({ onSubmit, busy }) {
  const [date, setDate] = useState('')
  const [time, setTime] = useState('')
  const [query, setQuery] = useState('')
  const [place, setPlace] = useState(null)
  const [results, setResults] = useState([])
  const [searchError, setSearchError] = useState('')

  // Search a moment after the user stops typing, not on every keystroke.
  useEffect(() => {
    if (place || query.trim().length < 2) return
    let cancelled = false
    const timer = setTimeout(async () => {
      try {
        const found = await searchPlaces(query.trim())
        if (!cancelled) {
          setResults(found)
          setSearchError(found.length ? '' : 'No place found with that name.')
        }
      } catch (error) {
        if (!cancelled) setSearchError(error.message)
      }
    }, 350)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [query, place])

  function choose(found) {
    setPlace(found)
    setQuery(placeLabel(found))
    setResults([])
    setSearchError('')
  }

  function handleSubmit(event) {
    event.preventDefault()
    onSubmit({
      birth_date: date,
      birth_time: time,
      timezone: place.timezone,
      latitude: place.latitude,
      longitude: place.longitude,
    })
  }

  return (
    <form className="card form" onSubmit={handleSubmit}>
      <label>
        Date of birth
        <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
      </label>
      <label>
        Time of birth
        <input type="time" value={time} onChange={(e) => setTime(e.target.value)} required />
      </label>
      <label className="place">
        Place of birth
        <input
          type="text"
          placeholder="Start typing a city, e.g. Hyderabad"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value)
            setPlace(null)
            if (e.target.value.trim().length < 2) setResults([])
          }}
          autoComplete="off"
          required
        />
        {results.length > 0 && (
          <ul className="results">
            {results.map((found) => (
              <li key={`${found.latitude},${found.longitude}`}>
                <button type="button" onClick={() => choose(found)}>
                  {placeLabel(found)}
                </button>
              </li>
            ))}
          </ul>
        )}
        {place && <span className="hint">Timezone: {place.timezone}</span>}
        {!place && searchError && <span className="hint warn">{searchError}</span>}
      </label>
      <button className="primary" type="submit" disabled={busy || !place || !date || !time}>
        {busy ? 'Calculating…' : 'Show my chart'}
      </button>
    </form>
  )
}
