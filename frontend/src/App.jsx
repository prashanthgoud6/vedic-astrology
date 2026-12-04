import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import { fetchChart, fetchReading } from './api'
import BirthForm from './BirthForm'
import Chat from './Chat'
import DashaTimeline from './DashaTimeline'
import { PLANETS } from './planets'
import SouthIndianChart from './SouthIndianChart'
import Summary from './Summary'
import './App.css'

function PlanetTable({ chart }) {
  const rows = [chart.ascendant, ...chart.planets]
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Graha</th>
            <th>Sign</th>
            <th>Degree</th>
            <th>Nakshatra</th>
            <th>Pada</th>
            <th>House</th>
            <th>Navamsa</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.name}>
              <td>
                <span className="dot" style={{ background: PLANETS[row.name]?.color ?? 'var(--gold)' }} />
                {row.name}
                {row.retrograde && <span className="tag">retrograde</span>}
              </td>
              <td>{row.sign}</td>
              <td>{row.degree_in_sign.toFixed(2)}°</td>
              <td>{row.nakshatra}</td>
              <td>{row.pada}</td>
              <td>{row.house}</td>
              <td>
                {row.navamsa_sign}
                {row.name !== 'Ascendant' && row.sign === row.navamsa_sign && <span className="tag">vargottama</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Welcome() {
  const steps = [
    { title: 'Your chart', text: 'The ascendant and nine grahas, placed by sign, house and nakshatra.' },
    { title: 'Your periods', text: 'The Vimshottari dasha timeline, with the period you are in today.' },
    { title: 'Your questions', text: 'A written reading, and a chat that answers from your own chart.' },
  ]
  return (
    <section className="welcome">
      {steps.map((step, index) => (
        <div key={step.title} className="card">
          <span className="step">{index + 1}</span>
          <h2>{step.title}</h2>
          <p className="muted">{step.text}</p>
        </div>
      ))}
    </section>
  )
}

export default function App() {
  const [birth, setBirth] = useState(null)
  const [chart, setChart] = useState(null)
  const [chartError, setChartError] = useState('')
  const [loadingChart, setLoadingChart] = useState(false)

  const [reading, setReading] = useState('')
  const [readingError, setReadingError] = useState('')
  const [loadingReading, setLoadingReading] = useState(false)
  const [copied, setCopied] = useState(false)
  const [variant, setVariant] = useState('rasi')

  const resultsRef = useRef(null)

  // Bring the results into view when a new chart arrives.
  useEffect(() => {
    if (chart) resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [chart])

  async function handleBirth(details) {
    setLoadingChart(true)
    setChartError('')
    setReading('')
    setReadingError('')
    try {
      setChart(await fetchChart(details))
      setBirth(details)
    } catch (error) {
      setChart(null)
      setChartError(error.message)
    } finally {
      setLoadingChart(false)
    }
  }

  async function handleReading() {
    setLoadingReading(true)
    setReadingError('')
    setCopied(false)
    try {
      const result = await fetchReading(birth)
      setReading(result.reading)
    } catch (error) {
      setReadingError(error.message)
    } finally {
      setLoadingReading(false)
    }
  }

  async function copyReading() {
    try {
      await navigator.clipboard.writeText(reading)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }

  return (
    <main>
      <header className="hero">
        <div className="mark" aria-hidden="true">
          <span />
        </div>
        <div>
          <h1>Jyotish</h1>
          <p>Your Vedic birth chart, calculated precisely and explained in plain language.</p>
        </div>
      </header>

      <BirthForm onSubmit={handleBirth} busy={loadingChart} />
      {chartError && <p className="error">{chartError}</p>}

      {!chart && <Welcome />}

      {chart && (
        <div className="report" ref={resultsRef}>
          <Summary chart={chart} />

          <section className="card two-col">
            <div>
              <div className="card-head">
                <h2>Birth chart</h2>
                <div className="tabs" role="tablist" aria-label="Chart type">
                  <button type="button" role="tab" aria-selected={variant === 'rasi'} onClick={() => setVariant('rasi')}>
                    Rasi (D1)
                  </button>
                  <button type="button" role="tab" aria-selected={variant === 'navamsa'} onClick={() => setVariant('navamsa')}>
                    Navamsa (D9)
                  </button>
                </div>
              </div>
              <SouthIndianChart chart={chart} variant={variant} />
              <p className="muted small">
                {variant === 'rasi'
                  ? 'The main chart. Small numbers are houses, counted from the ascendant. Hover a planet for its degree.'
                  : 'Each sign divided into nine parts. Traditionally read for the inner strength of each planet, and for marriage.'}
              </p>
            </div>
            <div>
              <h2>Dasha periods</h2>
              <p className="muted">The major periods of a 120-year cycle. Click a period to see its sub-periods.</p>
              <DashaTimeline chart={chart} />
            </div>
          </section>

          <section className="card">
            <h2>Placements</h2>
            <PlanetTable chart={chart} />
          </section>

          <section className="card">
            <div className="card-head">
              <div>
                <h2>Reading</h2>
                <p className="muted">A full written explanation of your chart for a newcomer.</p>
              </div>
              <div className="actions">
                {reading && (
                  <button className="ghost" type="button" onClick={copyReading}>
                    {copied ? 'Copied' : 'Copy'}
                  </button>
                )}
                <button className="primary" type="button" onClick={handleReading} disabled={loadingReading}>
                  {loadingReading ? 'Writing…' : reading ? 'Write it again' : 'Get my reading'}
                </button>
              </div>
            </div>
            {loadingReading && (
              <div className="skeleton" aria-label="Writing your reading">
                <span /><span /><span /><span />
              </div>
            )}
            {readingError && <p className="error">{readingError}</p>}
            {reading && !loadingReading && (
              <article className="reading">
                <Markdown>{reading}</Markdown>
              </article>
            )}
          </section>

          {/* A new key resets the chat when the birth details change. */}
          <Chat key={JSON.stringify(birth)} birth={birth} />
        </div>
      )}

      <footer className="muted small">
        Positions from the Swiss Ephemeris · Lahiri ayanamsa · Readings and answers are written by an AI model.
        Astrology is a tradition, not a basis for medical, legal or financial decisions.
      </footer>
    </main>
  )
}
