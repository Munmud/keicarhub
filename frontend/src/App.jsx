import { useEffect, useState } from 'react'
import { getHealth, getHello } from './lib/api'
import './App.css'

// Step 12 — renders the live status of the local loop: SPA → sam local API → DynamoDB Local.
function App() {
  const [hello, setHello] = useState(null)
  const [health, setHealth] = useState(null)
  const [errors, setErrors] = useState({})

  useEffect(() => {
    getHello()
      .then(setHello)
      .catch((err) => setErrors((prev) => ({ ...prev, hello: err.message })))
    getHealth()
      .then(setHealth)
      .catch((err) => setErrors((prev) => ({ ...prev, health: err.message })))
  }, [])

  const rows = [
    {
      label: 'GET /hello (Lambda via sam local)',
      ok: Boolean(hello),
      detail: hello?.message ?? errors.hello ?? '…',
    },
    {
      label: 'GET /health (DynamoDB Local)',
      ok: health?.status === 'ok',
      detail: health
        ? `table=${health.table} itemCount=${health.itemCount}`
        : (errors.health ?? '…'),
    },
  ]

  return (
    <main className="container">
      <h1>keicarhub</h1>
      <p className="subtitle">
        Local development loop — SPA → sam local API → DynamoDB Local
        <small> (todo.md Step 12)</small>
      </p>
      <table>
        <thead>
          <tr>
            <th>Check</th>
            <th>Status</th>
            <th>Detail</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.label}>
              <td>{r.label}</td>
              <td className={r.ok ? 'ok' : 'bad'}>{r.ok ? 'OK' : 'FAIL'}</td>
              <td>{r.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </main>
  )
}

export default App

