import React, { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle, Ban, CheckCircle2, Clock, Copy, FileText, MessageSquareWarning,
  PauseCircle, PhoneCall, PlayCircle, ScanText, Send, ShieldAlert, Sparkles,
} from 'lucide-react'
import { apiGet, apiPost } from '../api'

const CHANNELS = ['whatsapp', 'sms', 'telegram', 'other']

const FAMILY_STYLES = {
  urgency: 'bg-amber-500/25 text-amber-200 border-b border-amber-400/70',
  fear_threat: 'bg-red-600/30 text-red-100 border-b border-red-400/80',
  fake_reward: 'bg-fuchsia-500/25 text-fuchsia-100 border-b border-fuchsia-400/70',
  payment_request: 'bg-rose-600/30 text-rose-100 border-b border-rose-400/80',
  credential_phishing: 'bg-red-500/35 text-red-100 border-b border-red-400',
  impersonation: 'bg-sky-500/25 text-sky-100 border-b border-sky-400/70',
  secrecy: 'bg-orange-500/25 text-orange-100 border-b border-orange-400/70',
}

function scoreColor(score) {
  if (score >= 80) return 'text-red-400'
  if (score >= 60) return 'text-rose-300'
  if (score >= 35) return 'text-amber-300'
  return 'text-emerald-400'
}

function HighlightedText({ sentence, highlights }) {
  const text = sentence.text
  const hits = []
  for (const h of highlights) {
    let from = 0
    while (true) {
      const idx = text.toLowerCase().indexOf(h.phrase.toLowerCase(), from)
      if (idx < 0) break
      hits.push({ start: idx, end: idx + h.phrase.length, h })
      from = idx + Math.max(1, h.phrase.length)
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
        title={`${hit.h.tactic}: ${hit.h.explanation}`}
        className={`rounded px-0.5 ${FAMILY_STYLES[hit.h.family] || 'bg-zinc-700 text-white border-b border-zinc-400'}`}
      >
        {text.slice(hit.start, hit.end)}
      </mark>,
    )
    cursor = hit.end
  })
  if (cursor < text.length) parts.push(<span key="tail">{text.slice(cursor)}</span>)
  return <>{parts}</>
}

export function ConversationDetectorView({ onProtectionActivated }) {
  const [text, setText] = useState('')
  const [channel, setChannel] = useState('whatsapp')
  const [sender, setSender] = useState('')
  const [samples, setSamples] = useState([])
  const [history, setHistory] = useState([])
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [protecting, setProtecting] = useState(false)

  const loadMeta = useCallback(async () => {
    try {
      const [ex, hist] = await Promise.all([
        apiGet('/api/conversation/examples'),
        apiGet('/api/conversation/analyses?limit=12'),
      ])
      setSamples(ex.samples || [])
      setHistory(hist.analyses || [])
    } catch (e) {
      setError(e.message)
    }
  }, [])

  useEffect(() => { loadMeta() }, [loadMeta])

  const analyze = async (overrideText, overrideChannel) => {
    const message = (overrideText ?? text).trim()
    if (message.length < 8) {
      setError('Paste at least 8 characters of the suspicious conversation.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const data = await apiPost('/api/conversation/analyze', {
        message,
        channel: overrideChannel ?? channel,
        sender: sender.trim() || undefined,
      })
      setResult(data)
      if (overrideText !== undefined) setText(overrideText)
      if (overrideChannel !== undefined) setChannel(overrideChannel)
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
        reason: `Scam conversation detected: ${result.verdict}`,
        duration_minutes: 30,
        conversation_analysis_id: result.analysis_id,
        target_upi: result.suspect_upi_ids?.[0],
      })
      onProtectionActivated?.()
    } catch (e) {
      setError(e.message)
    } finally {
      setProtecting(false)
    }
  }

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
      {/* Input panel */}
      <div className="xl:col-span-5 rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-4">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-lg bg-red-600/15 border border-red-600/30 flex items-center justify-center text-red-400 shrink-0">
            <MessageSquareWarning className="w-4.5 h-4.5" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-zinc-100">Paste Suspicious Conversation</h2>
            <p className="text-[11.5px] text-zinc-500 mt-0.5">
              Detect manipulation, urgency, fake rewards, payment requests & OTP harvesting before any payment is made.
            </p>
          </div>
        </div>

        <div className="flex gap-1.5 flex-wrap">
          {CHANNELS.map((c) => (
            <button
              key={c}
              onClick={() => setChannel(c)}
              className={`px-3 py-1 rounded-md text-[11px] uppercase tracking-wide font-medium transition ${
                channel === c ? 'bg-red-600/20 text-red-300 border border-red-600/40' : 'bg-[#101012] text-zinc-500 border border-[#27272a] hover:text-zinc-300'
              }`}
            >
              {c}
            </button>
          ))}
        </div>

        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={9}
          placeholder="Paste the WhatsApp, SMS, or Telegram message here…"
          className="w-full px-3 py-2.5 rounded-lg bg-[#101012] border border-[#27272a] text-[12.5px] text-zinc-100 leading-relaxed outline-none focus:border-red-500 resize-y"
        />

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <input
            value={sender}
            onChange={(e) => setSender(e.target.value)}
            placeholder="Sender name / number (optional)"
            className="px-3 py-2 rounded-lg bg-[#101012] border border-[#27272a] text-xs text-zinc-100 outline-none focus:border-red-500"
          />
          <button
            onClick={() => analyze()}
            disabled={busy}
            className="px-4 py-2 rounded-lg bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white text-xs font-semibold flex items-center justify-center gap-1.5"
          >
            <ScanText className="w-3.5 h-3.5" /> {busy ? 'Analysing…' : 'Analyse Conversation'}
          </button>
        </div>

        {error && <div className="text-[11.5px] text-red-400">{error}</div>}

        <div className="pt-3 border-t border-[#222226]">
          <div className="text-[11px] text-zinc-500 mb-2">Quick demo samples (click to analyse)</div>
          <div className="space-y-1.5">
            {samples.map((s) => (
              <button
                key={s.id}
                onClick={() => analyze(s.message, s.channel)}
                disabled={busy}
                className="w-full text-left px-3 py-2 rounded-lg bg-[#101012] border border-[#27272a] hover:border-zinc-600 text-[11.5px] text-zinc-300 flex items-center justify-between gap-2"
              >
                <span className="truncate">{s.title}</span>
                <span className="text-[10px] uppercase text-zinc-500 shrink-0">{s.channel}</span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Results panel */}
      <div className="xl:col-span-7 space-y-4">
        {!result ? (
          <div className="rounded-xl bg-[#161618] border border-[#242428] p-10 text-center space-y-2">
            <Sparkles className="w-7 h-7 mx-auto text-zinc-600" />
            <div className="text-sm text-zinc-300">Explainable scam conversation analysis</div>
            <p className="text-xs text-zinc-500 max-w-md mx-auto">
              Every flagged word or sentence is highlighted with the exact manipulation tactic and a plain-language explanation.
              Run a sample above to see it in action.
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
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2 py-1 rounded bg-[#101012] border border-[#27272a] text-[10.5px] text-zinc-400 uppercase">{result.channel}</span>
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
              {result.extracted_signals && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {Object.entries(result.extracted_signals).filter(([, v]) => v.length).map(([k, vals]) => (
                    <span key={k} className="px-2 py-0.5 rounded bg-[#101012] border border-[#27272a] text-[10.5px] text-zinc-400">
                      <span className="text-zinc-500">{k.replace('_', ' ')}:</span> {vals.slice(0, 3).join(', ')}
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* Sentence-by-sentence highlighted explanation */}
            <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-zinc-200">Sentence-by-Sentence Evidence</h3>
                <span className="text-[10.5px] text-zinc-500">Hover a highlighted phrase for the exact reason</span>
              </div>
              <div className="space-y-2">
                {result.sentences.map((s) => (
                  <div key={s.index} className="p-3 rounded-lg bg-[#101012] border border-[#27272a] space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px] uppercase tracking-wide text-zinc-500">Sentence {s.index + 1}</span>
                      <span className={`text-[11px] font-medium tabular-nums ${scoreColor(s.risk_score)}`}>{s.risk_score}/100 · {s.verdict}</span>
                    </div>
                    <p className="text-[12.5px] text-zinc-200 leading-relaxed">
                      <HighlightedText sentence={s} highlights={result.highlights || []} />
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

            {/* Tactics & guidance */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
                <h3 className="text-xs font-semibold text-zinc-200">Detected Manipulation Tactics</h3>
                {result.tactics?.length ? result.tactics.map((t) => (
                  <div key={t.family} className="p-3 rounded-lg bg-[#101012] border border-[#27272a]">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11.5px] font-medium text-zinc-100">{t.tactic}</span>
                      <span className="text-[10.5px] text-red-400 tabular-nums">+{t.score_contribution}</span>
                    </div>
                    <div className="text-[10.5px] text-zinc-400 mt-1">{t.explanation}</div>
                    <div className="flex flex-wrap gap-1 mt-1.5">
                      {t.phrases.slice(0, 6).map((p, i) => (
                        <span key={i} className="px-1.5 py-0.5 rounded bg-red-500/10 border border-red-500/20 text-[10px] text-red-300">“{p}”</span>
                      ))}
                    </div>
                  </div>
                )) : <div className="text-xs text-zinc-500 py-4">No scam tactic phrases detected.</div>}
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
                  <span>
                    Official India cybercrime reporting: <strong>Helpline 1930</strong> ·{' '}
                    <strong>cybercrime.gov.in</strong>
                  </span>
                </div>
              </div>
            </div>
          </>
        )}

        {history.length > 0 && (
          <div className="rounded-xl bg-[#161618] border border-[#242428] p-4">
            <div className="text-xs font-semibold text-zinc-200 mb-2">Recent Analyses</div>
            <div className="space-y-1.5 max-h-44 overflow-y-auto">
              {history.slice(0, 8).map((h) => (
                <button
                  key={h.analysis_id}
                  onClick={() => setResult(h)}
                  className="w-full text-left px-3 py-1.5 rounded-lg bg-[#101012] border border-[#27272a] hover:border-zinc-600 flex items-center justify-between gap-2 text-[11px]"
                >
                  <span className="text-zinc-300 truncate">{h.message_excerpt}</span>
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

export function EmergencyProtectionView({ onStatusChange }) {
  const [status, setStatus] = useState(null)
  const [sessions, setSessions] = useState([])
  const [scope, setScope] = useState('global')
  const [duration, setDuration] = useState(30)
  const [reason, setReason] = useState('Suspected fraud — temporary payment safety freeze')
  const [report, setReport] = useState(null)
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    try {
      const [st, sess] = await Promise.all([
        apiGet('/api/emergency/status'),
        apiGet('/api/emergency/sessions?limit=12'),
      ])
      setStatus(st)
      setSessions(sess.sessions || [])
      if (st.session?.report) setReport(st.session.report)
    } catch (e) {
      setError(e.message)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const activate = async () => {
    setBusy(true)
    setError(null)
    try {
      const res = await apiPost('/api/emergency/activate', {
        scope,
        duration_minutes: Number(duration),
        reason,
      })
      setReport(res.report)
      onStatusChange?.(res.session)
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const deactivate = async () => {
    setBusy(true)
    setError(null)
    try {
      await apiPost('/api/emergency/deactivate', { session_id: status?.session?.session_id })
      onStatusChange?.(null)
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const generateReport = async () => {
    setBusy(true)
    setError(null)
    try {
      const res = await apiPost('/api/emergency/report', {
        session_id: status?.session?.session_id,
        reason,
      })
      setReport(res.report)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const copyReport = async () => {
    if (!report?.complaint_text) return
    try {
      await navigator.clipboard.writeText(report.complaint_text)
      setCopied(true)
      setTimeout(() => setCopied(false), 2500)
    } catch {
      setError('Clipboard unavailable — select and copy the report text manually.')
    }
  }

  const active = status?.active
  const resources = status?.official_resources || {}

  return (
    <div className="space-y-4">
      {/* Status banner */}
      <div className={`rounded-xl border p-5 flex flex-wrap items-center justify-between gap-4 ${
        active ? 'bg-red-950/40 border-red-700/60' : 'bg-[#161618] border-[#242428]'
      }`}>
        <div className="flex items-start gap-3">
          <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${
            active ? 'bg-red-600 text-white animate-pulse' : 'bg-red-600/15 text-red-400 border border-red-600/30'
          }`}>
            {active ? <PauseCircle className="w-5 h-5" /> : <ShieldAlert className="w-5 h-5" />}
          </div>
          <div>
            <h2 className="text-sm font-semibold text-zinc-100">
              {active ? 'Emergency Protection Mode ACTIVE — Outgoing Payments Paused' : 'Emergency Financial Protection Mode'}
            </h2>
            <p className="text-[11.5px] text-zinc-400 mt-0.5">
              {active
                ? `Session ${status.session.session_id} · ${status.session.scope.toUpperCase()} scope · expires ${status.session.expires_at?.slice(11, 19)} UTC`
                : 'One-click safety freeze for simulated outgoing payments, instant complaint draft, and official reporting steps.'}
            </p>
          </div>
        </div>
        {active ? (
          <button onClick={deactivate} disabled={busy} className="px-4 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-100 text-xs font-semibold flex items-center gap-1.5">
            <PlayCircle className="w-3.5 h-3.5" /> Deactivate Protection
          </button>
        ) : (
          <div className="flex flex-wrap items-center gap-2 text-[11px]">
            <select value={scope} onChange={(e) => setScope(e.target.value)} className="px-2.5 py-1.5 rounded-md bg-[#101012] border border-[#27272a] text-zinc-200 outline-none">
              <option value="global">Global (all simulated payments)</option>
              <option value="user">User scope</option>
            </select>
            <select value={duration} onChange={(e) => setDuration(e.target.value)} className="px-2.5 py-1.5 rounded-md bg-[#101012] border border-[#27272a] text-zinc-200 outline-none">
              {[5, 15, 30, 60, 120].map((d) => <option key={d} value={d}>{d} min</option>)}
            </select>
            <button onClick={activate} disabled={busy} className="px-4 py-2 rounded-lg bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white text-xs font-semibold flex items-center gap-1.5">
              <Ban className="w-3.5 h-3.5" /> {busy ? 'Activating…' : 'Activate Emergency Mode'}
            </button>
          </div>
        )}
      </div>

      {error && <div className="px-4 py-2 rounded-lg bg-red-950/40 border border-red-800/50 text-xs text-red-300">{error}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Instructions & official contacts */}
        <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-4">
          <div>
            <h3 className="text-xs font-semibold text-zinc-200 flex items-center gap-1.5"><AlertTriangle className="w-3.5 h-3.5 text-red-400" /> Immediate Fraud-Prevention Instructions</h3>
            <ul className="mt-2 space-y-1.5">
              {(status?.instructions || []).map((step, i) => (
                <li key={i} className="text-[11.5px] text-zinc-300 flex gap-2 leading-relaxed">
                  <span className="text-red-400 font-semibold">{i + 1}.</span> {step}
                </li>
              ))}
            </ul>
          </div>
          <div className="pt-3 border-t border-[#222226]">
            <h3 className="text-xs font-semibold text-zinc-200 flex items-center gap-1.5"><PhoneCall className="w-3.5 h-3.5 text-emerald-400" /> Steps to Contact Your Bank</h3>
            <ul className="mt-2 space-y-1.5">
              {(resources.bank_steps || []).map((step, i) => (
                <li key={i} className="text-[11.5px] text-zinc-300 flex gap-2 leading-relaxed">
                  <span className="text-emerald-400 font-semibold">{i + 1}.</span> {step}
                </li>
              ))}
            </ul>
          </div>
          <div className="pt-3 border-t border-[#222226] rounded-lg bg-red-950/25 border border-red-900/40 p-3 space-y-1">
            <div className="text-xs font-semibold text-red-300">Official Indian Cybercrime Reporting</div>
            <div className="text-[11.5px] text-zinc-200">24×7 Helpline: <strong className="text-white">1930</strong></div>
            <div className="text-[11.5px] text-zinc-200">Portal: <strong className="text-white">https://cybercrime.gov.in</strong></div>
            <div className="text-[10.5px] text-zinc-500 pt-1">{resources.disclaimer}</div>
          </div>
        </div>

        {/* Report */}
        <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-xs font-semibold text-zinc-200 flex items-center gap-1.5"><FileText className="w-3.5 h-3.5 text-amber-400" /> Suspicious Transaction Report</h3>
            <div className="flex gap-1.5">
              <button onClick={generateReport} disabled={busy} className="px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-[11px] text-zinc-200">
                Generate / Refresh
              </button>
              {report?.complaint_text && (
                <button onClick={copyReport} className="px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-[11px] text-zinc-200 flex items-center gap-1">
                  <Copy className="w-3 h-3" /> {copied ? 'Copied' : 'Copy'}
                </button>
              )}
            </div>
          </div>
          <input
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Reason / complaint summary"
            className="w-full px-3 py-2 rounded-lg bg-[#101012] border border-[#27272a] text-xs text-zinc-100 outline-none focus:border-red-500"
          />
          {report ? (
            <div className="space-y-2">
              <div className="flex flex-wrap gap-2 text-[10.5px]">
                <span className="px-2 py-0.5 rounded bg-[#101012] border border-[#27272a] text-zinc-400">{report.report_id}</span>
                <span className="px-2 py-0.5 rounded bg-red-600/15 border border-red-600/30 text-red-300">{report.transaction_count} flagged txn(s) · ₹{report.total_suspicious_amount?.toLocaleString()}</span>
                {report.alert_id && <span className="px-2 py-0.5 rounded bg-amber-500/15 border border-amber-500/30 text-amber-300">Alert {report.alert_id}</span>}
              </div>
              <pre className="max-h-72 overflow-y-auto p-3 rounded-lg bg-[#101012] border border-[#27272a] text-[10.5px] text-zinc-300 whitespace-pre-wrap leading-relaxed font-mono">
                {report.complaint_text}
              </pre>
            </div>
          ) : (
            <div className="py-10 text-center text-xs text-zinc-500">Activate protection or generate a report to prepare a complaint draft.</div>
          )}
        </div>
      </div>

      {sessions.length > 0 && (
        <div className="rounded-xl bg-[#161618] border border-[#242428] p-4">
          <div className="text-xs font-semibold text-zinc-200 mb-2 flex items-center gap-1.5"><Clock className="w-3.5 h-3.5 text-zinc-400" /> Protection Sessions</div>
          <div className="space-y-1.5">
            {sessions.slice(0, 8).map((s) => (
              <div key={s.session_id} className="px-3 py-2 rounded-lg bg-[#101012] border border-[#27272a] flex flex-wrap items-center justify-between gap-2 text-[11px]">
                <span className="font-mono text-zinc-300">{s.session_id}</span>
                <span className="text-zinc-500">{s.scope} · {s.duration_minutes} min · {s.reason}</span>
                <span className={`px-2 py-0.5 rounded text-[10px] uppercase ${s.status === 'active' ? 'bg-red-600/20 text-red-300' : 'bg-zinc-800 text-zinc-400'}`}>{s.status}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
