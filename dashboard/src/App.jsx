import React, { useEffect, useState, useCallback, useMemo } from 'react'
import {
  Shield, Activity, Network, Bot, Play, RotateCcw, Pause,
  Fingerprint, TrendingUp, FileSearch, RefreshCw, ChevronRight,
  ChevronDown, Bell, Settings, LayoutGrid, BarChart3, Lock,
  Sparkles, ShieldCheck, X, MessageSquareWarning, ShieldAlert, Mic, FileCheck2
} from 'lucide-react'
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid
} from 'recharts'
import { apiGet, apiPost, apiPatch, WS_URL } from './api'
import FraudGraph from './components/FraudGraph'
import { ConversationDetectorView, EmergencyProtectionView } from './components/SafetyTools'
import { VoiceDetectorView, AgreementAnalyzerView } from './components/AdvancedSafetyTools'

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', group: 'Security', icon: LayoutGrid },
  { id: 'live', label: 'Live Monitoring', group: 'Security', icon: Activity },
  { id: 'intelligence', label: 'Fraud Patterns', group: 'Security', icon: Fingerprint },
  { id: 'graph', label: 'Network Graph', group: 'Security', icon: Network },
  { id: 'detector', label: 'Scam Message Detector', group: 'Security', icon: MessageSquareWarning },
  { id: 'voice', label: 'AI Voice Scam Detector', group: 'Security', icon: Mic },
  { id: 'agreement', label: 'Loan Agreement Analyzer', group: 'Security', icon: FileCheck2 },
  { id: 'agents', label: 'AI Agents', group: 'Operations', icon: Bot },
  { id: 'investigations', label: 'Investigations', group: 'Operations', icon: FileSearch },
  { id: 'blocks', label: 'Block Controls', group: 'Operations', icon: Lock },
  { id: 'emergency', label: 'Emergency Protection', group: 'Operations', icon: ShieldAlert },
  { id: 'simulator', label: 'Scam Simulator', group: 'Operations', icon: Play },
]

function SemiGauge({ label, value = 0 }) {
  const pct = Math.max(0, Math.min(100, Math.round(value)))
  const radius = 52
  const circumference = Math.PI * radius
  const dashOffset = circumference - (pct / 100) * circumference

  return (
    <div className="rounded-xl bg-[#161618] border border-[#242428] p-4 flex flex-col justify-between">
      <div className="flex items-center justify-between">
        <span className="text-[12.5px] font-medium text-zinc-200">{label}</span>
        <span className="text-zinc-500 text-xs">↗</span>
      </div>
      <div className="relative flex flex-col items-center justify-end mt-2 pt-2">
        <svg viewBox="0 0 140 80" className="w-full max-w-[170px] overflow-visible">
          <path
            d="M 18 70 A 52 52 0 0 1 122 70"
            fill="none"
            stroke="#27272a"
            strokeWidth="7"
            strokeLinecap="round"
          />
          <path
            d="M 18 70 A 52 52 0 0 1 122 70"
            fill="none"
            stroke={pct >= 70 ? '#ef4444' : pct >= 40 ? '#fb7185' : '#a1a1aa'}
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
          />
          <text x="16" y="79" fill="#52525b" fontSize="8">0%</text>
          <text x="63" y="12" fill="#52525b" fontSize="8">50%</text>
          <text x="114" y="79" fill="#52525b" fontSize="8">100%</text>
        </svg>
        <div className="-mt-8 text-[28px] font-semibold tracking-tight tabular-nums text-white">
          {pct}<span className="text-sm font-normal text-zinc-500">%</span>
        </div>
      </div>
    </div>
  )
}

function RiskPill({ score }) {
  const s = Number(score || 0)
  if (s >= 80) return <span className="px-2 py-0.5 rounded bg-red-600/20 text-red-400 border border-red-600/30 text-[11px] font-medium tabular-nums">{s} Critical</span>
  if (s >= 60) return <span className="px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/25 text-[11px] font-medium tabular-nums">{s} High</span>
  if (s >= 30) return <span className="px-2 py-0.5 rounded bg-zinc-700/40 text-zinc-200 border border-zinc-600/40 text-[11px] font-medium tabular-nums">{s} Medium</span>
  return <span className="px-2 py-0.5 rounded bg-zinc-800/70 text-zinc-400 border border-zinc-700/40 text-[11px] font-medium tabular-nums">{s} Low</span>
}

export default function App() {
  const [tab, setTab] = useState('overview')
  const [showBanner, setShowBanner] = useState(true)
  const [overview, setOverview] = useState(null)
  const [txns, setTxns] = useState([])
  const [alerts, setAlerts] = useState([])
  const [graph, setGraph] = useState(null)
  const [selectedNode, setSelectedNode] = useState(null)
  const [trail, setTrail] = useState(null)
  const [drift, setDrift] = useState([])
  const [scamDna, setScamDna] = useState(null)
  const [lifecycle, setLifecycle] = useState(null)
  const [agentsData, setAgentsData] = useState(null)
  const [investigations, setInvestigations] = useState([])
  const [scenarios, setScenarios] = useState([])
  const [simState, setSimState] = useState({})
  const [modelMetrics, setModelMetrics] = useState(null)
  const [blockedList, setBlockedList] = useState([])
  const [blockUpi, setBlockUpi] = useState('')
  const [blockReason, setBlockReason] = useState('Unusual spam inflows / suspected mule activity')
  const [wsConnected, setWsConnected] = useState(false)
  const [latestTxn, setLatestTxn] = useState(null)
  const [busy, setBusy] = useState(false)
  const [toast, setToast] = useState(null)
  const [noteText, setNoteText] = useState({})
  const [range, setRange] = useState('7d')
  const [emergencySession, setEmergencySession] = useState(null)

  const notify = (msg) => {
    setToast(msg)
    setTimeout(() => setToast(null), 4000)
  }

  const refreshAll = useCallback(async () => {
    try {
      const [ov, tx, al, gr, dr, dna, lc, ag, inv, sc, mm, bl, em] = await Promise.all([
        apiGet('/api/intelligence/overview'),
        apiGet('/api/transactions?limit=80'),
        apiGet('/api/intelligence/alerts'),
        apiGet('/api/intelligence/graph'),
        apiGet('/api/intelligence/drift'),
        apiGet('/api/intelligence/scam-dna'),
        apiGet('/api/intelligence/lifecycle'),
        apiGet('/api/agents/status'),
        apiGet('/api/investigations'),
        apiGet('/api/simulator/scenarios'),
        apiGet('/api/investigations/model-metrics'),
        apiGet('/api/investigations/blocked'),
        apiGet('/api/emergency/status'),
      ])
      setEmergencySession(em.active ? em.session : null)
      setBlockedList(bl.blocked || [])
      setOverview(ov)
      setTxns(tx.transactions || [])
      setAlerts(al.alerts || [])
      setGraph(gr)
      setDrift(dr.merchants || [])
      setScamDna(dna)
      setLifecycle(lc)
      setAgentsData(ag)
      setInvestigations(inv.investigations || [])
      setScenarios(sc.scenarios || [])
      setSimState(sc.state || {})
      setModelMetrics(mm)
    } catch (err) {
      notify(`Backend unavailable: ${err.message}`)
    }
  }, [])

  useEffect(() => { refreshAll() }, [refreshAll])

  useEffect(() => {
    let ws
    try {
      ws = new WebSocket(WS_URL)
      ws.onopen = () => setWsConnected(true)
      ws.onclose = () => setWsConnected(false)
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data)
          if (msg.event === 'transaction' && msg.data) {
            setTxns((prev) => [msg.data, ...prev.slice(0, 99)])
            setLatestTxn(msg.data)
          } else if (['simulator_update', 'agent_investigation_complete', 'fraud_alert', 'conversation_analysis', 'voice_analysis', 'agreement_analysis', 'emergency_protection'].includes(msg.event)) {
            refreshAll()
          }
        } catch {}
      }
    } catch {}
    return () => ws && ws.close()
  }, [refreshAll])

  const loadTrail = async (entityId) => {
    try {
      const data = await apiGet(`/api/intelligence/money-trail/${encodeURIComponent(entityId)}`)
      setTrail(data)
    } catch (err) {
      notify(err.message)
    }
  }

  const runDemo = async () => {
    setBusy(true)
    try {
      const res = await apiPost('/api/simulator/demo')
      notify(`Demo complete: ${res.events_generated} events · Investigation ${res.investigation.investigation_id} (${res.investigation.risk_score}/100)`)
      await refreshAll()
      await loadTrail('sharma.mart@kavach')
    } catch (err) {
      notify(err.message)
    } finally {
      setBusy(false)
    }
  }

  const runScenario = async (id) => {
    setBusy(true)
    try {
      const res = await apiPost(`/api/simulator/${id}/start`)
      notify(`Scenario '${id}' completed (${res.events_generated} events, score ${res.investigation.risk_score}/100)`)
      await refreshAll()
    } catch (err) {
      notify(err.message)
    } finally {
      setBusy(false)
    }
  }

  const resetSim = async () => {
    setBusy(true)
    try {
      await apiPost('/api/simulator/reset')
      setTrail(null)
      notify('Reset to clean synthetic baseline.')
      await refreshAll()
    } catch (err) {
      notify(err.message)
    } finally {
      setBusy(false)
    }
  }

  const runAgentsOn = async (entityId) => {
    setBusy(true)
    try {
      const inv = await apiPost(`/api/agents/investigate/${encodeURIComponent(entityId)}`)
      notify(`9-Agent pipeline finished (${inv.risk_score}/100 ${inv.risk_category})`)
      await refreshAll()
    } catch (err) {
      notify(err.message)
    } finally {
      setBusy(false)
    }
  }

  const submitFeedback = async (alertId, label) => {
    try {
      await apiPost('/api/investigations/feedback', {
        alert_id: alertId,
        label,
        evidence_notes: `Reviewed in KAVACH Dashboard as ${label}.`,
      })
      notify(`Feedback saved: ${label}`)
      await refreshAll()
    } catch (err) {
      notify(err.message)
    }
  }

  const blockAccount = async (upiId, reason) => {
    const target = (upiId || blockUpi).trim()
    if (!target) return
    try {
      await apiPost('/api/investigations/block', { upi_id: target, reason: reason || blockReason })
      notify(`Blocked ${target} — UPI payments to this account are now stopped.`)
      setBlockUpi('')
      await refreshAll()
    } catch (err) {
      notify(err.message)
    }
  }

  const unblockAccount = async (upiId) => {
    try {
      await apiPost('/api/investigations/unblock', { upi_id: upiId })
      notify(`Unblocked ${upiId}.`)
      await refreshAll()
    } catch (err) {
      notify(err.message)
    }
  }

  const addInvestigationNote = async (invId, status) => {
    try {
      await apiPatch(`/api/investigations/${invId}`, {
        status,
        note: noteText[invId] || undefined,
      })
      setNoteText((prev) => ({ ...prev, [invId]: '' }))
      notify(`Investigation ${invId} updated.`)
      await refreshAll()
    } catch (err) {
      notify(err.message)
    }
  }

  const m = overview?.metrics || {}
  const activeNav = NAV_ITEMS.find((n) => n.id === tab) || NAV_ITEMS[0]

  // Derive Throughput series from real transactions
  const throughputData = useMemo(() => {
    const ordered = [...txns].reverse().slice(-14)
    if (!ordered.length) {
      return [
        { slot: '00:00', risk: 12, volume: 8 },
        { slot: '06:00', risk: 14, volume: 11 },
        { slot: '12:00', risk: 18, volume: 15 },
      ]
    }
    return ordered.map((t, i) => ({
      slot: t.txn_id ? t.txn_id.slice(-4) : `T${i}`,
      risk: Number(t.risk_score || 0),
      volume: Math.round(Number(t.amount || 0) / 500),
      baseline: 22,
    }))
  }, [txns])

  // Top entities list for the right side of the main panel
  const topEntities = useMemo(() => {
    const list = graph?.metrics?.high_centrality_entities || []
    return list.slice(0, 5)
  }, [graph])

  const peakRisk = useMemo(() => {
    if (alerts.length) return Math.max(...alerts.map((a) => Number(a.risk_score || 0)))
    if (txns.length) return Math.max(...txns.map((t) => Number(t.risk_score || 0)))
    return 12
  }, [alerts, txns])

  const scanCoverage = useMemo(() => {
    const total = Number(m.total_transactions || 0)
    if (!total) return 67
    return Math.min(100, Math.round(((total - Number(m.open_alerts || 0)) / total) * 100))
  }, [m])

  const catBreakdown = useMemo(() => {
    const cats = overview?.volume_by_category || []
    const total = cats.reduce((s, c) => s + Number(c.volume || 0), 0) || 1
    return cats.slice(0, 3).map((c) => ({
      name: c.category.replace(/_/g, ' '),
      pct: Math.max(12, Math.round((Number(c.volume || 0) / total) * 100)),
      vol: c.volume,
    }))
  }, [overview])

  return (
    <div className="min-h-screen bg-[#0d0d0f] text-zinc-100 flex flex-col">
      {/* Signature Crimson Top Announcement Banner */}
      {showBanner && (
        <div className="h-9 bg-gradient-to-r from-[#7f1d1d] via-[#991b1b] to-[#7f1d1d] px-4 flex items-center justify-between text-[12px] text-zinc-100 border-b border-red-900/50">
          <div className="w-4" />
          <div className="flex items-center gap-2 truncate">
            <span className="font-medium">KAVACH Simulation Active.</span>
            <span className="text-red-100/90 hidden sm:inline">Synthetic identities, transactions, loans & crypto destinations only.</span>
            <button onClick={runDemo} disabled={busy} className="underline underline-offset-2 font-semibold hover:text-white ml-1">
              Run Full Demo →
            </button>
          </div>
          <button onClick={() => setShowBanner(false)} className="text-red-200 hover:text-white">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Main Shell */}
      <div className="flex flex-1 min-h-0">
        {/* Far-left Icon Rail */}
        <aside className="w-12 bg-[#0f0f11] border-r border-[#222226] hidden sm:flex flex-col items-center py-3 justify-between">
          <div className="flex flex-col items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-red-600 to-rose-900 flex items-center justify-center mb-2">
              <Shield className="w-4 h-4 text-white" />
            </div>
            {[
              { id: 'overview', icon: LayoutGrid },
              { id: 'live', icon: BarChart3 },
              { id: 'graph', icon: Network },
              { id: 'intelligence', icon: Lock },
              { id: 'agents', icon: Sparkles },
              { id: 'investigations', icon: ShieldCheck },
              { id: 'detector', icon: MessageSquareWarning },
              { id: 'voice', icon: Mic },
              { id: 'agreement', icon: FileCheck2 },
              { id: 'emergency', icon: ShieldAlert },
            ].map(({ id, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setTab(id)}
                className={`w-8 h-8 rounded-lg flex items-center justify-center transition ${
                  tab === id ? 'bg-zinc-800 text-white' : 'text-zinc-500 hover:text-zinc-200'
                }`}
              >
                <Icon className="w-4 h-4" />
              </button>
            ))}
          </div>
          <span className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-emerald-400' : 'bg-zinc-600'}`} title={wsConnected ? 'WebSocket Connected' : 'Disconnected'} />
        </aside>

        {/* Secondary Sidebar Navigation */}
        <aside className="w-56 bg-[#111113] border-r border-[#222226] hidden lg:flex flex-col p-4">
          <div className="flex items-center justify-between mb-6">
            <span className="text-[14px] font-semibold tracking-tight text-zinc-100">Dashboard</span>
            <span className="w-5 h-5 rounded-full bg-zinc-800/80 border border-zinc-700/60 flex items-center justify-center text-[10px] text-zinc-400">‹</span>
          </div>

          <div className="space-y-5 text-[13px]">
            <div>
              <div className="flex items-center justify-between text-zinc-200 font-medium px-2 py-1.5 mb-1">
                <span className="flex items-center gap-2"><Shield className="w-3.5 h-3.5 text-zinc-400" /> Security</span>
                <ChevronDown className="w-3.5 h-3.5 text-zinc-500" />
              </div>
              <div className="pl-6 space-y-0.5">
                {NAV_ITEMS.filter((n) => n.group === 'Security').map(({ id, label }) => (
                  <button
                    key={id}
                    onClick={() => setTab(id)}
                    className={`w-full text-left px-2.5 py-1.5 rounded-md transition ${
                      tab === id
                        ? 'text-white bg-zinc-800/70 font-medium'
                        : 'text-zinc-500 hover:text-zinc-200'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between text-zinc-400 font-medium px-2 py-1.5 mb-1">
                <span className="flex items-center gap-2"><Activity className="w-3.5 h-3.5 text-zinc-500" /> Operations</span>
                <ChevronDown className="w-3.5 h-3.5 text-zinc-500" />
              </div>
              <div className="pl-6 space-y-0.5">
                {NAV_ITEMS.filter((n) => n.group === 'Operations').map(({ id, label }) => (
                  <button
                    key={id}
                    onClick={() => setTab(id)}
                    className={`w-full text-left px-2.5 py-1.5 rounded-md transition ${
                      tab === id
                        ? 'text-white bg-zinc-800/70 font-medium'
                        : 'text-zinc-500 hover:text-zinc-200'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-auto pt-4 border-t border-[#222226] text-[11px] text-zinc-500 space-y-1">
            <div className="flex items-center justify-between">
              <span>Store Mode</span>
              <span className="text-zinc-300">{overview?.db_mode === 'mongodb' ? 'MongoDB' : 'Local'}</span>
            </div>
            <div className="flex items-center justify-between">
              <span>Live Stream</span>
              <span className={wsConnected ? 'text-emerald-400' : 'text-zinc-500'}>{wsConnected ? 'Connected' : 'Offline'}</span>
            </div>
          </div>
        </aside>

        {/* Main Content Workspace */}
        <div className="flex-1 flex flex-col min-w-0 bg-[#101012]">
          {/* Breadcrumb Topbar */}
          <div className="h-11 px-6 border-b border-[#222226] flex items-center justify-between text-[12px]">
            <div className="flex items-center gap-2 text-zinc-500">
              <span>Dashboard</span>
              <ChevronRight className="w-3.5 h-3.5" />
              <span>{activeNav.group}</span>
              <ChevronRight className="w-3.5 h-3.5" />
              <span className="text-zinc-200 font-medium">{activeNav.label}</span>
            </div>
            <div className="flex items-center gap-2">
              {emergencySession && (
                <button
                  onClick={() => setTab('emergency')}
                  className="px-3 py-1 rounded-md bg-red-600/20 border border-red-600/50 text-red-300 text-[11px] font-semibold flex items-center gap-1.5"
                >
                  <ShieldAlert className="w-3 h-3" /> PROTECTION ACTIVE
                </button>
              )}
              <button
                onClick={runDemo}
                disabled={busy}
                className="px-3 py-1 rounded-md bg-red-600/90 hover:bg-red-500 disabled:opacity-50 text-white text-[11.5px] font-medium flex items-center gap-1.5 transition"
              >
                <Play className="w-3 h-3" /> Run Demo
              </button>
              <button
                onClick={resetSim}
                disabled={busy}
                className="px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-[11.5px] flex items-center gap-1"
              >
                <RotateCcw className="w-3 h-3" /> Reset
              </button>
            </div>
          </div>

          {/* Mobile Tab Strip */}
          <div className="flex lg:hidden gap-1 overflow-x-auto px-4 py-2 border-b border-[#222226]">
            {NAV_ITEMS.map(({ id, label }) => (
              <button
                key={id}
                onClick={() => setTab(id)}
                className={`px-3 py-1 rounded-md text-xs whitespace-nowrap ${
                  tab === id ? 'bg-zinc-800 text-white' : 'text-zinc-500'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {/* Page Title Header */}
          <div className="px-6 pt-5 pb-3 flex items-center justify-between">
            <h1 className="text-[20px] font-semibold tracking-tight text-zinc-100">
              {tab === 'overview' ? 'Security Overview' : activeNav.label}
            </h1>
            <div className="flex items-center gap-2">
              <button onClick={refreshAll} className="w-8 h-8 rounded-lg bg-[#161618] border border-[#242428] flex items-center justify-center text-zinc-400 hover:text-white" title="Refresh">
                <RefreshCw className="w-3.5 h-3.5" />
              </button>
              <button onClick={() => setTab('investigations')} className="w-8 h-8 rounded-lg bg-[#161618] border border-[#242428] flex items-center justify-center text-zinc-400 hover:text-white" title="Alerts">
                <Bell className="w-3.5 h-3.5" />
              </button>
              <button onClick={() => setTab('simulator')} className="w-8 h-8 rounded-lg bg-[#161618] border border-[#242428] flex items-center justify-center text-zinc-400 hover:text-white" title="Simulator">
                <Settings className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {toast && (
            <div className="mx-6 mb-3 px-4 py-2 rounded-lg bg-zinc-900 border border-red-800/50 text-zinc-200 text-xs">
              {toast}
            </div>
          )}

          {/* Content Area */}
          <main className="flex-1 px-6 pb-8 space-y-4 overflow-y-auto">
            {tab === 'overview' && (
              <>
                {/* Main Top Panel (Matches Reference Gateway Activity Panel) */}
                <div className="rounded-xl bg-[#161618] border border-[#242428] p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                    <div>
                      <h2 className="text-[14px] font-medium text-zinc-200">Fraud Network Activity</h2>
                      <p className="text-[11.5px] text-zinc-500 mt-0.5">
                        {m.total_transactions ?? 0} transactions · ₹{Math.round(m.total_volume || 0).toLocaleString()} volume · {m.suspicious_transactions ?? 0} flagged
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <div className="flex rounded-lg bg-[#101012] border border-[#242428] p-0.5 text-[11.5px]">
                        <button
                          onClick={() => setRange('7d')}
                          className={`px-3 py-1 rounded-md transition ${range === '7d' ? 'bg-zinc-800 text-white' : 'text-zinc-500'}`}
                        >
                          Last 7 days
                        </button>
                        <button
                          onClick={() => setRange('30d')}
                          className={`px-3 py-1 rounded-md transition ${range === '30d' ? 'bg-zinc-800 text-white' : 'text-zinc-500'}`}
                        >
                          Last 30 days
                        </button>
                      </div>
                      <div className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#101012] border border-[#242428] text-[11.5px] text-zinc-400">
                        {graph?.metrics?.total_nodes || 0} Nodes · {graph?.metrics?.total_edges || 0} Edges
                      </div>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 xl:grid-cols-4 gap-5 items-stretch">
                    <div className="xl:col-span-3">
                      <FraudGraph
                        graphData={graph}
                        height="350px"
                        latestTxn={latestTxn}
                        onSelectNode={(n) => {
                          setSelectedNode(n)
                          loadTrail(n.id)
                          setTab('graph')
                        }}
                      />
                    </div>

                    {/* Right Entities Table */}
                    <div className="flex flex-col justify-between">
                      <div>
                        <div className="flex items-center justify-between text-[11.5px] text-zinc-500 pb-2 border-b border-[#242428]">
                          <span>Top Entities</span>
                          <div className="flex gap-4">
                            <span>Risk</span>
                            <span>Rank</span>
                          </div>
                        </div>
                        <div className="divide-y divide-[#222226]/70">
                          {topEntities.length === 0 ? (
                            <p className="text-xs text-zinc-500 py-8 text-center">Click Run Demo to populate high-risk entities.</p>
                          ) : (
                            topEntities.map((e) => (
                              <div
                                key={e.entity_id}
                                onClick={() => { loadTrail(e.entity_id); setTab('graph') }}
                                className="py-2.5 flex items-center justify-between text-[12px] hover:bg-zinc-800/30 px-1 rounded cursor-pointer"
                              >
                                <span className="truncate text-zinc-200 pr-2">{e.entity_id.replace('@kavach', '')}</span>
                                <div className="flex items-center gap-4 tabular-nums shrink-0">
                                  <span className={e.risk_score >= 60 ? 'text-red-400 font-semibold' : 'text-zinc-300'}>{e.risk_score}%</span>
                                  <span className="text-zinc-500 w-9 text-right">{(e.pagerank * 100).toFixed(0)}</span>
                                </div>
                              </div>
                            ))
                          )}
                        </div>
                      </div>

                      <div className="mt-4 pt-3 border-t border-[#242428] grid grid-cols-2 gap-2 text-[11px]">
                        <div className="p-2.5 rounded-lg bg-[#101012] border border-[#222226]">
                          <div className="text-zinc-500">Active Alerts</div>
                          <div className="text-lg font-semibold text-red-400 tabular-nums">{m.open_alerts ?? 0}</div>
                        </div>
                        <div className="p-2.5 rounded-lg bg-[#101012] border border-[#222226]">
                          <div className="text-zinc-500">Investigations</div>
                          <div className="text-lg font-semibold text-white tabular-nums">{m.active_investigations ?? 0}</div>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Gradient Scale Bar (Matches Reference) */}
                  <div className="mt-4 pt-2">
                    <div className="flex justify-between text-[10.5px] text-zinc-500 mb-1.5">
                      <span>High risk exposure</span>
                      <span>Low risk exposure</span>
                    </div>
                    <div className="h-1 w-full rounded-full bg-gradient-to-r from-red-500 via-rose-400/70 to-zinc-700" />
                  </div>
                </div>

                {/* Bottom Grid (Throughput Chart + Gauges + Threats by Category) */}
                <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
                  {/* Left: Multi-line Throughput Chart */}
                  <div className="xl:col-span-7 rounded-xl bg-[#161618] border border-[#242428] p-5 flex flex-col">
                    <div className="flex items-center justify-between mb-4">
                      <h2 className="text-[14px] font-medium text-zinc-200">Risk & Transaction Throughput</h2>
                      <span className="text-zinc-500 text-xs">↗</span>
                    </div>
                    <div className="h-60 flex-1">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={throughputData}>
                          <CartesianGrid stroke="#222226" strokeDasharray="3 3" vertical={false} />
                          <XAxis dataKey="slot" stroke="#71717a" fontSize={10} tickLine={false} axisLine={false} />
                          <YAxis stroke="#71717a" fontSize={10} tickLine={false} axisLine={false} />
                          <Tooltip
                            contentStyle={{ backgroundColor: '#101012', border: '1px solid #27272a', borderRadius: 8, fontSize: 12 }}
                          />
                          <Line type="monotone" dataKey="risk" stroke="#ef4444" strokeWidth={2} dot={false} name="Risk Score" />
                          <Line type="monotone" dataKey="volume" stroke="#e4e4e7" strokeWidth={1.6} dot={false} name="Scaled Volume" />
                          <Line type="monotone" dataKey="baseline" stroke="#52525b" strokeWidth={1.2} strokeDasharray="4 4" dot={false} name="Baseline" />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  {/* Right: 2 Semi-Circular Gauges + Stepped Threats by Category */}
                  <div className="xl:col-span-5 flex flex-col gap-4">
                    <div className="grid grid-cols-2 gap-4">
                      <SemiGauge label="Detection Coverage" value={scanCoverage} />
                      <SemiGauge label="Peak Entity Risk" value={peakRisk} />
                    </div>

                    <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 flex-1 flex flex-col justify-between">
                      <div className="flex items-center justify-between mb-3">
                        <div>
                          <h3 className="text-[13.5px] font-medium text-zinc-200">Threats by Category</h3>
                          <p className="text-[11px] text-zinc-500">{m.open_alerts ?? 0} active alerts · {m.flagged_merchants ?? 0} flagged merchants</p>
                        </div>
                        <span className="text-zinc-500 text-xs">↗</span>
                      </div>

                      <div className="grid grid-cols-3 gap-2 items-end h-28 pt-2">
                        {(catBreakdown.length ? catBreakdown : [
                          { name: 'retail', pct: 32 },
                          { name: 'loan related', pct: 56 },
                          { name: 'mule hop', pct: 88 },
                        ]).map((c, idx) => (
                          <div key={c.name} className="flex flex-col justify-end h-full">
                            <span className="text-[10.5px] text-zinc-400 truncate mb-1.5 capitalize">{c.name}</span>
                            <div
                              className={`w-full rounded-sm border-t-2 ${
                                idx === 2
                                  ? 'bg-gradient-to-b from-red-600/80 to-red-950/60 border-red-400'
                                  : idx === 1
                                  ? 'bg-gradient-to-b from-zinc-700/70 to-zinc-900 border-zinc-400'
                                  : 'bg-zinc-800/70 border-zinc-600'
                              }`}
                              style={{ height: `${Math.max(22, c.pct)}%` }}
                            />
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </>
            )}

            {tab === 'live' && (
              <div className="rounded-xl bg-[#161618] border border-[#242428] p-5">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-sm font-semibold text-zinc-200">Live Transaction Stream</h2>
                  <span className="text-xs text-zinc-500">{txns.length} recent events</span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-[12.5px] text-left">
                    <thead className="text-[11px] uppercase tracking-wider text-zinc-500 border-b border-[#242428]">
                      <tr>
                        <th className="py-2 pr-3">ID</th>
                        <th className="py-2 pr-3">Sender</th>
                        <th className="py-2 pr-3">Receiver</th>
                        <th className="py-2 pr-3">Amount</th>
                        <th className="py-2 pr-3">Channel</th>
                        <th className="py-2 pr-3">Risk</th>
                        <th className="py-2">Detection Reason</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#222226]">
                      {txns.map((t) => (
                        <tr key={t.txn_id} className="hover:bg-zinc-800/30">
                          <td className="py-2.5 pr-3 font-mono text-[11px] text-zinc-500">{t.txn_id}</td>
                          <td className="py-2.5 pr-3 text-zinc-300">{t.sender_upi}</td>
                          <td className="py-2.5 pr-3 text-zinc-100 font-medium">{t.receiver_upi}</td>
                          <td className="py-2.5 pr-3 font-semibold tabular-nums">₹{Number(t.amount).toLocaleString()}</td>
                          <td className="py-2.5 pr-3 text-zinc-400">{t.category}</td>
                          <td className="py-2.5 pr-3"><RiskPill score={t.risk_score} /></td>
                          <td className="py-2.5 text-zinc-400 max-w-xs truncate">{t.detection_reasons?.[0] || t.note}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {tab === 'intelligence' && (
              <div className="space-y-4">
                <div className="rounded-xl bg-[#161618] border border-[#242428] p-5">
                  <div className="flex items-center gap-2 mb-4">
                    <TrendingUp className="w-4 h-4 text-red-400" />
                    <h2 className="text-sm font-semibold">Merchant Behaviour Drift Detection</h2>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    {drift.map((d) => (
                      <div key={d.merchant_id} className="rounded-lg bg-[#101012] border border-[#242428] p-4 space-y-2">
                        <div className="flex items-center justify-between">
                          <div>
                            <div className="text-sm font-medium">{d.merchant_name}</div>
                            <div className="text-[11px] text-zinc-500">{d.upi_id}</div>
                          </div>
                          <RiskPill score={d.drift_score} />
                        </div>
                        <div className="grid grid-cols-2 gap-1.5 text-[11.5px] pt-2 border-t border-[#222226] text-zinc-400">
                          <div>Baseline: ₹{d.baseline.avg_txn_value}</div>
                          <div>Current: ₹{Math.round(d.current.avg_txn_value)}</div>
                          <div>Out/In: {d.current.out_to_in_ratio}</div>
                          <div>Loan In: {d.current.loan_incoming_count}</div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl bg-[#161618] border border-[#242428] p-5">
                  <div className="flex items-center gap-2 mb-4">
                    <Fingerprint className="w-4 h-4 text-red-400" />
                    <h2 className="text-sm font-semibold">Scam DNA Behavioural Fingerprints</h2>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {(scamDna?.analyses || []).map((a) => (
                      <div key={a.fingerprint.entity_id} className="rounded-lg bg-[#101012] border border-[#242428] p-4">
                        <div className="flex items-center justify-between">
                          <div>
                            <div className="font-mono text-[11px] text-zinc-500">{a.fingerprint.fingerprint_id}</div>
                            <div className="text-sm font-medium">{a.fingerprint.entity_id}</div>
                          </div>
                          <span className="text-xs font-semibold text-red-400">{a.top_similarity}% match</span>
                        </div>
                        {a.matches.length > 0 && (
                          <div className="mt-2 p-2.5 rounded bg-red-950/30 border border-red-900/40 text-xs text-red-200">
                            {a.matches[0].pattern_label}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl bg-[#161618] border border-[#242428] p-5">
                  <h2 className="text-sm font-semibold mb-1">Scam Lifecycle Prediction (7 Stages)</h2>
                  <p className="text-xs text-zinc-500 mb-3">
                    Current: <span className="text-white">{lifecycle?.current_stage_name}</span> · Next predicted: <span className="text-red-400">{lifecycle?.predicted_next_stage_name}</span>
                  </p>
                  <div className="grid grid-cols-2 md:grid-cols-7 gap-2">
                    {(lifecycle?.stages || []).map((s) => (
                      <div
                        key={s.stage}
                        className={`p-2.5 rounded-lg border text-[11.5px] ${
                          s.status === 'detected'
                            ? 'bg-red-950/40 border-red-700/60 text-red-100'
                            : s.status === 'predicted'
                            ? 'bg-zinc-900 border-red-500/40 border-dashed text-zinc-300'
                            : 'bg-[#101012] border-[#242428] text-zinc-500'
                        }`}
                      >
                        <div className="font-semibold">S{s.stage}</div>
                        <div className="mt-0.5 leading-tight">{s.name}</div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {tab === 'graph' && (
              <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
                <div className="xl:col-span-2">
                  <FraudGraph
                    graphData={graph}
                    height="520px"
                    latestTxn={latestTxn}
                    onSelectNode={(n) => {
                      setSelectedNode(n)
                      loadTrail(n.id)
                    }}
                  />
                </div>
                <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold">Predictive Money Trail</h3>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {['sharma.mart@kavach', 'shell.layer1@kavach', 'task.rewards@kavach'].map((id) => (
                      <button key={id} onClick={() => loadTrail(id)} className="px-2.5 py-1 rounded bg-[#101012] border border-[#242428] hover:border-zinc-500 text-[11px]">
                        {id.replace('@kavach', '')}
                      </button>
                    ))}
                  </div>
                  {selectedNode && (
                    <div className="p-3 rounded-lg bg-[#101012] border border-[#242428] text-xs space-y-1">
                      <div className="font-semibold">{selectedNode.label}</div>
                      <div className="text-zinc-500">{selectedNode.id}</div>
                      <RiskPill score={selectedNode.risk_score} />
                    </div>
                  )}
                  {trail && (
                    <div className="space-y-3 text-xs max-h-96 overflow-y-auto">
                      <div>
                        <div className="text-zinc-300 font-semibold mb-1">Observed ({trail.observed_paths.length})</div>
                        {trail.observed_paths.map((p, i) => (
                          <div key={i} className="py-1 border-b border-[#222226] flex justify-between">
                            <span className="truncate text-zinc-400">{p.source} → {p.target}</span>
                            <span className="tabular-nums text-zinc-200">₹{Math.round(p.amount).toLocaleString()}</span>
                          </div>
                        ))}
                      </div>
                      <div>
                        <div className="text-rose-400 font-semibold mb-1">Inferred ({trail.inferred_links.length})</div>
                        {trail.inferred_links.map((p, i) => (
                          <div key={i} className="py-1 text-zinc-400">{p.source} ⇢ {p.target}</div>
                        ))}
                      </div>
                      <div>
                        <div className="text-red-400 font-semibold mb-1">Predicted ({trail.predicted_paths.length})</div>
                        {trail.predicted_paths.map((p, i) => (
                          <div key={i} className="p-2.5 rounded bg-red-950/30 border border-red-800/40 border-dashed">
                            <div>{p.source} ⇢ {p.predicted_target} ({Math.round(p.probability * 100)}%)</div>
                            <div className="text-[11px] text-zinc-400 mt-0.5">{p.rationale}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {tab === 'agents' && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs text-zinc-500">Orchestrator: <span className="font-mono text-zinc-300">{agentsData?.orchestrator}</span> · Total runs: {agentsData?.total_investigations || 0}</p>
                  <button
                    onClick={() => runAgentsOn('sharma.mart@kavach')}
                    disabled={busy}
                    className="px-3.5 py-1.5 rounded-lg bg-red-600 hover:bg-red-500 text-white text-xs font-medium"
                  >
                    Run 9-Agent Pipeline
                  </button>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {(agentsData?.agents || []).map((a) => (
                    <div key={a.agent_id} className="rounded-xl bg-[#161618] border border-[#242428] p-4 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-[13px] font-medium">{a.name}</span>
                        <span className={`text-[10px] uppercase px-2 py-0.5 rounded ${a.status === 'completed' ? 'bg-red-600/20 text-red-300' : 'bg-zinc-800 text-zinc-500'}`}>
                          {a.status}
                        </span>
                      </div>
                      <div className="text-[11px] text-zinc-500">{a.role}</div>
                      {a.latest_score !== null && a.latest_score !== undefined && <RiskPill score={a.latest_score} />}
                      <p className="text-xs text-zinc-400">{a.latest_summary}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {tab === 'investigations' && (
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                <div className="lg:col-span-2 space-y-4">
                  {investigations.length === 0 && (
                    <div className="rounded-xl bg-[#161618] border border-[#242428] p-8 text-center text-xs text-zinc-500">
                      No investigations yet. Click Run Demo to generate one.
                    </div>
                  )}
                  {investigations.map((inv) => (
                    <div key={inv.investigation_id} className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
                      <div className="flex items-center justify-between">
                        <div>
                          <span className="font-mono text-[11px] text-zinc-500">{inv.investigation_id}</span>
                          <h3 className="text-sm font-semibold">{inv.title}</h3>
                        </div>
                        <RiskPill score={inv.risk_score} />
                      </div>
                      <pre className="text-[11.5px] text-zinc-300 whitespace-pre-wrap font-sans bg-[#101012] p-3 rounded-lg border border-[#222226] max-h-48 overflow-y-auto">
                        {inv.report_markdown}
                      </pre>
                      <div className="flex flex-wrap gap-2">
                        <input
                          value={noteText[inv.investigation_id] || ''}
                          onChange={(e) => setNoteText((p) => ({ ...p, [inv.investigation_id]: e.target.value }))}
                          placeholder="Add investigator note..."
                          className="flex-1 min-w-[180px] px-3 py-1.5 rounded-lg bg-[#101012] border border-[#27272a] text-xs outline-none"
                        />
                        <button onClick={() => addInvestigationNote(inv.investigation_id, 'confirmed')} className="px-2.5 py-1.5 rounded-md bg-red-600/20 text-red-300 border border-red-700/40 text-xs">Confirm</button>
                        <button onClick={() => addInvestigationNote(inv.investigation_id, 'suspected')} className="px-2.5 py-1.5 rounded-md bg-zinc-800 text-zinc-200 text-xs">Suspected</button>
                        <button onClick={() => addInvestigationNote(inv.investigation_id, 'false_positive')} className="px-2.5 py-1.5 rounded-md bg-zinc-800 text-zinc-400 text-xs">False Positive</button>
                      </div>
                    </div>
                  ))}
                </div>

                <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3 h-fit">
                  <h2 className="text-sm font-semibold">Feedback Queue</h2>
                  {alerts.slice(0, 6).map((a) => (
                    <div key={a.alert_id} className="p-3 rounded-lg bg-[#101012] border border-[#222226] space-y-2">
                      <div className="flex justify-between items-center text-xs">
                        <span className="font-medium">{a.entity_id}</span>
                        <RiskPill score={a.risk_score} />
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        <button onClick={() => blockAccount(a.entity_id, 'Blocked from fraud alert queue')} className="px-2 py-1 rounded bg-red-600 hover:bg-red-500 text-white text-[11px] font-medium">Block</button>
                        <button onClick={() => submitFeedback(a.alert_id, 'confirmed_suspicious')} className="px-2 py-1 rounded bg-red-600/20 text-red-300 text-[11px]">Confirmed</button>
                        <button onClick={() => submitFeedback(a.alert_id, 'suspected')} className="px-2 py-1 rounded bg-zinc-800 text-zinc-200 text-[11px]">Suspected</button>
                        <button onClick={() => submitFeedback(a.alert_id, 'false_positive')} className="px-2 py-1 rounded bg-zinc-800 text-zinc-400 text-[11px]">False Pos</button>
                      </div>
                    </div>
                  ))}
                  {modelMetrics && (
                    <div className="pt-3 border-t border-[#222226] text-[11.5px] text-zinc-400 space-y-1">
                      <div>Model: <span className="text-zinc-200 font-mono">{modelMetrics.model_version}</span></div>
                      <div>Reviews: <span className="text-zinc-200">{modelMetrics.total_feedback}</span></div>
                      <div>Precision: <span className="text-zinc-200">{modelMetrics.reviewed_precision ?? 'N/A'}</span></div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {tab === 'blocks' && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-4">
                  <div>
                    <h2 className="text-sm font-semibold text-zinc-100">Manual Account Block Control</h2>
                    <p className="text-xs text-zinc-500 mt-0.5">
                      Immediately stop UPI payments to any account receiving spam or suspected mule inflows.
                    </p>
                  </div>
                  <div className="space-y-3 text-xs">
                    <label className="block">
                      <span className="text-zinc-400">UPI ID to Block</span>
                      <input
                        value={blockUpi}
                        onChange={(e) => setBlockUpi(e.target.value)}
                        placeholder="e.g. sharma.mart@kavach"
                        className="mt-1 w-full px-3 py-2 rounded-lg bg-[#101012] border border-[#27272a] text-zinc-100 outline-none focus:border-red-500"
                      />
                    </label>
                    <label className="block">
                      <span className="text-zinc-400">Block Reason</span>
                      <input
                        value={blockReason}
                        onChange={(e) => setBlockReason(e.target.value)}
                        className="mt-1 w-full px-3 py-2 rounded-lg bg-[#101012] border border-[#27272a] text-zinc-100 outline-none focus:border-red-500"
                      />
                    </label>
                    <button
                      onClick={() => blockAccount()}
                      className="w-full py-2.5 rounded-lg bg-red-600 hover:bg-red-500 text-white font-semibold flex items-center justify-center gap-1.5"
                    >
                      <Lock className="w-3.5 h-3.5" /> Block Account Immediately
                    </button>
                  </div>
                  <div className="pt-2 border-t border-[#222226] text-[11px] text-zinc-500">
                    When blocked, users trying to pay this account in KAVACH Pay will see a plain-language Cyber Cell (1930) warning with no payment option.
                  </div>
                </div>

                <div className="rounded-xl bg-[#161618] border border-[#242428] p-5 space-y-3">
                  <h2 className="text-sm font-semibold text-zinc-100">Blocked Accounts ({blockedList.length})</h2>
                  {blockedList.length === 0 ? (
                    <div className="py-10 text-center text-xs text-zinc-500">No accounts are currently blocked.</div>
                  ) : (
                    <div className="space-y-2.5">
                      {blockedList.map((b) => (
                        <div key={b.upi_id} className="p-3 rounded-lg bg-[#101012] border border-red-900/40 flex items-center justify-between gap-3">
                          <div>
                            <div className="text-xs font-semibold text-red-400 font-mono">{b.upi_id}</div>
                            <div className="text-[11px] text-zinc-400 mt-0.5">{b.blocked_reason || 'Blocked by admin'}</div>
                          </div>
                          <button
                            onClick={() => unblockAccount(b.upi_id)}
                            className="px-2.5 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-[11px]"
                          >
                            Unblock
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {tab === 'detector' && (
              <ConversationDetectorView onProtectionActivated={() => { notify('Emergency Protection Mode activated.'); refreshAll() }} />
            )}

            {tab === 'voice' && (
              <VoiceDetectorView onProtectionActivated={() => { notify('Emergency Protection Mode activated.'); refreshAll() }} />
            )}

            {tab === 'agreement' && (
              <AgreementAnalyzerView onAnalysis={() => notify('Agreement analysed and saved.')} />
            )}

            {tab === 'emergency' && (
              <EmergencyProtectionView onStatusChange={(session) => setEmergencySession(session)} />
            )}

            {tab === 'simulator' && (
              <div className="space-y-4">
                <div className="rounded-xl bg-[#161618] border border-[#242428] p-4 flex flex-wrap items-center justify-between gap-3">
                  <div className="text-xs text-zinc-400">
                    State: <span className="text-white uppercase font-semibold">{simState.status || 'idle'}</span> · Events: {simState.events_generated || 0}
                  </div>
                  <div className="flex gap-2">
                    <button onClick={() => apiPost('/api/simulator/pause').then(refreshAll)} className="px-3 py-1.5 rounded-md bg-zinc-800 text-xs flex items-center gap-1"><Pause className="w-3 h-3" /> Pause</button>
                    <button onClick={() => apiPost('/api/simulator/replay').then(() => { notify('Replayed.'); refreshAll() })} className="px-3 py-1.5 rounded-md bg-zinc-800 text-xs flex items-center gap-1"><RefreshCw className="w-3 h-3" /> Replay</button>
                    <button onClick={resetSim} className="px-3 py-1.5 rounded-md bg-red-950/50 border border-red-800/50 text-red-300 text-xs flex items-center gap-1"><RotateCcw className="w-3 h-3" /> Reset</button>
                  </div>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {scenarios.map((sc) => (
                    <div key={sc.scenario_id} className="rounded-xl bg-[#161618] border border-[#242428] p-5 flex flex-col justify-between gap-4">
                      <div>
                        <div className="text-[11px] font-mono text-red-400">{sc.risk_focus}</div>
                        <h3 className="text-sm font-semibold mt-1.5">{sc.name}</h3>
                        <p className="text-xs text-zinc-400 mt-1">{sc.description}</p>
                        <div className="text-[11px] text-zinc-500 mt-2">Target: <span className="font-mono text-zinc-300">{sc.target_entity}</span></div>
                      </div>
                      <button
                        onClick={() => runScenario(sc.scenario_id)}
                        disabled={busy}
                        className="w-full py-2 rounded-lg bg-zinc-800 hover:bg-red-600/90 text-zinc-100 text-xs font-medium flex items-center justify-center gap-1.5 transition"
                      >
                        <Play className="w-3 h-3" /> Start Scenario
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </main>
        </div>
      </div>
    </div>
  )
}
