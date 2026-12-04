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

// variant 'rasi' draws the main chart; 'navamsa' draws the D9 chart, where
// each planet sits in its navamsa sign instead.
export default function SouthIndianChart({ chart, variant = 'rasi' }) {
  const isNavamsa = variant === 'navamsa'
  const signOf = (point) => (isNavamsa ? point.navamsa_sign : point.sign)
  const bySign = {}
  for (const planet of chart.planets) {
    ;(bySign[signOf(planet)] ||= []).push(planet)
  }
  const ascendantIndex = SIGNS.indexOf(signOf(chart.ascendant))

  return (
    <div className="chart" role="img" aria-label={isNavamsa ? 'Navamsa chart, South Indian style' : 'Birth chart, South Indian style'}>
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
                  {isNavamsa && planet.sign === planet.navamsa_sign ? '*' : ''}
                </span>
              ))}
            </span>
          </div>
        )
      })}
      <div className="centre">
        <strong>{isNavamsa ? 'Navamsa (D9)' : 'Rasi (D1)'}</strong>
        <span>{signOf(chart.ascendant)} rising</span>
        <span className="muted">{isNavamsa ? '* same sign as in the Rasi chart' : 'Lahiri · whole-sign houses'}</span>
      </div>
    </div>
  )
}
