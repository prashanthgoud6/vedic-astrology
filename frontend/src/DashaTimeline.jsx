import { useState } from 'react'
import { PLANETS } from './planets'

const DAY = 24 * 60 * 60 * 1000
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

// '2026-09-03' -> 'Sep 2026'
const monthYear = (dateText) => `${MONTHS[Number(dateText.slice(5, 7)) - 1]} ${dateText.slice(0, 4)}`

export default function DashaTimeline({ chart }) {
  const dashas = chart.dashas
  const birth = new Date(chart.birth_utc)
  const cycleStart = new Date(dashas[0].start)
  const cycleEnd = new Date(dashas[dashas.length - 1].end)
  const total = cycleEnd - cycleStart
  const share = (from, to) => ((new Date(to) - new Date(from)) / total) * 100

  const current = chart.current_dasha
  const currentSub = chart.current_antardasha
  // Which period's sub-periods are shown; the current one to begin with.
  const [open, setOpen] = useState(current ? current.start : null)
  // Read the clock once, when the timeline first appears.
  const [now] = useState(() => new Date())
  const nowPosition = now >= cycleStart && now <= cycleEnd ? ((now - cycleStart) / total) * 100 : null
  // Age at the start of a period; the first one began before birth.
  const ageAt = (dateText) => Math.max(0, Math.floor((new Date(dateText) - birth) / (365.25 * DAY)))

  return (
    <div>
      <div className="timeline" aria-hidden="true">
        {dashas.map((dasha) => (
          <div
            key={dasha.start}
            className="segment"
            style={{ width: `${share(dasha.start, dasha.end)}%`, background: PLANETS[dasha.lord].color }}
            title={`${dasha.lord}: ${dasha.start.slice(0, 4)} – ${dasha.end.slice(0, 4)}`}
          >
            {PLANETS[dasha.lord].short}
          </div>
        ))}
        {nowPosition !== null && <div className="now-marker" style={{ left: `${nowPosition}%` }} />}
      </div>

      <ol className="dashas">
        {dashas.map((dasha) => {
          const isCurrent = current && dasha.start === current.start
          const isOpen = open === dasha.start
          return (
            <li key={dasha.start} className={isCurrent ? 'current' : ''}>
              <button
                type="button"
                className="dasha-row"
                aria-expanded={isOpen}
                onClick={() => setOpen(isOpen ? null : dasha.start)}
              >
                <span className="dot" style={{ background: PLANETS[dasha.lord].color }} />
                <strong>{dasha.lord}</strong>
                <span>
                  {dasha.start.slice(0, 4)} – {dasha.end.slice(0, 4)}
                </span>
                <span className="muted age">
                  age {ageAt(dasha.start)}–{ageAt(dasha.end)}
                </span>
                {isCurrent && <span className="tag">now</span>}
                <span className="chevron" aria-hidden="true">{isOpen ? '▾' : '▸'}</span>
              </button>
              {isOpen && (
                <ol className="subs">
                  {dasha.antardashas.map((sub) => {
                    const subNow = isCurrent && currentSub && sub.start === currentSub.start
                    return (
                      <li key={sub.start} className={subNow ? 'current' : ''}>
                        <span className="dot" style={{ background: PLANETS[sub.lord].color }} />
                        <span className="sub-lord">
                          {dasha.lord} – {sub.lord}
                        </span>
                        <span className="muted">
                          {monthYear(sub.start)} – {monthYear(sub.end)}
                        </span>
                        {subNow && <span className="tag">now</span>}
                      </li>
                    )
                  })}
                </ol>
              )}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
