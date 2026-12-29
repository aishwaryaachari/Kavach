import React, { useCallback, useEffect, useRef, useState } from 'react'
import {
  AlertTriangle, CheckCircle2, FileCheck2, FileText, Mic, PhoneCall,
  ShieldAlert, Sparkles, Upload,
} from 'lucide-react'
import { apiGet, apiPost, apiUpload, API_BASE } from '../api'

const RISK_COLORS = {
  high: 'bg-red-600/25 text-red-200 border-b border-red-400/80',
  medium: 'bg-amber-500/25 text-amber-100 border-b border-amber-400/70',
  low: 'bg-zinc-700/50 text-zinc-200 border-b border-zinc-500',
  positive: 'bg-emerald-600/25 text-emerald-100 border-b border-emerald-400/70',
}

function scoreColor(score) {
  if (score >= 80) return 'text-red-400'
  if (score >= 60) return 'text-rose-300'
  if (score >= 35) return 'text-amber-300'
  return 'text-emerald-400'
}

function HighlightedText({ text, highlights, levelKey = 'family', styles }) {
  const hits = []
  for (const h of highlights) {
    let from = 0
    while (true) {
      const idx = text.toLowerCase().indexOf(String(h.phrase || '').toLowerCase(), from)
      if (idx < 0) break
      hits.push({ start: idx, end: idx + String(h.phrase).length, h })
      from = idx + Math.max(1, String(h.phrase).length)
    }
  }
  hits.sort((a, b) => a.start - b.start || b.end - a.end)
  const chosen = []
  for (const hit of hits) {
    if (!chosen.some((c) => hit.start < c.end && c.start < hit.end)) chosen.push(hit)
  }
  const parts = []
  let cursor = 0
  chosen.forEach((hit, i) => {
    if (hit.start > cursor) parts.push(<span key={`p${i}`}>{text.slice(cursor, hit.start)}</span>)
    parts.push(
      <mark
        key={`h${i}`}
        title={`${hit.h.tactic || hit.h.label}: ${hit.h.explanation}`}
        className={`rounded px-0.5 ${styles[hit.h[levelKey]] || 'bg-zinc-700 text-white'}`}
      >
        {text.slice(hit.start, hit.end)}
      </mark>,
    )
    cursor = hit.end
  })
  if (cursor < text.length) parts.push(<span key="tail">{text.slice(cursor)}</span>)
  return <>{parts}</>
}

const VOICE_STYLES = {
  impersonation: 'bg-sky-500/25 text-sky-100 border-b border-sky-400/70',
  credential_phishing: 'bg-red-500/35 text-red-100 border-b border-red-400',
  fear_threat: 'bg-red-600/30 text-red-100 border-b border-red-400/80',
  urgency: 'bg-amber-500/25 text-amber-200 border-b border-amber-400/70',
  payment_request: 'bg-rose-600/30 text-rose-100 border-b border-rose-400/80',
  fake_reward: 'bg-fuchsia-500/25 text-fuchsia-100 border-b border-fuchsia-400/70',
  secrecy: 'bg-orange-500/25 text-orange-100 border-b border-orange-400/70',
}

export function VoiceDetectorView({ onProtectionActivated }) {
  const [samples, setSamples] = useState([])
  const [history, setHistory] = useState([])
  const [file, setFile] = useState(null)
  const [transcript, setTranscript] = useState('')
  const [caller, setCaller] = useState('')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [protecting, setProtecting] = useState(false)
  const [error, setError] = useState(null)
  const fileRef = useRef(null)

  const loadMeta = useCallback(async () => {
    try {
      const [ex, hist] = await Promise.all([
        apiGet('/api/voice/examples'),
        apiGet('/api/voice/analyses?limit=12'),
      ])
      setSamples(ex.samples || [])
      setHistory(hist.analyses || [])
    } catch (e) {
      setError(e.message)
    }
  }, [])

  useEffect(() => { loadMeta() }, [loadMeta])

  const analyzeUpload = async () => {
    if (!file && transcript.trim().length < 8) {
      setError('Upload an audio recording / transcript file, or paste the call transcript.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const fd = new FormData()
      if (file) fd.append('file', file)
      if (transcript.trim()) fd.append('transcript', transcript.trim())
      if (caller.trim()) fd.append('caller', caller.trim())
      const data = await apiUpload('/api/voice/analyze', fd)
      setResult(data)
      await loadMeta()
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
      const data = await apiPost('/api/voice/analyze-transcript', {
        transcript: sample.transcript,
        caller: sample.caller,
        duration_seconds: sample.duration_seconds,
      })
      setResult(data)
      setTranscript(sample.transcript)
      setCaller(sample.caller || '')
      setFile(null)
      if (fileRef.current) fileRef.current.value = ''
      await loadMeta()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const activateProtection = async () => {
    if (!result) return
    setProtecting(true)
    try {
      await apiPost('/api/emergency/activate', {
        scope: 'global',
        reason: `Suspicious voice call: ${result.verdict}`,
        duration_minutes: 30,
        voice_analysis_id: result.analysis_id,
      })
      onProtectionActivated?.()
    } catch (e) {
      setError(e.message)
    } finally {
      setProtecting(false)
    }
  }

  const highlightMap = Object.fromEntries((result?.highlights || []).map((h) => [h.phrase, h]))

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
      <div className="xl:col-span-5 rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-4">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-lg bg-red-600/15 border border-red-600/30 flex items-center justify-center text-red-400 shrink-0">
            <Mic className="w-4.5 h-4.5" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-zinc-100">Upload Call Recording / Transcript</h2>
            <p className="text-[11.5px] text-zinc-500 mt-0.5">
              Detects fake bank representatives, impersonation, OTP/PIN requests, urgency and remote-access traps.
            </p>
          </div>
        </div>

        <div className="space-y-2">
          <label className="block text-[11px] uppercase tracking-wide text-zinc-500">Audio or Sidecar File</label>
          <input
            ref={fileRef}
            type="file"
            accept=".wav,.mp3,.m4a,.ogg,.webm,.flac,.aac,.amr,.3gp,.txt,.srt,.vtt"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="w-full text-[11.5px] text-zinc-300 file:mr-3 file:px-3 file:py-1.5 file:rounded-md file:border-0 file:bg-zinc-800 file:text-zinc-200 file:text-[11px] hover:file:bg-zinc-700"
          />
          <div className="text-[10.5px] text-zinc-500">
            Audio is inspected locally; attach a pasted transcript or .txt/.srt/.vtt sidecar for phrase-level evidence.
          </div>
        </div>

        <input
          value={caller}
          onChange={(e) => setCaller(e.target.value)}
          placeholder="Caller ID / claimed identity (optional)"
          className="w-full px-3 py-2 rounded-lg bg-[#101012] border border-[#27272a] text-xs text-zinc-100 outline-none focus:border-red-500"
        />
        <textarea
          value={transcript}
          onChange={(e) => setTranscript(e.target.value)}
          rows={6}
          placeholder="Or paste the transcribed phone conversation here…"
          className="w-full px-3 py-2.5 rounded-lg bg-[#101012] border border-[#27272a] text-[12.5px] text-zinc-100 leading-relaxed outline-none focus:border-red-500 resize-y"
        />
        <button
          onClick={analyzeUpload}
          disabled={busy}
          className="w-full px-4 py-2 rounded-lg bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white text-xs font-semibold flex items-center justify-center gap-1.5"
        >
          <Upload className="w-3.5 h-3.5" /> {busy ? 'Analysing…' : 'Analyse Voice Sample'}
        </button>
        {error && <div className="text-[11.5px] text-red-400">{error}</div>}

        <div className="pt-3 border-t border-[#222226]">
          <div className="text-[11px] text-zinc-500 mb-2">Quick demo calls (click to analyse)</div>
          <div className="space-y-1.5">
            {samples.map((s) => (
              <div key={s.id} className="flex items-center gap-1.5">
                <button
                  onClick={() => analyzeSample(s)}
                  disabled={busy}
                  className="flex-1 text-left px-3 py-2 rounded-lg bg-[#101012] border border-[#27272a] hover:border-zinc-600 text-[11.5px] text-zinc-300 truncate"
                >
                  {s.title}
                </button>
                <a
                  href={`${API_BASE}/api/voice/demo-audio/${s.id}`}
                  download
                  title="Download synthetic demo WAV clip"
                  className="px-2 py-2 rounded-lg bg-[#101012] border border-[#27272a] hover:border-zinc-600 text-[10px] text-zinc-400 shrink-0"
                >
                  WAV
                </a>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="xl:col-span-7 space-y-4">
        {!result ? (
          <div className="rounded-xl bg-[#161618] border border-[#242428] p-10 text-center space-y-2">
            <Sparkles className="w-7 h-7 mx-auto text-zinc-600" />
            <div className="text-sm text-zinc-300">Explainable voice fraud-risk report</div>
            <p className="text-xs text-zinc-500 max-w-md mx-auto">
              Every suspicious statement is highlighted with its timestamp, claimed authority, and OTP/credential signals.
            </p>
          </div>
        ) : (
          <>
            <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className={`text-3xl font-semibold tabular-nums ${scoreColor(result.risk_score)}`}>{result.risk_score}</span>
                    <span className="text-xs text-zinc-500">/ 100</span>
                    <span className="px-2 py-0.5 rounded bg-zinc-800 border border-zinc-700 text-[10.5px] text-zinc-300">{result.risk_category}</span>
                  </div>
                  <div className="text-sm font-semibold text-zinc-100 mt-1">{result.verdict}</div>
                  {result.caller && <div className="text-[11px] text-zinc-500 mt-0.5">Caller: {result.caller}</div>}
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2 py-1 rounded bg-[#101012] border border-[#27272a] text-[10.5px] text-zinc-500">{result.analysis_id}</span>
                  {result.risk_score >= 60 && (
                    <button
                      onClick={activateProtection}
                      disabled={protecting}
                      className="px-3 py-1.5 rounded-md bg-red-600 hover:bg-red-500 text-white text-[11px] font-semibold flex items-center gap-1.5"
                    >
                      <ShieldAlert className="w-3.5 h-3.5" /> {protecting ? 'Activating…' : 'Activate Emergency Protection'}
                    </button>
                  )}
                </div>
              </div>
              <p className="text-xs text-zinc-300 leading-relaxed">{result.summary}</p>
              <div className="flex flex-wrap gap-1.5">
                {result.impersonation_claims?.map((c, i) => (
                  <span key={`imp${i}`} className="px-2 py-0.5 rounded bg-sky-500/15 border border-sky-500/30 text-[10.5px] text-sky-300">
                    Claimed identity: {c}
                  </span>
                ))}
                {result.otp_requests?.map((p, i) => (
                  <span key={`otp${i}`} className="px-2 py-0.5 rounded bg-red-600/20 border border-red-600/40 text-[10.5px] text-red-300">
                    OTP / PIN: “{p}”
                  </span>
                ))}
                {result.audio_metadata?.duration_seconds != null && (
                  <span className="px-2 py-0.5 rounded bg-[#101012] border border-[#27272a] text-[10.5px] text-zinc-400">
                    Audio: {result.audio_metadata.duration_seconds}s · {result.audio_metadata.sample_rate || 'container'} Hz
                  </span>
                )}
              </div>
            </div>

            <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-zinc-200">Transcript — Highlighted Statements</h3>
                <span className="text-[10.5px] text-zinc-500">Hover a highlighted phrase for the exact reason</span>
              </div>
              <div className="space-y-2">
                {result.sentences.map((s) => (
                  <div key={s.index} className="p-3 rounded-lg bg-[#101012] border border-[#27272a] space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px] uppercase tracking-wide text-zinc-500">
                        {s.timestamp_label ? `At ${s.timestamp_label}` : `Statement ${s.index + 1}`}
                      </span>
                      <span className={`text-[11px] font-medium tabular-nums ${scoreColor(s.risk_score)}`}>{s.risk_score}/100 · {s.verdict}</span>
                    </div>
                    <p className="text-[12.5px] text-zinc-200 leading-relaxed">
                      <HighlightedText text={s.text} highlights={result.highlights || []} styles={VOICE_STYLES} />
                    </p>
                    {s.reasons?.length > 0 && (
                      <ul className="space-y-0.5 pt-1">
                        {s.reasons.map((r, i) => (
                          <li key={i} className="text-[11px] text-zinc-400 flex gap-1.5">
                            <span className="text-red-400">•</span><span>{r}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
                <h3 className="text-xs font-semibold text-zinc-200">Detected Scam Tactics</h3>
                {result.tactics?.length ? result.tactics.map((t) => (
                  <div key={t.family} className="p-3 rounded-lg bg-[#101012] border border-[#27272a]">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11.5px] font-medium text-zinc-100">{t.tactic}</span>
                      <span className="text-[10.5px] text-red-400 tabular-nums">+{t.score_contribution}</span>
                    </div>
                    <div className="text-[10.5px] text-zinc-400 mt-1">{t.explanation}</div>
                    <div className="flex flex-wrap gap-1 mt-1.5">
                      {t.phrases.slice(0, 5).map((p, i) => (
                        <span key={i} className="px-1.5 py-0.5 rounded bg-red-500/10 border border-red-500/20 text-[10px] text-red-300">“{p}”</span>
                      ))}
                    </div>
                  </div>
                )) : <div className="text-xs text-zinc-500 py-4">No scam statements detected.</div>}
              </div>

              <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
                <h3 className="text-xs font-semibold text-zinc-200">What To Do Now</h3>
                <ul className="space-y-2">
                  {result.safety_guidance?.map((g, i) => (
                    <li key={i} className="text-[11.5px] text-zinc-300 flex gap-2 leading-relaxed">
                      <CheckCircle2 className="w-3.5 h-3.5 text-red-400 shrink-0 mt-0.5" /> {g}
                    </li>
                  ))}
                </ul>
                <div className="pt-3 border-t border-[#222226] rounded-lg bg-red-950/20 border border-red-900/30 p-3 text-[11px] text-red-200 flex items-start gap-2">
                  <PhoneCall className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                  <span>Official India cybercrime reporting: <strong>Helpline 1930</strong> · <strong>cybercrime.gov.in</strong></span>
                </div>
              </div>
            </div>
          </>
        )}

        {history.length > 0 && (
          <div className="rounded-xl bg-[#161618] border border-[#242428] p-4">
            <div className="text-xs font-semibold text-zinc-200 mb-2">Recent Voice Analyses</div>
            <div className="space-y-1.5 max-h-44 overflow-y-auto">
              {history.slice(0, 8).map((h) => (
                <button
                  key={h.analysis_id}
                  onClick={() => setResult(h)}
                  className="w-full text-left px-3 py-1.5 rounded-lg bg-[#101012] border border-[#27272a] hover:border-zinc-600 flex items-center justify-between gap-2 text-[11px]"
                >
                  <span className="text-zinc-300 truncate">{h.caller || h.transcript_excerpt}</span>
                  <span className={`font-semibold tabular-nums shrink-0 ${scoreColor(h.risk_score)}`}>{h.risk_score}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export function AgreementAnalyzerView({ onAnalysis }) {
  const [samples, setSamples] = useState([])
  const [history, setHistory] = useState([])
  const [file, setFile] = useState(null)
  const [text, setText] = useState('')
  const [appName, setAppName] = useState('')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const fileRef = useRef(null)

  const loadMeta = useCallback(async () => {
    try {
      const [ex, hist] = await Promise.all([
        apiGet('/api/lending/agreement/examples'),
        apiGet('/api/lending/agreement/analyses?limit=12'),
      ])
      setSamples(ex.samples || [])
      setHistory(hist.analyses || [])
    } catch (e) {
      setError(e.message)
    }
  }, [])

  useEffect(() => { loadMeta() }, [loadMeta])

  const analyzeUpload = async () => {
    if (!file && text.trim().length < 20) {
      setError('Upload a .pdf / .docx / .txt agreement or paste at least 20 characters of agreement text.')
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
      onAnalysis?.(data)
      await loadMeta()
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
      onAnalysis?.(data)
      await loadMeta()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const fields = result?.fields || {}

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
      <div className="xl:col-span-5 rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-4">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-lg bg-amber-500/15 border border-amber-500/30 flex items-center justify-center text-amber-400 shrink-0">
            <FileCheck2 className="w-4.5 h-4.5" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-zinc-100">Upload Loan Agreement / PDF</h2>
            <p className="text-[11.5px] text-zinc-500 mt-0.5">
              Extracts interest rate, processing fees, hidden charges, repayment amount, penalties, tenure and app permissions.
            </p>
          </div>
        </div>

        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.docx,.txt,.md"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
          className="w-full text-[11.5px] text-zinc-300 file:mr-3 file:px-3 file:py-1.5 file:rounded-md file:border-0 file:bg-zinc-800 file:text-zinc-200 file:text-[11px] hover:file:bg-zinc-700"
        />
        <input
          value={appName}
          onChange={(e) => setAppName(e.target.value)}
          placeholder="App / lender name (optional)"
          className="w-full px-3 py-2 rounded-lg bg-[#101012] border border-[#27272a] text-xs text-zinc-100 outline-none focus:border-amber-500"
        />
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={7}
          placeholder="Or paste loan agreement clauses here…"
          className="w-full px-3 py-2.5 rounded-lg bg-[#101012] border border-[#27272a] text-[12.5px] text-zinc-100 leading-relaxed outline-none focus:border-amber-500 resize-y"
        />
        <button
          onClick={analyzeUpload}
          disabled={busy}
          className="w-full px-4 py-2 rounded-lg bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white text-xs font-semibold flex items-center justify-center gap-1.5"
        >
          <Upload className="w-3.5 h-3.5" /> {busy ? 'Extracting clauses…' : 'Analyse Agreement'}
        </button>
        {error && <div className="text-[11.5px] text-red-400">{error}</div>}

        <div className="pt-3 border-t border-[#222226]">
          <div className="text-[11px] text-zinc-500 mb-2">Quick demo agreements</div>
          <div className="space-y-1.5">
            {samples.map((s) => (
              <div key={s.id} className="flex items-center gap-1.5">
                <button
                  onClick={() => analyzeSample(s)}
                  disabled={busy}
                  className="flex-1 text-left px-3 py-2 rounded-lg bg-[#101012] border border-[#27272a] hover:border-zinc-600 text-[11.5px] text-zinc-300 truncate"
                >
                  {s.title}
                </button>
                <a
                  href={`${API_BASE}/api/lending/agreement/sample-file/${s.id}`}
                  download
                  title="Download synthetic sample PDF"
                  className="px-2 py-2 rounded-lg bg-[#101012] border border-[#27272a] hover:border-zinc-600 text-[10px] text-zinc-400 shrink-0"
                >
                  PDF
                </a>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="xl:col-span-7 space-y-4">
        {!result ? (
          <div className="rounded-xl bg-[#161618] border border-[#242428] p-10 text-center space-y-2">
            <Sparkles className="w-7 h-7 mx-auto text-zinc-600" />
            <div className="text-sm text-zinc-300">Smart clause extraction & highlighted risk report</div>
            <p className="text-xs text-zinc-500 max-w-md mx-auto">
              Upload a text-based PDF, DOCX, or TXT agreement to see every extracted clause with page reference and explanation.
            </p>
          </div>
        ) : (
          <>
            <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className={`text-3xl font-semibold tabular-nums ${scoreColor(result.risk_score)}`}>{result.risk_score}</span>
                    <span className="text-xs text-zinc-500">/ 100</span>
                    <span className="px-2 py-0.5 rounded bg-zinc-800 border border-zinc-700 text-[10.5px] text-zinc-300">{result.risk_category}</span>
                  </div>
                  <div className="text-sm font-semibold text-zinc-100 mt-1">{result.app_name} · {result.filename}</div>
                </div>
                <span className="px-2 py-1 rounded bg-[#101012] border border-[#27272a] text-[10.5px] text-zinc-500">{result.analysis_id}</span>
              </div>
              <p className="text-xs text-zinc-300 leading-relaxed">{result.summary}</p>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-3 gap-2.5">
              {[
                ['Interest Rate', fields.annual_interest_rate_pct != null ? `${fields.annual_interest_rate_pct}% p.a.` : 'Not found'],
                ['Processing Fee', fields.processing_fee_amount != null ? `₹${fields.processing_fee_amount.toLocaleString()}` : fields.processing_fee_pct != null ? `${fields.processing_fee_pct}%` : 'Not found'],
                ['Repayment Amount', fields.repayment_amount_value != null ? `₹${fields.repayment_amount_value.toLocaleString()}` : 'Not found'],
                ['Loan Duration', fields.tenure_days ? `${fields.tenure_days} days` : 'Not found'],
                ['Disbursed vs Advertised', fields.amount_comparison ? `₹${fields.amount_comparison.disbursed.toLocaleString()} / ₹${fields.amount_comparison.advertised.toLocaleString()}` : 'Not found'],
                ['Hidden Charges', `${fields.hidden_charges?.length || 0} clause(s)`],
                ['Late Penalties', `${fields.late_payment_penalties?.length || 0} clause(s)`],
                ['Sensitive Permissions', `${fields.sensitive_permissions?.length || 0} requested`],
                ['Effective APR (X-Ray)', `${result.xray?.effective_apr ?? '—'}%`],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg bg-[#161618] border border-[#242428] p-3">
                  <div className="text-[10.5px] text-zinc-500">{label}</div>
                  <div className="text-[13px] font-semibold text-zinc-100 tabular-nums mt-1">{value}</div>
                </div>
              ))}
            </div>

            <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-zinc-200">Extracted & Highlighted Clauses</h3>
                <span className="text-[10.5px] text-zinc-500">{result.highlights?.length || 0} findings · {result.pages} page(s)</span>
              </div>
              <div className="space-y-2 max-h-[460px] overflow-y-auto pr-1">
                {(result.highlights || []).map((h, i) => (
                  <div key={i} className="p-3 rounded-lg bg-[#101012] border border-[#27272a] space-y-1.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[11.5px] font-medium text-zinc-100">{h.label}</span>
                      <span className={`px-1.5 py-0.5 rounded text-[10px] uppercase ${RISK_COLORS[h.risk_level] || RISK_COLORS.low}`}>
                        {h.risk_level} · p.{h.page}
                      </span>
                    </div>
                    <p className="text-[12px] text-zinc-200 leading-relaxed">
                      <HighlightedText
                        text={h.excerpt}
                        highlights={[highlightMap[h.phrase] || h]}
                        levelKey="risk_level"
                        styles={RISK_COLORS}
                      />
                    </p>
                    <div className="text-[10.5px] text-zinc-500">{h.explanation}</div>
                  </div>
                ))}
                {!result.highlights?.length && <div className="text-xs text-zinc-500 py-4">No key clauses could be extracted from this document.</div>}
              </div>
            </div>

            <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
              <h3 className="text-xs font-semibold text-zinc-200 flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 text-amber-400" /> Recommendation & Safety Steps
              </h3>
              <p className="text-[12px] text-zinc-300">{result.recommendation}</p>
              <ul className="space-y-1.5">
                {(result.safety_guidance || []).map((g, i) => (
                  <li key={i} className="text-[11.5px] text-zinc-400 flex gap-2 leading-relaxed">
                    <CheckCircle2 className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" /> {g}
                  </li>
                ))}
              </ul>
              <div className="pt-2 border-t border-[#222226] text-[10.5px] text-zinc-500 flex items-start gap-1.5">
                <FileText className="w-3.5 h-3.5 shrink-0 mt-0.5" /> {result.disclaimer}
              </div>
            </div>
          </>
        )}

        {history.length > 0 && (
          <div className="rounded-xl bg-[#161618] border border-[#242428] p-4">
            <div className="text-xs font-semibold text-zinc-200 mb-2">Recent Agreement Analyses</div>
            <div className="space-y-1.5 max-h-44 overflow-y-auto">
              {history.slice(0, 8).map((h) => (
                <button
                  key={h.analysis_id}
                  onClick={() => setResult(h)}
                  className="w-full text-left px-3 py-1.5 rounded-lg bg-[#101012] border border-[#27272a] hover:border-zinc-600 flex items-center justify-between gap-2 text-[11px]"
                >
                  <span className="text-zinc-300 truncate">{h.app_name} · {h.filename}</span>
                  <span className={`font-semibold tabular-nums shrink-0 ${scoreColor(h.risk_score)}`}>{h.risk_score}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
