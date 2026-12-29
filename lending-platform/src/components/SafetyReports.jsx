import React, { useCallback, useEffect, useRef, useState } from 'react'
import {
  AlertTriangle, CheckCircle2, FileCheck2, FileText, ScanSearch, Upload,
} from 'lucide-react'
import { apiGet, apiPost, apiUpload, API_BASE } from '../api'

function formatINR(num) {
  return num == null ? 'Not found' : '₹' + Math.round(Number(num)).toLocaleString('en-IN')
}

function scoreClass(score) {
  if (score >= 80) return 'text-[#d70015]'
  if (score >= 60) return 'text-[#c93500]'
  if (score >= 30) return 'text-[#b25e00]'
  return 'text-[#248a3d]'
}

function riskBadge(level) {
  if (level === 'high') return 'bg-[#ffe5e5] text-[#d70015]'
  if (level === 'medium') return 'bg-[#fff2d6] text-[#9a5b00]'
  return 'bg-[#e8e8ed] text-[#6e6e73]'
}

function HighlightedExcerpt({ excerpt, phrase, riskLevel }) {
  if (!excerpt) return null
  const idx = excerpt.toLowerCase().indexOf(String(phrase || '').toLowerCase())
  if (idx < 0) return <span>{excerpt}</span>
  return (
    <span>
      {excerpt.slice(0, idx)}
      <mark className={`rounded px-0.5 ${riskBadge(riskLevel)}`}>{excerpt.slice(idx, idx + String(phrase).length)}</mark>
      {excerpt.slice(idx + String(phrase).length)}
    </span>
  )
}

export function AgreementAnalyzerView() {
  const [samples, setSamples] = useState([])
  const [file, setFile] = useState(null)
  const [text, setText] = useState('')
  const [appName, setAppName] = useState('')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const fileRef = useRef(null)

  const loadSamples = useCallback(async () => {
    try {
      const res = await apiGet('/api/lending/agreement/examples')
      setSamples(res.samples || [])
    } catch (e) {
      setError(e.message)
    }
  }, [])

  useEffect(() => { loadSamples() }, [loadSamples])

  const analyze = async () => {
    if (!file && text.trim().length < 20) {
      setError('Upload a .pdf / .docx / .txt agreement or paste at least 20 characters.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      let data
      if (file) {
        const fd = new FormData()
        fd.append('file', file)
        if (appName.trim()) fd.append('app_name', appName.trim())
        data = await apiUpload('/api/lending/agreement/analyze', fd)
      } else {
        data = await apiPost('/api/lending/agreement/analyze-text', {
          text: text.trim(),
          filename: 'pasted-agreement.txt',
          app_name: appName.trim() || undefined,
        })
      }
      setResult(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const analyzeSample = async (sample) => {
    setBusy(true)
    setError(null)
    try {
      const data = await apiPost('/api/lending/agreement/analyze-text', {
        text: sample.text,
        filename: sample.filename,
        app_name: sample.app_name,
      })
      setResult(data)
      setText(sample.text)
      setAppName(sample.app_name || '')
      setFile(null)
      if (fileRef.current) fileRef.current.value = ''
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const fields = result?.fields || {}

  return (
    <div className="space-y-8">
      <section className="text-center max-w-2xl mx-auto space-y-3">
        <p className="text-[12px] font-semibold uppercase tracking-[0.08em] text-[#0071e3]">
          Smart Loan Agreement Analyzer
        </p>
        <h1 className="text-[36px] md:text-[44px] leading-[1.08] font-semibold tracking-[-0.035em]">
          Read the fine print before you sign.
        </h1>
        <p className="text-[15px] text-[#6e6e73]">
          Upload a loan agreement PDF to extract the actual interest rate, processing fees, hidden charges,
          repayment amount, late-payment penalties, tenure and app permissions — every clause highlighted.
        </p>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6 items-start">
        <div className="lg:col-span-2 rounded-3xl bg-white border border-[#d2d2d7]/60 p-6 space-y-4 shadow-sm">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-2xl bg-[#eaf2ff] text-[#0071e3] flex items-center justify-center">
              <FileCheck2 className="w-4.5 h-4.5" />
            </div>
            <div className="text-[15px] font-semibold">Upload Agreement</div>
          </div>
          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="w-full text-[12px] text-[#1d1d1f] file:mr-3 file:px-3 file:py-2 file:rounded-xl file:border-0 file:bg-[#f5f5f7] file:text-[#1d1d1f] file:font-medium"
          />
          <input
            value={appName}
            onChange={(e) => setAppName(e.target.value)}
            placeholder="Lender / app name (optional)"
            className="w-full px-3.5 py-2.5 rounded-xl bg-[#f5f5f7] border border-[#d2d2d7]/60 text-[13px] outline-none focus:border-[#0071e3]"
          />
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={7}
            placeholder="Or paste agreement clauses here…"
            className="w-full px-3.5 py-2.5 rounded-xl bg-[#f5f5f7] border border-[#d2d2d7]/60 text-[13px] outline-none focus:border-[#0071e3] resize-y"
          />
          <button
            onClick={analyze}
            disabled={busy}
            className="w-full px-4 py-2.5 rounded-xl bg-[#0071e3] hover:bg-[#0077ed] disabled:opacity-50 text-white text-[13px] font-semibold flex items-center justify-center gap-2"
          >
            <Upload className="w-4 h-4" /> {busy ? 'Extracting clauses…' : 'Analyse Agreement'}
          </button>
          {error && <div className="text-[12px] text-[#d70015]">{error}</div>}

          <div className="pt-3 border-t border-[#e5e5ea] space-y-2">
            <div className="text-[12px] text-[#6e6e73]">Try a sample agreement</div>
            {samples.map((s) => (
              <div key={s.id} className="flex items-center gap-1.5">
                <button
                  onClick={() => analyzeSample(s)}
                  disabled={busy}
                  className="flex-1 text-left px-3 py-2 rounded-xl bg-[#f5f5f7] hover:bg-[#e8e8ed] text-[12.5px] font-medium truncate"
                >
                  {s.title}
                </button>
                <a
                  href={`${API_BASE}/api/lending/agreement/sample-file/${s.id}`}
                  download
                  title="Download sample PDF"
                  className="px-2.5 py-2 rounded-xl bg-[#f5f5f7] hover:bg-[#e8e8ed] text-[11px] text-[#6e6e73]"
                >
                  PDF
                </a>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-3 space-y-5">
          {!result ? (
            <div className="rounded-3xl bg-white border border-[#d2d2d7]/60 p-12 text-center space-y-3">
              <ScanSearch className="w-8 h-8 mx-auto text-[#86868b]" />
              <div className="text-[16px] font-semibold">Clause-level risk report</div>
              <p className="text-[13px] text-[#6e6e73] max-w-md mx-auto">
                Detected numbers and clauses appear as highlighted excerpts with page reference and plain-English explanation.
              </p>
            </div>
          ) : (
            <>
              <div className="rounded-3xl bg-white border border-[#d2d2d7]/60 p-6 space-y-3 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-baseline gap-2">
                      <span className={`text-[40px] font-semibold tracking-tight tabular-nums ${scoreClass(result.risk_score)}`}>
                        {result.risk_score}
                      </span>
                      <span className="text-[13px] text-[#6e6e73]">/ 100 · {result.risk_category}</span>
                    </div>
                    <div className="text-[15px] font-semibold mt-1">{result.app_name}</div>
                    <div className="text-[12px] text-[#6e6e73]">{result.filename} · {result.pages} page(s)</div>
                  </div>
                  <span className="px-3 py-1 rounded-full bg-[#f5f5f7] text-[11px] text-[#6e6e73]">{result.analysis_id}</span>
                </div>
                <p className="text-[13px] text-[#1d1d1f] leading-relaxed">{result.summary}</p>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {[
                  ['Interest Rate', fields.annual_interest_rate_pct != null ? `${fields.annual_interest_rate_pct}% p.a.` : 'Not found'],
                  ['Processing Fee', fields.processing_fee_amount != null ? formatINR(fields.processing_fee_amount) : fields.processing_fee_pct != null ? `${fields.processing_fee_pct}%` : 'Not found'],
                  ['Repayment Amount', formatINR(fields.repayment_amount_value)],
                  ['Loan Duration', fields.tenure_days ? `${fields.tenure_days} days` : 'Not found'],
                  ['Disbursed / Advertised', fields.amount_comparison ? `${formatINR(fields.amount_comparison.disbursed)} / ${formatINR(fields.amount_comparison.advertised)}` : 'Not found'],
                  ['Hidden Charges', `${fields.hidden_charges?.length || 0} clause(s)`],
                  ['Late Penalties', `${fields.late_payment_penalties?.length || 0} clause(s)`],
                  ['Sensitive Permissions', `${fields.sensitive_permissions?.length || 0} requested`],
                  ['Effective APR (X-Ray)', result.xray?.effective_apr != null ? `${result.xray.effective_apr}%` : '—'],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-2xl bg-white border border-[#d2d2d7]/60 p-3.5">
                    <div className="text-[11px] text-[#6e6e73]">{label}</div>
                    <div className="text-[14px] font-semibold tabular-nums mt-1">{value}</div>
                  </div>
                ))}
              </div>

              <div className="rounded-3xl bg-white border border-[#d2d2d7]/60 p-6 space-y-3 shadow-sm">
                <div className="flex items-center justify-between">
                  <h2 className="text-[14px] font-semibold">Highlighted Clauses</h2>
                  <span className="text-[11.5px] text-[#6e6e73]">{result.highlights?.length || 0} findings</span>
                </div>
                <div className="space-y-2.5 max-h-[440px] overflow-y-auto pr-1">
                  {(result.highlights || []).map((h, i) => (
                    <div key={i} className="p-3.5 rounded-2xl bg-[#f5f5f7] space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[13px] font-semibold">{h.label}</span>
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase ${riskBadge(h.risk_level)}`}>
                          {h.risk_level} · p.{h.page}
                        </span>
                      </div>
                      <p className="text-[12.5px] leading-relaxed">
                        <HighlightedExcerpt excerpt={h.excerpt} phrase={h.phrase} riskLevel={h.risk_level} />
                      </p>
                      <div className="text-[11.5px] text-[#6e6e73]">{h.explanation}</div>
                    </div>
                  ))}
                  {!result.highlights?.length && (
                    <div className="text-[13px] text-[#6e6e73] py-4">No key clauses could be extracted.</div>
                  )}
                </div>
              </div>

              <div className="rounded-3xl bg-white border border-[#d2d2d7]/60 p-6 space-y-3 shadow-sm">
                <h2 className="text-[14px] font-semibold flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-[#b25e00]" /> Recommendation
                </h2>
                <p className="text-[13px]">{result.recommendation}</p>
                <ul className="space-y-1.5">
                  {(result.safety_guidance || []).map((g, i) => (
                    <li key={i} className="text-[12.5px] text-[#6e6e73] flex gap-2 leading-relaxed">
                      <CheckCircle2 className="w-4 h-4 text-[#248a3d] shrink-0 mt-0.5" /> {g}
                    </li>
                  ))}
                </ul>
                <div className="pt-2 border-t border-[#e5e5ea] text-[11px] text-[#86868b] flex gap-1.5">
                  <FileText className="w-3.5 h-3.5 shrink-0 mt-0.5" /> {result.disclaimer}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

export function XrayReportView({ result, onBack }) {
  if (!result) {
    return (
      <div className="rounded-3xl bg-white border border-[#d2d2d7]/60 p-12 text-center space-y-3">
        <ScanSearch className="w-8 h-8 mx-auto text-[#86868b]" />
        <div className="text-[16px] font-semibold">No X-Ray report yet</div>
        <button onClick={onBack} className="px-4 py-2 rounded-full bg-[#0071e3] text-white text-[13px] font-medium">
          Back to Apply
        </button>
      </div>
    )
  }
  return (
    <div className="space-y-6 max-w-3xl mx-auto">
      <div className="text-center space-y-2">
        <p className="text-[12px] font-semibold uppercase tracking-[0.08em] text-[#0071e3]">Digital Loan App X-Ray</p>
        <h1 className="text-[34px] font-semibold tracking-[-0.03em]">{result.app_name}</h1>
      </div>
      <div className="rounded-3xl bg-white border border-[#d2d2d7]/60 p-6 space-y-3 shadow-sm">
        <div className="flex items-baseline gap-2">
          <span className={`text-[40px] font-semibold tabular-nums ${scoreClass(result.risk_score)}`}>{result.risk_score}</span>
          <span className="text-[13px] text-[#6e6e73]">/ 100 · {result.risk_category}</span>
        </div>
        <div className="text-[13px] text-[#6e6e73]">
          Advertised APR: {result.advertised_apr}% · Effective APR: <strong className="text-[#1d1d1f]">{result.effective_apr}%</strong> ·
          Disbursement gap: {formatINR(result.disbursement_gap_amount)} ({result.disbursement_gap_pct}%)
        </div>
        <p className="text-[13px]">{result.recommendation}</p>
        {result.sensitive_permissions_flagged?.length > 0 && (
          <div className="flex flex-wrap gap-1.5 pt-1">
            {result.sensitive_permissions_flagged.map((p) => (
              <span key={p} className="px-2 py-0.5 rounded-full bg-[#ffe5e5] text-[#d70015] text-[11px]">{p}</span>
            ))}
          </div>
        )}
      </div>
      <div className="space-y-2.5">
        {(result.indicators || []).map((ind, i) => (
          <div key={i} className="rounded-2xl bg-white border border-[#d2d2d7]/60 p-4 flex gap-3">
            <AlertTriangle className="w-4 h-4 text-[#b25e00] shrink-0 mt-0.5" />
            <div>
              <div className="text-[13px] font-semibold">{ind.factor || ind.title || ind.label || 'Risk indicator'}</div>
              <div className="text-[12px] text-[#6e6e73] mt-0.5">{ind.evidence || ind.detail}</div>
            </div>
          </div>
        ))}
      </div>
      <div className="text-center">
        <button onClick={onBack} className="px-4 py-2 rounded-full bg-[#1d1d1f] text-white text-[13px] font-medium">
          Back to Apply
        </button>
      </div>
    </div>
  )
}
