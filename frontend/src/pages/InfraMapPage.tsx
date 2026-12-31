import { useEffect, useMemo, useState } from 'react'
import { apiRequest } from '../lib/api'
import { statusVariant } from '../lib/status'
import { formatUsd } from '../lib/utils'
import type { InfraMapData } from '../types'
import { Badge, ErrorState, LoadingState, PageHeader } from '../components/ui/Primitives'

const TIER_ORDER: Record<string, number> = {
  network: 0,
  kubernetes: 1,
  compute: 1,
  database: 2,
  storage: 2,
}

const NODE_COLORS: Record<string, string> = {
  network: '#06B6D4',
  kubernetes: '#6366F1',
  compute: '#3B82F6',
  database: '#F59E0B',
  storage: '#10B981',
}

export function InfraMapPage() {
  const [data, setData] = useState<InfraMapData | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      const res = await apiRequest<InfraMapData>('/resources/map')
      setData(res)
      if (res.nodes.length && !selectedId) setSelectedId(res.nodes[0].id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load infrastructure map')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    apiRequest<InfraMapData>('/resources/map')
      .then((res) => {
        if (!cancelled) {
          setData(res)
          if (res.nodes.length) {
            setSelectedId((prev) => prev ?? res.nodes[0].id)
          }
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to load infrastructure map')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const layout = useMemo(() => {
    if (!data) return { positions: new Map<string, { x: number; y: number }>(), width: 960, height: 520 }
    const groups: Record<number, typeof data.nodes> = { 0: [], 1: [], 2: [] }
    data.nodes.forEach((n) => {
      const tier = TIER_ORDER[n.resource_type] ?? 1
      groups[tier].push(n)
    })
    const width = 960
    const height = 520
    const positions = new Map<string, { x: number; y: number }>()
    ;[0, 1, 2].forEach((tier) => {
      const nodes = groups[tier]
      const y = 90 + tier * 170
      const step = width / Math.max(nodes.length + 1, 2)
      nodes.forEach((n, idx) => {
        positions.set(n.id, { x: step * (idx + 1), y })
      })
    })
    return { positions, width, height }
  }, [data])

  if (loading) return <LoadingState label="Rendering dependency topology…" />
  if (error || !data) return <ErrorState message={error || 'No topology data'} onRetry={load} />

  const selectedNode = data.nodes.find((n) => n.id === selectedId)
  const relatedEdges = data.edges.filter((e) => e.source === selectedId || e.target === selectedId)

  return (
    <div>
      <PageHeader
        title="Infrastructure Map"
        subtitle="Interactive dependency topology distinguishing provider-reported vs inferred links"
        dataSource={data.nodes[0]?.data_source}
        actions={
          <div className="flex items-center gap-3 text-xs text-slate-300">
            <span className="flex items-center gap-1.5">
              <span className="inline-block h-0.5 w-6 bg-cyan-400" /> Provider-reported
            </span>
            <span className="flex items-center gap-1.5">
              <span className="inline-block h-0.5 w-6 border-t-2 border-dashed border-amber-400" /> Inferred
            </span>
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-4">
        <div className="panel overflow-x-auto p-4 xl:col-span-3">
          <svg viewBox={`0 0 ${layout.width} ${layout.height}`} className="h-[480px] w-full min-w-[700px]">
            <defs>
              <marker id="arrow-provider" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
                <path d="M0,0 L0,6 L8,3 z" fill="#06B6D4" />
              </marker>
              <marker id="arrow-inferred" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
                <path d="M0,0 L0,6 L8,3 z" fill="#F59E0B" />
              </marker>
            </defs>

            {data.edges.map((edge) => {
              const p1 = layout.positions.get(edge.source)
              const p2 = layout.positions.get(edge.target)
              if (!p1 || !p2) return null
              const isHighlighted = edge.source === selectedId || edge.target === selectedId
              const isProvider = edge.discovery_method === 'provider_reported'
              return (
                <line
                  key={edge.id}
                  x1={p1.x}
                  y1={p1.y}
                  x2={p2.x}
                  y2={p2.y}
                  stroke={isProvider ? '#06B6D4' : '#F59E0B'}
                  strokeWidth={isHighlighted ? 2.4 : 1.3}
                  strokeDasharray={isProvider ? undefined : '5,4'}
                  opacity={selectedId ? (isHighlighted ? 0.95 : 0.25) : 0.65}
                  markerEnd={isProvider ? 'url(#arrow-provider)' : 'url(#arrow-inferred)'}
                />
              )
            })}

            {data.nodes.map((node) => {
              const pos = layout.positions.get(node.id)
              if (!pos) return null
              const isSelected = node.id === selectedId
              const color = NODE_COLORS[node.resource_type] || '#3B82F6'
              return (
                <g
                  key={node.id}
                  transform={`translate(${pos.x}, ${pos.y})`}
                  onClick={() => setSelectedId(node.id)}
                  className="cursor-pointer"
                >
                  <rect
                    x={-68}
                    y={-28}
                    width={136}
                    height={56}
                    rx={10}
                    fill="#0B1222"
                    stroke={isSelected ? '#22D3EE' : color}
                    strokeWidth={isSelected ? 2.5 : 1.4}
                  />
                  <circle cx={-52} cy={-8} r={5} fill={node.status === 'degraded' ? '#F43F5E' : node.status === 'warning' ? '#F59E0B' : '#10B981'} />
                  <text x={-40} y={-4} fill="#94A3B8" fontSize={10} fontFamily="monospace">
                    {node.service}
                  </text>
                  <text x={0} y={13} textAnchor="middle" fill="#F1F5F9" fontSize={11} fontWeight={600}>
                    {node.name.length > 18 ? node.name.slice(0, 17) + '…' : node.name}
                  </text>
                </g>
              )
            })}
          </svg>
        </div>

        <div className="panel p-5">
          <h2 className="text-sm font-semibold text-white">Node Inspector</h2>
          {selectedNode ? (
            <div className="mt-4 space-y-4">
              <div>
                <p className="text-base font-semibold text-cyan-300">{selectedNode.name}</p>
                <p className="font-mono text-[11px] text-slate-500">{selectedNode.external_id}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Badge variant={statusVariant(selectedNode.status)}>{selectedNode.status}</Badge>
                <Badge variant="info">{selectedNode.region}</Badge>
              </div>
              <div className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
                <p className="text-slate-400">
                  Monthly Cost: <span className="font-mono text-white">{formatUsd(selectedNode.monthly_cost_usd)}</span>
                </p>
                <p className="mt-1 text-slate-400">
                  CPU Util: <span className="text-white">{selectedNode.cpu_util !== null ? `${selectedNode.cpu_util}%` : 'N/A'}</span>
                </p>
              </div>
              <div>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Connected Edges ({relatedEdges.length})
                </h3>
                <div className="space-y-2">
                  {relatedEdges.map((e) => (
                    <div key={e.id} className="rounded-lg border border-slate-800 bg-navy-950 p-2.5 text-xs">
                      <p className="font-medium text-slate-200">{e.relation_type}</p>
                      <div className="mt-1 flex items-center justify-between">
                        <Badge variant={e.discovery_method === 'provider_reported' ? 'cyan' : 'warning'}>
                          {e.discovery_method.replace('_', ' ')}
                        </Badge>
                        <span className="text-[11px] text-slate-400">{Math.round(e.confidence * 100)}% conf</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <p className="mt-3 text-xs text-slate-400">Click any node in the graph to inspect dependencies.</p>
          )}
        </div>
      </div>
    </div>
  )
}
