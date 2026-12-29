import React, { useEffect, useMemo, useState } from 'react'
import {
  ShieldCheck, ScanSearch, AlertTriangle, CheckCircle2,
  ArrowRight, BadgeCheck, Lock, LogOut, ChevronRight, RefreshCw
} from 'lucide-react'
import { apiGet, apiPost } from './api'
import { AgreementAnalyzerView, XrayReportView } from './components/SafetyReports'

const PERMS = [
  'READ_CONTACTS', 'READ_SMS', 'READ_CALL_LOG',
  'ACCESS_FINE_LOCATION', 'READ_EXTERNAL_STORAGE', 'CAMERA_KYC', 'NOTIFICATIONS',
]

const TENURES = [30, 90, 180, 365]

const DEMO_PHONES = {
  '9876543210': { email: 'rohan@kavach.sim', name: 'Rohan Sharma' },
  '9876500002': { email: 'ananya@kavach.sim', name: 'Ananya Verma' },
}

function formatINR(num) {
  return '₹' + Math.round(Number(num || 0)).toLocaleString('en-IN')
}

function tenureInterestRate(baseApr, days, isRegulated = false) {
  if (isRegulated) {
    // Legit NBFC keeps rates fair and predictable (around 12% p.a.)
    if (days >= 360) return 12.5
    if (days >= 180) return 12.0
    if (days >= 90) return 11.5
    return 11.0
  }
  // Longer repayment tenure carries a higher annualized interest rate
  if (days >= 360) return Number((baseApr + 5.0).toFixed(1))
  if (days >= 180) return Number((baseApr + 3.0).toFixed(1))
  if (days >= 90) return Number((baseApr + 1.5).toFixed(1))
  return Number(baseApr.toFixed(1))
}

function estimateEffectiveApr(amount, disbursed, fee, statedApr, days) {
  if (disbursed <= 0 || days <= 0) return statedApr
  const upfrontGap = Math.max(0, amount - disbursed)
  const interest = (statedApr / 100) * amount * (days / 365)
  const totalCost = Math.max(upfrontGap, fee) + interest
  return Number((((totalCost / disbursed) * (365 / days)) * 100).toFixed(1))
}

export default function App() {
  // Auth (Phone + Simulated OTP, persisted in localStorage)
  const [session, setSession] = useState(() => {
    try {
      const saved = localStorage.getItem('trulyloan_session')
      return saved ? JSON.parse(saved) : null
    } catch {
      return null
    }
  })
  const [phone, setPhone] = useState('9876543210')
  const [otpStep, setOtpStep] = useState(false)
  const [otp, setOtp] = useState('123456')
  const [authError, setAuthError] = useState(null)
  const [authBusy, setAuthBusy] = useState(false)

  // App state
  const [tab, setTab] = useState('apply')
  const [lenders, setLenders] = useState([])
  const [borrowers, setBorrowers] = useState([])
  const [loans, setLoans] = useState([])
  const [xrayResult, setXrayResult] = useState(null)
  const [toast, setToast] = useState(null)
  const [busy, setBusy] = useState(false)
  const [repayModal, setRepayModal] = useState(null)
  const [successModal, setSuccessModal] = useState(null)
  const [copiedUpi, setCopiedUpi] = useState(false)

  // Loan configurator state
  const [selectedBorrower, setSelectedBorrower] = useState('BRW-001')
  const [selectedLender, setSelectedLender] = useState('LND-001')
  const [loanAmount, setLoanAmount] = useState(50000)
  const [tenureDays, setTenureDays] = useState(180)
  const [purpose, setPurpose] = useState('Personal')
  const [payoutMode, setPayoutMode] = useState('upi')
  const [payoutUpi, setPayoutUpi] = useState('rohan@kavach')
  const [bankAccount, setBankAccount] = useState('')
  const [bankIfsc, setBankIfsc] = useState('')

  // X-Ray state
  const [xrayForm, setXrayForm] = useState({
    app_name: 'QuickCash Rapid (Unverified)',
    regulated_entity: false,
    privacy_policy_present: false,
    kfs_disclosed: false,
    repayment_terms_clear: false,
    advertised_apr: 24,
    advertised_amount: 40000,
    disbursed_amount: 28000,
    processing_fee: 12000,
    tenure_days: 30,
    disclosed_permissions: ['READ_CONTACTS', 'READ_SMS', 'READ_CALL_LOG', 'ACCESS_FINE_LOCATION'],
  })

  const notify = (msg, type = 'info') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 4000)
  }

  const refresh = async () => {
    try {
      const [ln, br, l] = await Promise.all([
        apiGet('/api/lending/lenders'),
        apiGet('/api/lending/borrowers'),
        apiGet('/api/lending/loans'),
      ])
      const appLenders = (ln.lenders || []).filter((x) => !x.regulated_entity)
      const allBorrowers = br.borrowers || []
      const myBorrower =
        allBorrowers.find((b) => b.email === session?.user?.email || b.user_id === session?.user?.user_id) ||
        allBorrowers[0]
      setLenders(appLenders)
      setBorrowers(allBorrowers)
      if (myBorrower) {
        setSelectedBorrower(myBorrower.borrower_id)
      }
      setLoans(
        (l.loans || []).filter(
          (x) =>
            appLenders.some((a) => a.lender_id === x.lender_id) &&
            (!myBorrower || x.borrower_id === myBorrower.borrower_id)
        )
      )
      if (appLenders.length && !appLenders.find((x) => x.lender_id === selectedLender)) {
        setSelectedLender(appLenders[0].lender_id)
      }
    } catch (err) {
      notify(`Backend unavailable: ${err.message}`, 'error')
    }
  }

  useEffect(() => {
    if (session) refresh()
  }, [session])

  // Auto-sync repayment in real time when the user pays from KAVACH Pay
  useEffect(() => {
    if (!repayModal) return
    const openedAt = Date.now()
    const interval = setInterval(async () => {
      try {
        const res = await apiGet(`/api/transactions?upi_id=${encodeURIComponent(repayModal.upi_id)}&limit=10`)
        const list = res.transactions || []
        const match = list.find(
          (t) =>
            t.receiver_upi === repayModal.upi_id &&
            t.status === 'completed' &&
            new Date(t.timestamp).getTime() >= openedAt - 5000
        )
        if (match) {
          clearInterval(interval)
          const { loan_id } = repayModal
          setRepayModal(null)
          await loanAction(loan_id, 'repay', { amount: Number(match.amount), destination_upi: repayModal.upi_id })
          setSuccessModal({
            loan_id,
            disbursed: match.amount,
            sanctioned: match.amount,
            destination: `${repayModal.lender_name} (Received via KAVACH Pay)`,
          })
        }
      } catch {}
    }, 2500)
    return () => clearInterval(interval)
  }, [repayModal])

  const cleanPhone = phone.replace(/\D/g, '').slice(0, 10)

  const handleSendOtp = (e) => {
    e?.preventDefault()
    if (cleanPhone.length < 10) {
      setAuthError('Enter a valid 10-digit mobile number.')
      return
    }
    setAuthError(null)
    setOtp('123456')
    setOtpStep(true)
  }

  const handleVerifyOtp = async (e) => {
    e?.preventDefault()
    if (otp.trim() !== '123456') {
      setAuthError('Invalid code. Use simulated OTP 123456.')
      return
    }
    setAuthBusy(true)
    setAuthError(null)
    try {
      const mapped = DEMO_PHONES[cleanPhone]
      const email = mapped?.email || `user.${cleanPhone}@kavach.sim`
      let data
      try {
        data = await apiPost('/api/auth/login', { email, password: 'kavach123' })
      } catch {
        data = await apiPost('/api/auth/register', {
          name: `Borrower ${cleanPhone.slice(-4)}`,
          email,
          password: 'kavach123',
          role: 'user',
          upi_handle: `l${cleanPhone.slice(-6)}@kavach`,
        })
      }
      const nextSession = {
        phone: `+91 ${cleanPhone}`,
        user: data.user,
        wallet: data.wallet,
        token: data.access_token,
      }
      setSession(nextSession)
      try {
        localStorage.setItem('trulyloan_session', JSON.stringify(nextSession))
      } catch {}
      if (cleanPhone === '9876500002') setSelectedBorrower('BRW-002')
      if (data.wallet?.upi_id) setPayoutUpi(data.wallet.upi_id)
    } catch {
      setAuthError('Could not reach KAVACH backend at http://localhost:8001.')
    } finally {
      setAuthBusy(false)
    }
  }

  const activeLender = useMemo(
    () => lenders.find((l) => l.lender_id === selectedLender) || null,
    [lenders, selectedLender]
  )

  const quote = useMemo(() => {
    if (!activeLender) return null
    const feePct = Number(activeLender.processing_fee_pct || 0)
    const fee = Math.round(loanAmount * (feePct / 100))
    const disbursed = Math.max(0, loanAmount - fee)
    const statedApr = tenureInterestRate(Number(activeLender.advertised_apr || 0), tenureDays, Boolean(activeLender.regulated_entity))
    const interest = Math.round(loanAmount * (statedApr / 100) * (tenureDays / 365))
    const totalPayable = loanAmount + interest
    const months = Math.max(1, Math.round(tenureDays / 30))
    const monthlyEmi = Math.round(totalPayable / months)
    const effectiveApr = estimateEffectiveApr(loanAmount, disbursed, fee, statedApr, tenureDays)
    return { feePct, fee, disbursed, statedApr, interest, totalPayable, months, monthlyEmi, effectiveApr }
  }, [activeLender, loanAmount, tenureDays])

  const loanStats = useMemo(() => {
    const totalBorrowed = loans.reduce((s, l) => s + Number(l.advertised_amount || 0), 0)
    const totalDisbursed = loans.reduce((s, l) => s + Number(l.disbursed_amount || 0), 0)
    const totalRepaid = loans.reduce((s, l) => s + Number(l.repaid_amount || 0), 0)
    const flagged = loans.filter((l) => Number(l.disbursement_gap_pct || 0) >= 15 || !l.kfs_disclosed).length
    return { totalBorrowed, totalDisbursed, totalRepaid, flagged }
  }, [loans])

  const submitLoan = async () => {
    if (!activeLender) return
    if (payoutMode === 'upi' && !payoutUpi.trim()) {
      notify('Enter a UPI ID to receive your loan amount.', 'error')
      return
    }
    if (payoutMode === 'bank' && (bankAccount.trim().length < 6 || bankIfsc.trim().length < 8)) {
      notify('Enter a valid bank account number and IFSC code.', 'error')
      return
    }
    setBusy(true)
    try {
      const destLabel =
        payoutMode === 'upi'
          ? payoutUpi.trim()
          : `A/C ••••${bankAccount.trim().slice(-4)} (${bankIfsc.trim().toUpperCase()})`
      const loan = await apiPost('/api/lending/loans/apply', {
        borrower_id: selectedBorrower,
        lender_id: selectedLender,
        advertised_amount: Number(loanAmount),
        tenure_days: Number(tenureDays),
        purpose: `${purpose} · Payout: ${destLabel}`,
      })
      // Automatically disburse immediately from a fresh rotating UPI ID
      const disbRes = await apiPost(`/api/lending/loans/${loan.loan_id}/disburse`, {})
      await refresh()
      setSuccessModal({
        loan_id: loan.loan_id,
        disbursed: loan.disbursed_amount,
        sanctioned: loan.advertised_amount,
        destination: destLabel,
        sent_from: disbRes?.loan?.disbursed_from_upi || '',
      })
    } catch (err) {
      notify(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const openRepayRequest = async (loan) => {
    const suggested = Math.min(5000, Math.max(500, Math.round(Number(loan.advertised_amount || 5000) - Number(loan.repaid_amount || 0))))
    setCopiedUpi(false)
    let targetUpi = 'sharma.mart@kavach'
    let targetName = loan.lender_name?.replace(/\s*\((Regulated|Unverified)\)/i, '') || 'QuickCash Rapid'
    try {
      const alias = await apiPost('/api/lending/generate-alias-upi', {
        purpose: 'repayment',
        loan_id: loan.loan_id,
      })
      if (alias?.upi_id) {
        targetUpi = alias.upi_id
        targetName = alias.name || targetName
      }
    } catch {}
    setRepayModal({
      loan_id: loan.loan_id,
      lender_name: targetName,
      upi_id: targetUpi,
      amount: suggested || 5000,
    })
  }

  const copyUpi = (text) => {
    navigator.clipboard?.writeText(text)
    setCopiedUpi(true)
    setTimeout(() => setCopiedUpi(false), 2000)
  }

  const loanAction = async (id, action, body = {}) => {
    setBusy(true)
    try {
      await apiPost(`/api/lending/loans/${id}/${action}`, body)
      notify(`Loan ${id} updated (${action}).`)
      await refresh()
    } catch (err) {
      notify(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const runXRay = async (payload = xrayForm) => {
    setBusy(true)
    try {
      const res = await apiPost('/api/lending/xray', payload)
      setXrayResult(res)
      setTab('xray')
    } catch (err) {
      notify(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const togglePerm = (p) => {
    setXrayForm((prev) => ({
      ...prev,
      disclosed_permissions: prev.disclosed_permissions.includes(p)
        ? prev.disclosed_permissions.filter((x) => x !== p)
        : [...prev.disclosed_permissions, p],
    }))
  }

  // ---------- APPLE.COM STYLE PHONE + OTP LOGIN ----------
  if (!session) {
    return (
      <div className="min-h-screen bg-white flex flex-col">
        <header className="h-12 border-b border-[#d2d2d7]/60 bg-white/80 backdrop-blur-xl px-6 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold tracking-tight text-[#1d1d1f]">
            <ShieldCheck className="w-4 h-4 text-[#1d1d1f]" />
            TrulyLoan
          </div>
          <span className="text-[11px] text-[#6e6e73]">Simulated Lending Portal</span>
        </header>

        <main className="flex-1 flex items-center justify-center px-6 py-12">
          <div className="w-full max-w-[420px]">
            <div className="w-14 h-14 rounded-2xl bg-[#1d1d1f] text-white flex items-center justify-center mb-7">
              <ShieldCheck className="w-7 h-7" />
            </div>

            <h1 className="text-[40px] leading-[1.08] font-semibold tracking-[-0.03em] text-[#1d1d1f]">
              {otpStep ? 'Enter code.' : 'Credit, made crystal clear.'}
            </h1>
            <p className="mt-3 text-[15px] leading-relaxed text-[#6e6e73]">
              {otpStep
                ? `We sent a simulated 6-digit code to +91 ${cleanPhone}. Use 123456 to continue.`
                : 'Sign in with your mobile number to check pre-approved offers and apply in minutes.'}
            </p>

            <form onSubmit={otpStep ? handleVerifyOtp : handleSendOtp} className="mt-8 space-y-4">
              {!otpStep ? (
                <>
                  <div className="flex items-center bg-[#f5f5f7] border border-[#d2d2d7]/80 rounded-2xl px-4 h-14 focus-within:border-[#0071e3] focus-within:ring-2 focus-within:ring-[#0071e3]/15 transition">
                    <span className="text-[17px] font-medium text-[#1d1d1f] select-none">+91</span>
                    <span className="w-px h-6 bg-[#d2d2d7] mx-3" />
                    <input
                      type="tel"
                      inputMode="numeric"
                      value={phone}
                      onChange={(e) => setPhone(e.target.value.replace(/\D/g, '').slice(0, 10))}
                      placeholder="Mobile number"
                      className="flex-1 bg-transparent outline-none text-[18px] font-medium tracking-wide text-[#1d1d1f] placeholder:text-[#86868b]"
                      autoFocus
                    />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => setPhone('9876543210')}
                      className="px-3 py-1.5 rounded-full border border-[#d2d2d7] text-xs font-medium text-[#1d1d1f] hover:bg-[#f5f5f7] transition"
                    >
                      Rohan · 9876543210
                    </button>
                    <button
                      type="button"
                      onClick={() => setPhone('9876500002')}
                      className="px-3 py-1.5 rounded-full border border-[#d2d2d7] text-xs font-medium text-[#1d1d1f] hover:bg-[#f5f5f7] transition"
                    >
                      Ananya · 9876500002
                    </button>
                  </div>
                </>
              ) : (
                <>
                  <input
                    type="text"
                    inputMode="numeric"
                    maxLength={6}
                    value={otp}
                    onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                    placeholder="••••••"
                    className="w-full h-14 text-center bg-[#f5f5f7] border border-[#d2d2d7]/80 rounded-2xl text-[26px] font-semibold tracking-[0.55em] text-[#1d1d1f] outline-none focus:border-[#0071e3] focus:ring-2 focus:ring-[#0071e3]/15 transition"
                    autoFocus
                  />
                  <button
                    type="button"
                    onClick={() => { setOtpStep(false); setAuthError(null) }}
                    className="text-[13px] font-medium text-[#0071e3] hover:underline"
                  >
                    Change mobile number
                  </button>
                </>
              )}

              {authError && (
                <p className="text-[13px] font-medium text-[#d70015]">{authError}</p>
              )}

              <button
                type="submit"
                disabled={authBusy}
                className="w-full h-13 py-3.5 rounded-full bg-[#0071e3] hover:bg-[#0077ed] disabled:opacity-60 text-white text-[16px] font-medium tracking-[-0.01em] transition"
              >
                {authBusy ? 'Signing in…' : otpStep ? 'Verify & Continue' : 'Continue'}
              </button>
            </form>

            <div className="mt-8 pt-5 border-t border-[#e5e5ea] flex items-center gap-2 text-[11.5px] text-[#6e6e73]">
              <Lock className="w-3.5 h-3.5 shrink-0" />
              <span>Simulation environment · Demo OTP 123456 · No real SMS or credit checks.</span>
            </div>
          </div>
        </main>
      </div>
    )
  }

  // ---------- APPLE.COM STYLE LOGGED-IN LENDING PORTAL ----------
  return (
    <div className="min-h-screen bg-[#f5f5f7] text-[#1d1d1f] flex flex-col">
      {/* Frosted Apple-style Navigation Bar */}
      <header className="sticky top-0 z-30 h-14 bg-white/80 backdrop-blur-xl border-b border-[#d2d2d7]/60">
        <div className="max-w-6xl mx-auto h-full px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2 font-semibold text-[15px] tracking-tight">
            <ShieldCheck className="w-4 h-4" />
            <span>TrulyLoan</span>
          </div>

          <nav className="flex items-center gap-1">
            {[
              ['apply', 'Apply'],
              ['loans', 'My Loans'],
              ['agreement', 'Agreement Analyzer'],
              ['xray', 'X-Ray'],
            ].map(([id, label]) => (
              <button
                key={id}
                onClick={() => setTab(id)}
                className={`px-3.5 py-1.5 rounded-full text-[13px] font-medium transition ${
                  tab === id
                    ? 'bg-[#1d1d1f] text-white'
                    : 'text-[#6e6e73] hover:text-[#1d1d1f]'
                }`}
              >
                {label}
              </button>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <span className="hidden sm:inline text-[12px] text-[#6e6e73]">{session.phone}</span>
            <button onClick={refresh} className="p-1.5 rounded-full hover:bg-[#e8e8ed] text-[#6e6e73]" title="Sync">
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => {
                setSession(null)
                setOtpStep(false)
                try {
                  localStorage.removeItem('trulyloan_session')
                } catch {}
              }}
              className="p-1.5 rounded-full hover:bg-[#e8e8ed] text-[#6e6e73]"
              title="Sign out"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </header>

      {toast && (
        <div className="max-w-6xl w-full mx-auto px-6 mt-4">
          <div className={`px-4 py-2.5 rounded-2xl text-[13px] font-medium flex items-center gap-2 ${
            toast.type === 'error'
              ? 'bg-[#ffe5e5] text-[#d70015]'
              : 'bg-[#1d1d1f] text-white'
          }`}>
            {toast.type === 'error' ? <AlertTriangle className="w-4 h-4" /> : <CheckCircle2 className="w-4 h-4 text-[#34c759]" />}
            {toast.msg}
          </div>
        </div>
      )}

      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-10 space-y-8">
        {tab === 'agreement' && <AgreementAnalyzerView />}

        {tab === 'xray' && <XrayReportView result={xrayResult} onBack={() => setTab('apply')} />}

        {/* TAB 1: TAKE A LOAN */}
        {tab === 'apply' && (
          <>
            <section className="text-center max-w-2xl mx-auto space-y-3">
              <p className="text-[12px] font-semibold uppercase tracking-[0.08em] text-[#0071e3]">
                Welcome back, {session.user?.name?.split(' ')[0] || 'Member'}
              </p>
              <h1 className="text-[42px] md:text-[52px] leading-[1.06] font-semibold tracking-[-0.035em] text-[#1d1d1f]">
                Take a loan with nothing hidden.
              </h1>
              <p className="text-[17px] text-[#6e6e73] leading-relaxed">
                See the exact amount reaching your account, effective APR, and Key Fact Statement before you tap apply.
              </p>
            </section>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 space-y-5">
                {/* Configurator Card */}
                <div className="bg-white rounded-[28px] p-8 space-y-7">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="text-[20px] font-semibold tracking-tight">Configure your loan</h2>
                    <span className="px-3.5 py-1.5 rounded-full bg-[#f5f5f7] text-[12px] font-medium text-[#6e6e73]">
                      {session.user?.name || 'Member'}
                    </span>
                  </div>

                  <div className="space-y-3">
                    <div className="flex items-baseline justify-between">
                      <span className="text-[13px] font-medium text-[#6e6e73]">Amount</span>
                      <span className="text-[40px] font-semibold tracking-[-0.03em] tabular-nums text-[#1d1d1f]">
                        {formatINR(loanAmount)}
                      </span>
                    </div>
                    <input
                      type="range"
                      min={5000}
                      max={200000}
                      step={5000}
                      value={loanAmount}
                      onChange={(e) => setLoanAmount(Number(e.target.value))}
                      className="w-full h-1.5 rounded-full cursor-pointer"
                    />
                    <div className="flex justify-between text-[11px] text-[#86868b]">
                      <span>₹5,000</span>
                      <span>₹1,00,000</span>
                      <span>₹2,00,000</span>
                    </div>
                  </div>

                  <div className="space-y-2.5">
                    <span className="text-[13px] font-medium text-[#6e6e73]">Tenure</span>
                    <div className="grid grid-cols-4 gap-2.5">
                      {TENURES.map((d) => (
                        <button
                          key={d}
                          onClick={() => setTenureDays(d)}
                          className={`py-2.5 rounded-full text-[13px] font-medium transition ${
                            tenureDays === d
                              ? 'bg-[#1d1d1f] text-white'
                              : 'bg-[#f5f5f7] text-[#1d1d1f] hover:bg-[#e8e8ed]'
                          }`}
                        >
                          {d >= 360 ? '12 mo' : d >= 180 ? '6 mo' : d >= 90 ? '3 mo' : '30 days'}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="space-y-2.5">
                    <span className="text-[13px] font-medium text-[#6e6e73]">Purpose</span>
                    <div className="flex flex-wrap gap-2">
                      {['Personal', 'Medical', 'Business', 'Education', 'Electronics'].map((p) => (
                        <button
                          key={p}
                          onClick={() => setPurpose(p)}
                          className={`px-3.5 py-1.5 rounded-full text-[12.5px] font-medium transition ${
                            purpose === p
                              ? 'bg-[#0071e3]/10 text-[#0071e3]'
                              : 'bg-[#f5f5f7] text-[#6e6e73] hover:text-[#1d1d1f]'
                          }`}
                        >
                          {p}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Payout Destination: UPI ID or Bank Account + IFSC */}
                  <div className="space-y-3 pt-4 border-t border-[#e5e5ea]">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[13px] font-medium text-[#6e6e73]">Where should we send your money?</span>
                      <div className="inline-flex bg-[#f5f5f7] p-1 rounded-full">
                        <button
                          type="button"
                          onClick={() => setPayoutMode('upi')}
                          className={`px-3.5 py-1 rounded-full text-[12px] font-medium transition ${
                            payoutMode === 'upi' ? 'bg-white text-[#1d1d1f] shadow-sm' : 'text-[#6e6e73]'
                          }`}
                        >
                          UPI ID
                        </button>
                        <button
                          type="button"
                          onClick={() => setPayoutMode('bank')}
                          className={`px-3.5 py-1 rounded-full text-[12px] font-medium transition ${
                            payoutMode === 'bank' ? 'bg-white text-[#1d1d1f] shadow-sm' : 'text-[#6e6e73]'
                          }`}
                        >
                          Bank Account
                        </button>
                      </div>
                    </div>

                    {payoutMode === 'upi' ? (
                      <input
                        type="text"
                        value={payoutUpi}
                        onChange={(e) => setPayoutUpi(e.target.value)}
                        placeholder="Enter your UPI ID (e.g. rohan@kavach)"
                        className="w-full px-4 py-3 rounded-2xl bg-[#f5f5f7] border border-[#d2d2d7]/70 text-[14px] font-medium text-[#1d1d1f] outline-none focus:border-[#0071e3] transition"
                      />
                    ) : (
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <input
                          type="text"
                          inputMode="numeric"
                          value={bankAccount}
                          onChange={(e) => setBankAccount(e.target.value.replace(/\D/g, '').slice(0, 18))}
                          placeholder="Bank account number"
                          className="w-full px-4 py-3 rounded-2xl bg-[#f5f5f7] border border-[#d2d2d7]/70 text-[14px] font-medium text-[#1d1d1f] outline-none focus:border-[#0071e3] transition"
                        />
                        <input
                          type="text"
                          value={bankIfsc}
                          onChange={(e) => setBankIfsc(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 11))}
                          placeholder="IFSC code (e.g. KAVC0001234)"
                          className="w-full px-4 py-3 rounded-2xl bg-[#f5f5f7] border border-[#d2d2d7]/70 text-[14px] font-mono uppercase text-[#1d1d1f] outline-none focus:border-[#0071e3] transition"
                        />
                      </div>
                    )}
                  </div>
                </div>

                {/* Lender Offer */}
                <div className="grid grid-cols-1 gap-4">
                  {lenders.map((l) => {
                    const selected = l.lender_id === selectedLender
                    const fee = Math.round(loanAmount * (Number(l.processing_fee_pct || 0) / 100))
                    const net = loanAmount - fee
                    const rate = tenureInterestRate(Number(l.advertised_apr || 0), tenureDays, Boolean(l.regulated_entity))
                    const estInterest = Math.round(loanAmount * (rate / 100) * (tenureDays / 365))
                    return (
                      <div
                        key={l.lender_id}
                        onClick={() => setSelectedLender(l.lender_id)}
                        className={`cursor-pointer bg-white rounded-[24px] p-6 border-2 transition ${
                          selected ? 'border-[#0071e3]' : 'border-transparent hover:border-[#d2d2d7]'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <div className="flex items-center gap-1.5">
                              <span className="font-semibold text-[16px] tracking-tight">{l.name.replace(/\s*\((Regulated|Unverified)\)/i, '')}</span>
                              {l.regulated_entity && <BadgeCheck className="w-4 h-4 text-[#0071e3]" />}
                            </div>
                            <p className="text-[12px] text-[#6e6e73] mt-0.5">
                              {l.regulated_entity ? 'Registered NBFC partner' : 'Instant digital partner'}
                            </p>
                          </div>
                        </div>

                        <div className="grid grid-cols-3 gap-2 mt-5 pt-4 border-t border-[#e5e5ea] text-[12px]">
                          <div>
                            <div className="text-[#86868b]">You receive</div>
                            <div className="font-semibold text-[14px] tabular-nums mt-0.5">{formatINR(net)}</div>
                          </div>
                          <div>
                            <div className="text-[#86868b]">Rate</div>
                            <div className="font-semibold text-[14px] tabular-nums mt-0.5">{rate}%</div>
                          </div>
                          <div>
                            <div className="text-[#86868b]">Interest</div>
                            <div className="font-semibold text-[14px] tabular-nums mt-0.5">{formatINR(estInterest)}</div>
                          </div>
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>

              {/* Sticky Summary */}
              <div>
                <div className="bg-white rounded-[28px] p-7 sticky top-20 space-y-6">
                  <div>
                    <p className="text-[12px] font-medium text-[#6e6e73]">Summary</p>
                    {quote && (
                      <div className="mt-1">
                        <span className="text-[36px] font-semibold tracking-[-0.03em] tabular-nums">{formatINR(quote.monthlyEmi)}</span>
                        <span className="text-[14px] text-[#6e6e73]"> / mo</span>
                      </div>
                    )}
                  </div>

                  {quote && activeLender && (
                    <>
                      <div className="space-y-3 text-[14px] border-t border-[#e5e5ea] pt-4">
                        <div className="flex justify-between">
                          <span className="text-[#6e6e73]">Sanctioned</span>
                          <span className="font-medium tabular-nums">{formatINR(loanAmount)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-[#6e6e73]">Processing fee ({quote.feePct}%)</span>
                          <span className={`font-medium tabular-nums ${quote.feePct >= 15 ? 'text-[#d70015]' : ''}`}>
                            -{formatINR(quote.fee)}
                          </span>
                        </div>
                        <div className="flex justify-between pt-3 border-t border-[#e5e5ea]">
                          <span className="font-semibold">Actual disbursal</span>
                          <span className="font-semibold text-[#248a3d] tabular-nums">{formatINR(quote.disbursed)}</span>
                        </div>
                        <div className="flex justify-between text-[13px]">
                          <span className="text-[#6e6e73]">Interest ({quote.statedApr}% p.a.)</span>
                          <span className="font-semibold tabular-nums">
                            {formatINR(quote.interest)}
                          </span>
                        </div>
                        <div className="flex justify-between text-[13px]">
                          <span className="text-[#6e6e73]">Total repayable</span>
                          <span className="font-medium tabular-nums">{formatINR(quote.totalPayable)}</span>
                        </div>
                      </div>

                      {!activeLender.regulated_entity && (
                        <div className="p-3.5 rounded-2xl bg-[#f5f5f7] text-[12px] text-[#6e6e73] leading-snug">
                          Processing fee is deducted upfront before disbursal. Repayment UPI ID will be provided when due.
                        </div>
                      )}

                      <button
                        onClick={submitLoan}
                        disabled={busy}
                        className="w-full py-3.5 rounded-full bg-[#0071e3] hover:bg-[#0077ed] disabled:opacity-50 text-white text-[15px] font-medium flex items-center justify-center gap-1.5 transition"
                      >
                        Apply for {formatINR(loanAmount)} <ArrowRight className="w-4 h-4" />
                      </button>
                    </>
                  )}
                </div>
              </div>
            </div>
          </>
        )}

        {/* TAB 2: MY LOANS */}
        {tab === 'loans' && (
          <div className="space-y-6">
            <h1 className="text-[36px] font-semibold tracking-[-0.03em]">My Loans.</h1>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                ['Sanctioned', formatINR(loanStats.totalBorrowed)],
                ['Disbursed', formatINR(loanStats.totalDisbursed)],
                ['Repaid', formatINR(loanStats.totalRepaid)],
                ['Flagged', loanStats.flagged],
              ].map(([lbl, val]) => (
                <div key={lbl} className="bg-white rounded-[24px] p-6">
                  <div className="text-[12px] font-medium text-[#6e6e73]">{lbl}</div>
                  <div className="text-[28px] font-semibold tracking-tight tabular-nums mt-1">{val}</div>
                </div>
              ))}
            </div>

            <div className="space-y-4">
              {loans.map((l) => {
                const repaid = Number(l.repaid_amount || 0)
                const pct = Math.min(100, Math.round((repaid / Number(l.advertised_amount || 1)) * 100))
                const risky = Number(l.disbursement_gap_pct || 0) >= 15 || !l.kfs_disclosed
                return (
                  <div key={l.loan_id} className="bg-white rounded-[24px] p-6 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-[17px] font-semibold tracking-tight">{l.lender_name?.replace(/\s*\((Regulated|Unverified)\)/i, '')}</span>
                          <span className="text-[12px] font-mono text-[#86868b]">{l.loan_id}</span>
                        </div>
                        <p className="text-[13px] text-[#6e6e73]">
                          {formatINR(l.disbursed_amount)} disbursed of {formatINR(l.advertised_amount)} · Eff. APR {l.effective_apr}%
                        </p>
                      </div>
                      <span className={`text-[12px] font-semibold px-3 py-1 rounded-full ${risky ? 'bg-[#ffe5e5] text-[#d70015]' : 'bg-[#e6f4ea] text-[#248a3d]'}`}>
                        {l.status}
                      </span>
                    </div>

                    <div className="w-full h-1.5 rounded-full bg-[#e5e5ea] overflow-hidden">
                      <div className="h-full bg-[#0071e3] rounded-full" style={{ width: `${pct}%` }} />
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <button onClick={() => openRepayRequest(l)} className="px-4 py-2 rounded-full bg-[#0071e3] text-white text-[12.5px] font-medium">
                        Repay via UPI / QR
                      </button>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        )}

      </main>

      {/* Instant Green Checkmark Success Pop-up */}
      {successModal && (
        <div
          className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setSuccessModal(null)}
        >
          <div
            className="w-full max-w-[380px] bg-white rounded-[28px] p-8 shadow-2xl text-center space-y-5"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mx-auto w-20 h-20 rounded-full bg-[#e6f4ea] flex items-center justify-center">
              <div className="w-14 h-14 rounded-full bg-[#248a3d] flex items-center justify-center shadow-sm">
                <CheckCircle2 className="w-8 h-8 text-white" />
              </div>
            </div>

            <div className="space-y-1">
              <h3 className="text-[24px] font-semibold tracking-tight text-[#1d1d1f]">Money Sent!</h3>
              <p className="text-[32px] font-bold tabular-nums text-[#248a3d] tracking-tight">
                {formatINR(successModal.disbursed)}
              </p>
              <p className="text-[13px] text-[#6e6e73]">
                Sent to <strong className="text-[#1d1d1f]">{successModal.destination}</strong>
              </p>
            </div>

            <div className="bg-[#f5f5f7] rounded-2xl px-4 py-3 text-[12px] text-[#6e6e73] space-y-1.5">
              <div className="flex items-center justify-between">
                <span>Loan ID</span>
                <span className="font-mono font-semibold text-[#1d1d1f]">{successModal.loan_id}</span>
              </div>
              {successModal.sent_from && (
                <div className="flex items-center justify-between">
                  <span>Sent from</span>
                  <span className="font-mono font-medium text-[#1d1d1f]">{successModal.sent_from}</span>
                </div>
              )}
            </div>

            <div className="flex gap-2.5 pt-1">
              <button
                onClick={() => setSuccessModal(null)}
                className="flex-1 py-3 rounded-full bg-[#f5f5f7] hover:bg-[#e8e8ed] text-[14px] font-medium text-[#1d1d1f]"
              >
                Done
              </button>
              <button
                onClick={() => {
                  setSuccessModal(null)
                  setTab('loans')
                }}
                className="flex-1 py-3 rounded-full bg-[#0071e3] hover:bg-[#0077ed] text-white text-[14px] font-medium"
              >
                View My Loans
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Repayment QR & UPI ID Request Modal */}
      {repayModal && (
        <div
          className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setRepayModal(null)}
        >
          <div
            className="w-full max-w-[390px] bg-white rounded-[28px] p-7 shadow-2xl space-y-5"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="text-center space-y-1">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6e6e73]">Repayment Request</p>
              <h3 className="text-[22px] font-semibold tracking-tight">{repayModal.lender_name}</h3>
              <p className="text-[12.5px] text-[#6e6e73]">Loan {repayModal.loan_id}</p>
            </div>

            <div className="bg-[#f5f5f7] rounded-[22px] p-5 flex flex-col items-center gap-3">
              {/* Crisp SVG QR visual */}
              <div className="bg-white p-3.5 rounded-2xl border border-[#e5e5ea]">
                <svg viewBox="0 0 120 120" className="w-36 h-36">
                  <rect x="6" y="6" width="32" height="32" rx="4" fill="#1d1d1f" />
                  <rect x="12" y="12" width="20" height="20" rx="2" fill="#fff" />
                  <rect x="16" y="16" width="12" height="12" rx="1" fill="#1d1d1f" />
                  <rect x="82" y="6" width="32" height="32" rx="4" fill="#1d1d1f" />
                  <rect x="88" y="12" width="20" height="20" rx="2" fill="#fff" />
                  <rect x="92" y="16" width="12" height="12" rx="1" fill="#1d1d1f" />
                  <rect x="6" y="82" width="32" height="32" rx="4" fill="#1d1d1f" />
                  <rect x="12" y="88" width="20" height="20" rx="2" fill="#fff" />
                  <rect x="16" y="92" width="12" height="12" rx="1" fill="#1d1d1f" />
                  <rect x="46" y="10" width="8" height="8" fill="#1d1d1f" />
                  <rect x="60" y="18" width="12" height="8" fill="#1d1d1f" />
                  <rect x="48" y="34" width="10" height="10" fill="#1d1d1f" />
                  <rect x="64" y="42" width="10" height="10" fill="#1d1d1f" />
                  <rect x="14" y="48" width="10" height="10" fill="#1d1d1f" />
                  <rect x="30" y="54" width="12" height="10" fill="#1d1d1f" />
                  <rect x="50" y="58" width="18" height="14" rx="2" fill="#1d1d1f" />
                  <rect x="82" y="50" width="12" height="12" fill="#1d1d1f" />
                  <rect x="98" y="58" width="12" height="14" fill="#1d1d1f" />
                  <rect x="48" y="82" width="12" height="12" fill="#1d1d1f" />
                  <rect x="68" y="88" width="14" height="10" fill="#1d1d1f" />
                  <rect x="90" y="82" width="20" height="12" fill="#1d1d1f" />
                  <rect x="82" y="100" width="10" height="12" fill="#1d1d1f" />
                  <rect x="98" y="100" width="14" height="12" fill="#1d1d1f" />
                  <rect x="50" y="102" width="16" height="10" fill="#1d1d1f" />
                </svg>
              </div>
              <div className="text-[28px] font-semibold tabular-nums tracking-tight">
                {formatINR(repayModal.amount)}
              </div>
              <div className="w-full flex items-center justify-between bg-white rounded-xl px-3.5 py-2.5 border border-[#e5e5ea]">
                <span className="font-mono text-[13px] font-semibold text-[#1d1d1f] truncate">{repayModal.upi_id}</span>
                <button
                  onClick={() => copyUpi(repayModal.upi_id)}
                  className="text-[12px] font-semibold text-[#0071e3] ml-2 shrink-0"
                >
                  {copiedUpi ? 'Copied' : 'Copy'}
                </button>
              </div>
              <button
                type="button"
                onClick={() => {
                  const uri = `upi://pay?pa=${repayModal.upi_id}&pn=${encodeURIComponent(repayModal.lender_name)}&am=${repayModal.amount}&cu=INR`
                  const svgText = `<svg xmlns="http://www.w3.org/2000/svg" width="400" height="440" viewBox="0 0 240 264"><rect width="240" height="264" fill="#ffffff"/><rect x="20" y="20" width="56" height="56" rx="6" fill="#1d1d1f"/><rect x="30" y="30" width="36" height="36" rx="3" fill="#fff"/><rect x="38" y="38" width="20" height="20" fill="#1d1d1f"/><rect x="164" y="20" width="56" height="56" rx="6" fill="#1d1d1f"/><rect x="174" y="30" width="36" height="36" rx="3" fill="#fff"/><rect x="182" y="38" width="20" height="20" fill="#1d1d1f"/><rect x="20" y="150" width="56" height="56" rx="6" fill="#1d1d1f"/><rect x="30" y="160" width="36" height="36" rx="3" fill="#fff"/><rect x="38" y="168" width="20" height="20" fill="#1d1d1f"/><rect x="96" y="34" width="18" height="18" fill="#1d1d1f"/><rect x="124" y="48" width="22" height="14" fill="#1d1d1f"/><rect x="96" y="96" width="44" height="44" rx="4" fill="#1d1d1f"/><rect x="158" y="102" width="26" height="20" fill="#1d1d1f"/><rect x="116" y="160" width="34" height="20" fill="#1d1d1f"/><rect x="164" y="156" width="44" height="28" fill="#1d1d1f"/><text x="120" y="232" text-anchor="middle" font-family="Arial, sans-serif" font-size="11" font-weight="bold" fill="#1d1d1f">${repayModal.upi_id}  ·  INR ${repayModal.amount}</text><text x="120" y="248" text-anchor="middle" font-family="Arial, sans-serif" font-size="9" fill="#6e6e73">Scan or upload in KAVACH Pay</text></svg>`
                  const img = new Image()
                  img.onload = () => {
                    const canvas = document.createElement('canvas')
                    canvas.width = 400
                    canvas.height = 440
                    const ctx = canvas.getContext('2d')
                    ctx.fillStyle = '#ffffff'
                    ctx.fillRect(0, 0, canvas.width, canvas.height)
                    ctx.drawImage(img, 0, 0)
                    canvas.toBlob(async (jpgBlob) => {
                      if (!jpgBlob) return
                      const jpgBytes = new Uint8Array(await jpgBlob.arrayBuffer())
                      const metaBytes = new TextEncoder().encode(`\n${uri}\n`)
                      const combined = new Uint8Array(jpgBytes.length + metaBytes.length)
                      combined.set(jpgBytes, 0)
                      combined.set(metaBytes, jpgBytes.length)
                      const outBlob = new Blob([combined], { type: 'image/jpeg' })
                      const url = URL.createObjectURL(outBlob)
                      const a = document.createElement('a')
                      a.href = url
                      a.download = `trulyloan-qr-${repayModal.loan_id}.jpg`
                      a.click()
                      URL.revokeObjectURL(url)
                      notify('JPG QR downloaded with embedded UPI ID & amount.')
                    }, 'image/jpeg', 0.92)
                  }
                  img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svgText)
                }}
                className="text-[11.5px] font-semibold text-[#0071e3] hover:underline"
              >
                Download QR (.JPG · includes ₹{repayModal.amount})
              </button>
            </div>

            <p className="text-[12px] text-center text-[#6e6e73] leading-relaxed">
              Open <strong>KAVACH Pay</strong>, paste this UPI ID, and pay <strong>{formatINR(repayModal.amount)}</strong>. KAVACH Shield will verify the recipient before you pay.
            </p>

            <div className="flex gap-2">
              <button
                onClick={() => setRepayModal(null)}
                className="flex-1 py-3 rounded-full bg-[#f5f5f7] hover:bg-[#e8e8ed] text-[13.5px] font-medium"
              >
                Close
              </button>
              <button
                onClick={async () => {
                  const { loan_id, amount, upi_id } = repayModal
                  setRepayModal(null)
                  await loanAction(loan_id, 'repay', { amount, destination_upi: upi_id })
                }}
                className="flex-1 py-3 rounded-full bg-[#0071e3] hover:bg-[#0077ed] text-white text-[13.5px] font-medium"
              >
                Mark Paid (Sim)
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
