// Four headline facts, so a newcomer sees the essentials before the detail.
export default function Summary({ chart }) {
  const moon = chart.planets.find((planet) => planet.name === 'Moon')
  const sun = chart.planets.find((planet) => planet.name === 'Sun')
  const current = chart.current_dasha
  const sub = chart.current_antardasha

  const facts = [
    { label: 'Ascendant (Lagna)', value: chart.ascendant.sign, detail: `${chart.ascendant.nakshatra} nakshatra` },
    { label: 'Moon sign (Rasi)', value: moon.sign, detail: `House ${moon.house}` },
    { label: 'Birth star', value: moon.nakshatra, detail: `Pada ${moon.pada}` },
    { label: 'Sun sign', value: sun.sign, detail: `House ${sun.house}` },
    current
      ? { label: 'Current period', value: `${current.lord} dasha`, detail: sub ? `${sub.lord} sub-period now` : `until ${current.end.slice(0, 4)}` }
      : { label: 'Current period', value: 'None', detail: 'Outside the 120-year cycle' },
  ]

  return (
    <section className="summary">
      {facts.map((fact) => (
        <div key={fact.label} className="fact">
          <span className="fact-label">{fact.label}</span>
          <strong>{fact.value}</strong>
          <span className="muted">{fact.detail}</span>
        </div>
      ))}
    </section>
  )
}
