import React, { useEffect, useRef } from 'react'
import cytoscape from 'cytoscape'

const NODE_COLORS = {
  user: '#71717a',
  merchant: '#a1a1aa',
  lender: '#d4d4d8',
  pan: '#f43f5e',
  crypto: '#dc2626',
  account: '#52525b',
}

export default function FraudGraph({ graphData, onSelectNode, height = '420px', latestTxn = null }) {
  const containerRef = useRef(null)
  const cyRef = useRef(null)
  const animRef = useRef(null)

  useEffect(() => {
    if (!containerRef.current || !graphData) return
    if (cyRef.current) {
      cyRef.current.destroy()
    }

    const elements = [...(graphData.nodes || []), ...(graphData.edges || [])]
    const cy = cytoscape({
      container: containerRef.current,
      elements,
      minZoom: 0.35,
      maxZoom: 2.5,
      wheelSensitivity: 0.25,
      layout: {
        name: 'cose',
        animate: false,
        fit: true,
        padding: 42,
        nodeDimensionsIncludeLabels: true,
        nodeRepulsion: 48000,
        idealEdgeLength: 170,
        edgeElasticity: 120,
        gravity: 0.2,
        numIter: 800,
        componentSpacing: 120,
      },
      style: [
        {
          selector: 'node',
          style: {
            label: 'data(label)',
            'font-size': '9.5px',
            color: '#e4e4e7',
            'text-valign': 'bottom',
            'text-margin-y': 6,
            'text-background-color': '#141416',
            'text-background-opacity': 0.85,
            'text-background-padding': '2px',
            'text-background-shape': 'roundrectangle',
            'background-color': (ele) => {
              const risk = ele.data('risk_score') || 0
              if (risk >= 75) return '#dc2626'
              if (risk >= 50) return '#b91c1c'
              return NODE_COLORS[ele.data('node_type')] || '#52525b'
            },
            width: (ele) => 16 + Math.min(20, (ele.data('risk_score') || 0) * 0.2),
            height: (ele) => 16 + Math.min(20, (ele.data('risk_score') || 0) * 0.2),
            'border-width': 1.5,
            'border-color': (ele) => ((ele.data('risk_score') || 0) >= 60 ? '#fca5a5' : '#3f3f46'),
          },
        },
        {
          selector: 'edge',
          style: {
            width: (ele) => (ele.data('relationship_type') === 'crypto_transfer' ? 2.2 : 1.1),
            'line-color': (ele) => {
              if (ele.data('relationship_type') === 'crypto_transfer') return '#dc2626'
              if (ele.data('status') === 'inferred') return '#f43f5e'
              return '#3f3f46'
            },
            'line-style': (ele) => (ele.data('status') === 'inferred' ? 'dotted' : 'dashed'),
            'line-dash-pattern': (ele) =>
              ele.data('relationship_type') === 'crypto_transfer' ? [8, 4] : [6, 5],
            'line-dash-offset': 0,
            'target-arrow-color': (ele) =>
              ele.data('relationship_type') === 'crypto_transfer' ? '#dc2626' : '#52525b',
            'target-arrow-shape': 'triangle',
            'arrow-scale': 0.75,
            'curve-style': 'bezier',
            opacity: 0.82,
            label: (ele) => {
              const amt = Number(ele.data('amount') || 0)
              return amt >= 5000 ? `₹${Math.round(amt).toLocaleString()}` : ''
            },
            'font-size': '8px',
            color: '#a1a1aa',
            'text-background-color': '#141416',
            'text-background-opacity': 0.85,
            'text-background-padding': '1px',
          },
        },
      ],
    })

    cy.on('tap', 'node', (evt) => {
      if (onSelectNode) onSelectNode(evt.target.data())
    })
    cyRef.current = cy

    // Continuous smooth marching-ants flow animation along transaction edges
    let offset = 0
    const tick = () => {
      offset = (offset - 0.8) % 22
      const edges = cy.edges()
      if (edges && edges.length) {
        edges.style('line-dash-offset', offset)
      }
      animRef.current = requestAnimationFrame(tick)
    }
    animRef.current = requestAnimationFrame(tick)

    return () => {
      if (animRef.current) cancelAnimationFrame(animRef.current)
      cy.destroy()
    }
  }, [graphData])

  // Flash & pulse the live edge whenever a new WebSocket transaction arrives
  useEffect(() => {
    const cy = cyRef.current
    if (!cy || !latestTxn?.sender_upi || !latestTxn?.receiver_upi) return
    const edgeId = `${latestTxn.sender_upi}->${latestTxn.receiver_upi}`
    let edge = cy.getElementById(edgeId)
    if (!edge || edge.length === 0) {
      if (cy.getElementById(latestTxn.sender_upi).length === 0) {
        cy.add({ data: { id: latestTxn.sender_upi, label: latestTxn.sender_upi, node_type: 'account', risk_score: latestTxn.risk_score || 20 } })
      }
      if (cy.getElementById(latestTxn.receiver_upi).length === 0) {
        cy.add({ data: { id: latestTxn.receiver_upi, label: latestTxn.receiver_upi, node_type: 'account', risk_score: latestTxn.risk_score || 20 } })
      }
      edge = cy.add({
        data: {
          id: edgeId,
          source: latestTxn.sender_upi,
          target: latestTxn.receiver_upi,
          amount: Number(latestTxn.amount || 0),
          relationship_type: latestTxn.category || 'live_transfer',
        },
      })
    }
    edge.style({ 'line-color': '#ef4444', 'target-arrow-color': '#ef4444', width: 3.6, opacity: 1 })
    const timer = setTimeout(() => {
      try {
        edge.removeStyle('line-color target-arrow-color width opacity')
      } catch {}
    }, 2400)
    return () => clearTimeout(timer)
  }, [latestTxn])

  const zoomBy = (factor) => {
    const cy = cyRef.current
    if (!cy) return
    cy.zoom({ level: cy.zoom() * factor, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } })
  }

  const fitGraph = () => {
    const cy = cyRef.current
    if (!cy) return
    cy.fit(undefined, 36)
  }

  return (
    <div
      className="relative w-full rounded-xl bg-[#141416] border border-[#242428] overflow-hidden"
      style={{ height }}
    >
      <div ref={containerRef} className="w-full h-full" />

      {/* Legend */}
      <div className="absolute bottom-3 left-3 flex flex-wrap gap-3 bg-[#0f0f11]/90 border border-[#27272a] rounded-lg px-3 py-1.5 text-[11px] text-zinc-400">
        <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-zinc-400" />User / Account</span>
        <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-zinc-200" />Lender</span>
        <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-rose-500" />PAN Link</span>
        <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-red-600" />High-Risk / Crypto</span>
      </div>

      {/* Zoom / Fit Controls */}
      <div className="absolute bottom-3 right-3 flex flex-col gap-1.5">
        <button
          type="button"
          onClick={() => zoomBy(1.25)}
          className="w-7 h-7 rounded-full bg-[#1a1a1d] border border-[#323236] hover:bg-zinc-800 text-zinc-200 text-sm flex items-center justify-center"
          title="Zoom in"
        >
          +
        </button>
        <button
          type="button"
          onClick={() => zoomBy(0.8)}
          className="w-7 h-7 rounded-full bg-[#1a1a1d] border border-[#323236] hover:bg-zinc-800 text-zinc-200 text-sm flex items-center justify-center"
          title="Zoom out"
        >
          −
        </button>
        <button
          type="button"
          onClick={fitGraph}
          className="w-7 h-7 rounded-full bg-[#1a1a1d] border border-[#323236] hover:bg-zinc-800 text-zinc-300 text-[10px] font-semibold flex items-center justify-center"
          title="Fit graph"
        >
          Fit
        </button>
      </div>
    </div>
  )
}
