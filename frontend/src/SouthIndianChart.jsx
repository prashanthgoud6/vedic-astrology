import { PLANETS } from './planets'

// The South Indian chart style: the twelve signs always sit in the same
// boxes around the edge, and the planets are written into their sign's box.
const SIGNS = [
  'Aries', 'Taurus', 'Gemini', 'Cancer', 'Leo', 'Virgo',
  'Libra', 'Scorpio', 'Sagittarius', 'Capricorn', 'Aquarius', 'Pisces',
]

const SIGN_CELLS = {
  Pisces: [1, 1], Aries: [1, 2], Taurus: [1, 3], Gemini: [1, 4],
  Cancer: [2, 4], Leo: [3, 4], Virgo: [4, 4], Libra: [4, 3],
  Scorpio: [4, 2], Sagittarius: [4, 1], Capricorn: [3, 1], Aquarius: [2, 1],
}

export default function SouthIndianChart({ chart }) {
  const bySign = {}
  for (const planet of chart.planets) {
    ;(bySign[planet.sign] ||= []).push(planet)
  }
  const ascendantIndex = SIGNS.indexOf(chart.ascendant.sign)

  return (
    <div className="chart" role="img" aria-label="South Indian style birth chart">
      {SIGNS.map((sign, index) => {
        const [row, column] = SIGN_CELLS[sign]
        const isAscendant = index === ascendantIndex
        // Whole-sign houses: count signs forward from the ascendant's sign.
        const house = ((index - ascendantIndex + 12) % 12) + 1
        return (
          <div
            key={sign}
            className={`cell${isAscendant ? ' ascendant' : ''}`}
            style={{ gridRow: row, gridColumn: column }}
          >
            <span className="cell-head">
              <span className="sign">{sign}</span>
              <span className="house" title={`House ${house}`}>{house}</span>
            </span>
            <span className="planets">
              {isAscendant && <b className="asc">Asc</b>}
              {(bySign[sign] || []).map((planet) => (
                <span
                  key={planet.name}
                  style={{ color: PLANETS[planet.name].color }}
                  title={`${planet.name} ${planet.degree_in_sign.toFixed(1)}° · ${planet.nakshatra}`}
                >
                  {PLANETS[planet.name].short}
                  {planet.retrograde ? '℞' : ''}
                </span>
              ))}
            </span>
          </div>
        )
      })}
      <div className="centre">
        <strong>Rasi chart</strong>
        <span>{chart.ascendant.sign} rising</span>
        <span className="muted">Lahiri · whole-sign houses</span>
      </div>
    </div>
  )
}
