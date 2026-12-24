import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './styles.css'

const examples = [
  ['Valid invoice', 'valid.pdf'],
  ['Wrong total', 'wrong-total.pdf'],
  ['Missing number', 'missing-number.pdf'],
]

const labels = [
  ['invoice_number', 'Invoice number'], ['invoice_date', 'Invoice date'],
  ['subtotal', 'Subtotal'], ['tax', 'Tax'], ['total', 'Printed total'],
]

function App() {
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const [manual, setManual] = useState(null)

  useEffect(() => {
    if (!file) {
      setPreview('')
      return
    }
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  function select(next) {
    setError('')
    setResult(null)
    setManual(null)
    if (next && !next.name.toLowerCase().endsWith('.pdf')) {
      setFile(null)
      setError('Choose a PDF invoice.')
      return
    }
    if (next && next.size > 5 * 1024 * 1024) {
      setFile(null)
      setError('Choose a PDF no larger than 5 MB.')
      return
    }
    setFile(next)
  }

  async function loadExample(filename) {
    setPending(true)
    try {
      const response = await fetch(`/samples/${filename}`)
      if (!response.ok) throw new Error('The sample could not be loaded.')
      select(new File([await response.blob()], filename, { type: 'application/pdf' }))
    } catch {
      setError('The sample could not be loaded.')
    } finally {
      setPending(false)
    }
  }

  async function submit(event) {
    event.preventDefault()
    if (!file || pending) return
    setResult(null)
    setManual(null)
    setError('')
    setPending(true)
    const body = new FormData()
    body.append('invoice', file)
    try {
      const response = await fetch('/api/invoices/review', { method: 'POST', body })
      const payload = await response.json().catch(() => null)
      if (!response.ok || !payload?.fields) {
        throw new Error(typeof payload?.detail === 'string' ? payload.detail : 'The invoice could not be reviewed.')
      }
      setResult(payload)
    } catch (failure) {
      setError(failure instanceof TypeError ? 'Could not reach the review service. Try again.' : failure.message)
    } finally {
      setPending(false)
    }
  }

  async function revalidate() {
    if (!manual || pending) return
    setPending(true)
    setError('')
    try {
      const response = await fetch('/api/invoices/revalidate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(manual),
      })
      const payload = await response.json().catch(() => null)
      if (!response.ok || !payload?.fields) throw new Error('Could not recheck the entered fields.')
      setResult(payload)
      setManual(null)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setPending(false)
    }
  }

  return (
    <>
      <header><div className="shell brand"><span aria-hidden="true">▤</span> Invoice Review Assistant</div></header>
      <main className="shell">
        <div className="intro">
          <h1>Review an invoice</h1>
          <p>Extract the details and check whether the numbers add up.</p>
        </div>
        <div className="workspace">
          <form className="panel upload" onSubmit={submit}>
            <h2>Invoice PDF</h2>
            <label className="file-label">
              <input type="file" accept=".pdf,application/pdf" disabled={pending}
                onChange={event => {
                  select(event.target.files?.[0] ?? null)
                  event.target.value = ''
                }} />
              <strong>{file ? 'Choose a different PDF' : 'Choose a PDF'}</strong>
              <small>Text-based PDF · up to 5 MB and 5 pages</small>
            </label>
            {file && <div className="selected">
              <span>{file.name}</span>
              {preview && <a href={preview} target="_blank" rel="noreferrer">View PDF ↗</a>}
            </div>}
            <button type="submit" className="primary" disabled={!file || pending}>
              {pending ? 'Working…' : 'Review invoice →'}
            </button>
            <div className="samples">
              <span>Try a sample</span>
              <div>{examples.map(([label, name]) => (
                <button type="button" key={name} disabled={pending} onClick={() => loadExample(name)}>{label}</button>
              ))}</div>
            </div>
          </form>
          <section className="panel output" aria-labelledby="result-heading" aria-busy={pending}>
            <div className="heading">
              <h2 id="result-heading">Review result</h2>
              {result && <span className={result.issues.length ? 'badge warning' : 'badge pass'}>{result.status}</span>}
            </div>
            <div className="result" aria-live="polite">
              {error && <p className="alert">{error}</p>}
              {result ? (
                <>
                  <dl>
                    {labels.map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{result.fields[key] ?? 'Unavailable'}</dd></div>)}
                    <div><dt>Expected total</dt><dd>{result.expected_total ?? 'Unavailable'}</dd></div>
                    {result.difference !== null && <div><dt>Difference</dt><dd>{result.difference}</dd></div>}
                  </dl>
                  {result.issues.length > 0 && <ul>{result.issues.map(issue => <li key={issue}>{issue}</li>)}</ul>}
                  <small className="mode">{result.mode === 'manual' ? 'Reviewer-entered values (not verified against PDF)' : result.mode === 'gemini' ? 'Extracted with Gemini' : 'Extracted with local rules'}</small>
                  {result.workflow && <p className="mode">Workflow: {result.workflow.trace.join(' → ')}</p>}
                  {result.issues.length > 0 && !manual && <button type="button" className="primary" disabled={pending} onClick={() => setManual({...result.fields})}>Manually transcribe fields</button>}
                  {manual && <>
                    <p>Check the original PDF and enter only the printed values. Rechecking does not approve payment.</p>
                    {labels.map(([key, label]) => <label key={key} style={{display:'block', margin:'8px 0'}}>{label}
                      <input style={{display:'block', width:'100%'}} value={manual[key] ?? ''} maxLength={key === 'invoice_number' || key === 'invoice_date' ? 120 : 32} disabled={pending} onChange={event => setManual({...manual, [key]: event.target.value})}/>
                    </label>)}
                    <button type="button" className="primary" disabled={pending} onClick={revalidate}>Recheck entered values</button>
                    <button type="button" disabled={pending} onClick={() => setManual(null)}>Cancel</button>
                  </>}
                </>
              ) : <p className="empty">{pending ? 'Checking the invoice…' : 'The extracted fields and validation results will appear here.'}</p>}
            </div>
          </section>
        </div>
      </main>
    </>
  )
}

createRoot(document.getElementById('root')).render(<App />)
