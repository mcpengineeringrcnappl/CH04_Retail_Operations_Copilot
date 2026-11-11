import { useEffect, useState, type FormEvent } from 'react'
import { ArrowRight, CheckCircle2, ChevronRight, CircleAlert, ClipboardCheck, FileCode2, History as HistoryIcon, Menu, Network, Package, ShieldCheck, Store, X } from 'lucide-react'
import { Link, NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import ApiExplorer from './ApiExplorer'
import { api, errorMessage, type Approval, type Capability, type History as RetailHistory, type Identity, type RetailRequest, type RetailSku, type Workspace } from './api'
import { CheckMyUnderstanding, KnowledgeBase } from './KnowledgeBase'
import { topics } from './knowledge'

function Navigation({ identity, open, onClose }: { identity: Identity | null; open: boolean; onClose: () => void }) {
  return <>
    <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
      <Link to="/" className="brand" onClick={onClose}><span className="brand-mark"><Store size={21} /></span><span><strong>Marketboard</strong><small>RETAIL OPERATIONS / 04</small></span></Link>
      <p className="nav-caption">WORKSPACE</p>
      <nav className="primary-nav" aria-label="Main navigation">
        <NavLink to="/" end onClick={onClose}><Package size={17} />Inventory review</NavLink>
        <NavLink to="/capabilities" onClick={onClose}><Network size={17} />MCP capabilities</NavLink>
        <NavLink to="/history" onClick={onClose}><HistoryIcon size={17} />Orders & history</NavLink>
        <NavLink to="/api" onClick={onClose}><FileCode2 size={17} />API Explorer</NavLink>
        {identity?.role === 'administrator' && <NavLink to="/admin" onClick={onClose}><ShieldCheck size={17} />Capability policy</NavLink>}
      </nav>
      <p className="nav-caption kb-caption">KNOWLEDGE BASE</p>
      <nav className="knowledge-nav" aria-label="Knowledge Base">{topics.map((topic) => <NavLink to={`/knowledge/${topic.id}`} key={topic.id} onClick={onClose}>{topic.title}</NavLink>)}</nav>
      <div className="sidebar-bottom">
        <div className="sidebar-status"><span className="status-lamp" />Synthetic retail environment</div>
        <a className="swagger-link" href="/docs" target="_blank" rel="noreferrer"><FileCode2 size={15} />Swagger UI <span>↗</span></a>
        <NavLink className="quiz-link" to="/quiz" onClick={onClose}><CheckCircle2 size={18} />Check My Understanding</NavLink>
      </div>
    </aside>
    {open && <button aria-label="Close navigation" className="nav-scrim" onClick={onClose} />}
  </>
}

function RetailFlow() {
  return <ol className="flow-map" aria-label="Retail request and approval workflow">
    {[['01', 'Choose workspace + SKU', 'Identity-scoped inventory'], ['02', 'Read stock + supplier', 'Real MCP context'], ['03', 'Review replenishment', 'Rule + source evidence'], ['04', 'Preview the action', 'Exact quantity + reason'], ['05', 'Approve or reject', 'Human decision required']].map(([number, title, caption]) => <li key={number}><span>{number}</span><strong>{title}</strong><small>{caption}</small></li>)}
  </ol>
}

function InventoryDashboard({ skus, workspaceId, onCreated, refresh }: { skus: RetailSku[]; workspaceId: string; onCreated: (record: RetailRequest) => void; refresh: () => void }) {
  const [skuId, setSkuId] = useState(skus[0]?.id ?? '')
  const [question, setQuestion] = useState('')
  const [quantity, setQuantity] = useState(0)
  const [reason, setReason] = useState('Restore target stock after low availability')
  const [record, setRecord] = useState<RetailRequest | null>(null)
  const [preview, setPreview] = useState<Approval | null>(null)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState('')
  const [notice, setNotice] = useState('')
  useEffect(() => { if (!skus.some((sku) => sku.id === skuId)) setSkuId(skus[0]?.id ?? '') }, [skus, skuId])
  const selected = skus.find((sku) => sku.id === skuId)

  async function review(event: FormEvent) {
    event.preventDefault(); setBusy(true); setFailure(''); setNotice(''); setPreview(null)
    try {
      const request = await api<RetailRequest>('/requests', { method: 'POST', headers: { 'Idempotency-Key': crypto.randomUUID() },
        body: { workspace_id: workspaceId, sku_id: skuId, question } })
      setRecord(request); setQuantity(request.result?.suggested_reorder_units ?? 0); onCreated(request)
    } catch (error) { setFailure(errorMessage(error)) } finally { setBusy(false) }
  }

  async function makePreview(action: 'reorder' | 'stock_adjustment') {
    if (!record) return
    setBusy(true); setFailure(''); setNotice('')
    try {
      const approval = await api<Approval>(`/requests/${record.id}/preview`, { method: 'POST', body: {
        workspace_id: workspaceId, action, quantity_delta: action === 'stock_adjustment' ? -Math.max(1, Math.abs(quantity)) : quantity, reason,
      } })
      setPreview(approval)
    } catch (error) { setFailure(errorMessage(error)) } finally { setBusy(false) }
  }

  async function decide(decision: 'approve' | 'reject') {
    if (!preview) return
    setBusy(true); setFailure('')
    try {
      const result = await api<{ status: string; order_id?: string; adjustment_id?: string; duplicate_protected: boolean }>(
        `/approvals/${preview.id}/decision`, { method: 'POST', body: { decision } })
      setNotice(decision === 'reject' ? 'Preview rejected. No order or stock change was created.' :
        result.order_id ? `Sandbox purchase-order draft ${result.order_id} saved. No supplier was contacted.` :
          `Sandbox stock adjustment ${result.adjustment_id} applied.`)
      setPreview(null); refresh()
    } catch (error) { setFailure(errorMessage(error)) } finally { setBusy(false) }
  }

  const result = record?.result
  return <section className="page dashboard-page">
    <header className="dashboard-hero"><div><p className="eyebrow">CHAPTER 04 / RETAIL OPERATIONS SANDBOX</p><h1>Know what is low.<br /><em>Keep control of the order.</em></h1><p>Bring store inventory and supplier constraints into a traceable replenishment review before an authorized person approves a local action.</p><span className="synthetic-label"><span /> SYNTHETIC DATA · APPROVAL BEFORE WRITE</span></div><div className="retail-hero-art" aria-label="Illustration of stocked retail shelves"><div className="shelf shelf-one"><i /><i /><i /><i /></div><div className="shelf shelf-two"><i /><i /><i /><i /></div><div className="shelf shelf-three"><i /><i /><i /><i /></div><div className="shelf-lines" /></div></header>
    <RetailFlow />
    <div className="dashboard-columns">
      <form className="request-panel" onSubmit={(event) => void review(event)}>
        <div className="section-heading"><div><p className="eyebrow">SCOPED INVENTORY REVIEW</p><h2>Ask the retail copilot</h2></div><span className="read-only-badge"><ShieldCheck size={15} /> Read before write</span></div>
        <label>SKU and location<select aria-label="Select a SKU" required value={skuId} onChange={(event) => setSkuId(event.target.value)}>{skus.map((sku) => <option value={sku.id} key={sku.id}>{sku.name} · {sku.location}</option>)}</select></label>
        <div className="sku-snapshot">{selected && <><span><strong>{selected.available}</strong> available</span><span>Reorder point <strong>{selected.reorder_point}</strong></span><span>Target <strong>{selected.target_stock}</strong></span></>}</div>
        <label>Question <span className="optional">optional</span><textarea rows={2} maxLength={500} value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Example: What inventory and supplier constraints should I review?" /></label>
        <p className="field-note">Question notes are retained with the request; they are not sent to an external model.</p>
        <button className="primary-button" disabled={busy || !skuId}>{busy ? 'Reviewing inventory…' : 'Build replenishment review'} <ChevronRight size={17} /></button>
        {failure && <div className="error-banner" role="alert">{failure}</div>}
      </form>
      <aside className="principle-panel"><div className="principle-icon"><ClipboardCheck size={21} /></div><p className="eyebrow">CONTROL PRINCIPLE</p><h2>A recommendation is not an order.</h2><p>Inventory, supplier terms and target stock inform a review. A human must approve an exact snapshot before a local sandbox write.</p><ul><li>No supplier is contacted.</li><li>All quantities and costs are synthetic.</li><li>Rejected or expired previews create no effect.</li></ul></aside>
    </div>
    {record && result && <section className="result-section" aria-label="Replenishment review">
      <div className="result-heading"><div><p className="eyebrow">REQUEST {record.id.slice(0, 12)} / {result.priority.toUpperCase()}</p><h2>{result.sku.name}</h2><p>{result.sku.location} · {result.sku.available} available of {result.sku.on_hand} on hand · reorder point {result.sku.reorder_point}</p></div><span className={`priority-chip ${result.priority}`}>{result.priority}</span></div>
      <div className="result-body"><article className="recommendation-copy"><h3>Replenishment review</h3><p>Suggested quantity: <strong>{result.suggested_reorder_units} units</strong> from {result.supplier.name}.</p><p>Supplier minimum: {result.supplier.minimum_order_units} units · typical synthetic lead time: {result.supplier.lead_time_days} days · estimated fixture cost: ${(result.suggested_reorder_units * result.sku.unit_cost_cents / 100).toFixed(2)}.</p><h3>Why it was flagged</h3><ul>{result.rationale.map((item) => <li key={item}>{item}</li>)}</ul><p className="muted">{result.limitations}</p></article>
        <article className="source-panel"><h3>Evidence provenance</h3>{result.sources.map((source) => <div className="source-row" key={source.uri}><strong>{source.label}</strong><code>{source.uri}</code><small>{source.provider} · {source.updated_at} · {source.classification}</small></div>)}<details><summary>Actual MCP invocation trace</summary><pre>{JSON.stringify(record.invocations, null, 2)}</pre></details></article></div>
      <form className="action-preview-form" onSubmit={(event) => { event.preventDefault(); void makePreview('reorder') }}><h3>Preview an approved reorder</h3><div className="preview-fields"><label>Quantity<input type="number" min="1" max="500" required value={quantity} onChange={(event) => setQuantity(event.target.valueAsNumber)} /></label><label>Reason<input maxLength={300} minLength={8} required value={reason} onChange={(event) => setReason(event.target.value)} /></label></div><div className="preview-actions"><button className="primary-button" disabled={busy || quantity < 1}>Preview reorder <ArrowRight size={16} /></button><button type="button" className="quiet-button" disabled={busy} onClick={() => void makePreview('stock_adjustment')}>Preview stock adjustment</button></div></form>
      {preview && <article className="approval-preview"><p className="eyebrow">ACTION PREVIEW / {preview.id.slice(0, 12)}</p><h3>Inspect the exact proposed change</h3><p>{preview.explanation}</p><pre>{JSON.stringify(preview.snapshot, null, 2)}</pre><div className="preview-actions"><button className="quiet-button" disabled={busy} onClick={() => void decide('reject')}>Reject and keep unchanged</button><button className="primary-button" disabled={busy} onClick={() => void decide('approve')}>Approve sandbox action</button></div><small>Expires {new Date(preview.expires_at).toLocaleString()}</small></article>}
      {notice && <div className="success-banner" role="status">{notice}</div>}
      <div className="trace-line">Correlation <code>{record.correlation_id}</code><span>·</span> Protocol {result.protocol_version}<span>·</span> Prompt {result.template_version}</div>
    </section>}
  </section>
}

function CapabilitiesPage({ items }: { items: Capability[] }) {
  return <section className="page"><header className="page-heading"><p className="eyebrow">LIVE OFFICIAL SDK DISCOVERY</p><h1>Retail capabilities</h1><p>Read and write surfaces are explicitly classified. Write tools require an approved, scoped snapshot.</p></header><div className="capability-stats"><strong>{items.length}</strong><span>registered tools, resource and prompt discovered from MCP</span><code>{items[0]?.protocol_version}</code></div><div className="capability-grid">{items.map((item) => <article className="capability-card" key={item.id}><span className={`kind-chip ${item.kind}`}>{item.kind}{item.side_effect ? ' / approval' : ' / read-only'}</span><h2>{item.name.replaceAll('_', ' ')}</h2><p>{item.description}</p>{item.uri && <code>{item.uri}</code>}<small>Owner: {item.owner}</small><details><summary>Input schema</summary><pre>{JSON.stringify(item.input_schema, null, 2)}</pre></details></article>)}</div></section>
}

function HistoryPage({ workspaceId, refreshKey }: { workspaceId: string; refreshKey: number }) {
  const [history, setHistory] = useState<RetailHistory | null>(null)
  const [failure, setFailure] = useState('')
  useEffect(() => { let active = true; api<RetailHistory>(`/history?workspace_id=${encodeURIComponent(workspaceId)}`).then((value) => { if (active) setHistory(value) }).catch((error: unknown) => { if (active) setFailure(errorMessage(error)) }); return () => { active = false } }, [workspaceId, refreshKey])
  return <section className="page"><header className="page-heading"><p className="eyebrow">POSTGRESQL / ACTOR-SCOPED</p><h1>Orders & history</h1><p>Retail reviews, approvals, local draft orders, stock adjustments and audit records for this workspace.</p></header>{failure && <div className="error-banner" role="alert">{failure}</div>}
    <article className="history-table-wrap"><h2>Reviews</h2><table><thead><tr><th>Request</th><th>SKU</th><th>Status</th><th>Created</th><th>Correlation</th></tr></thead><tbody>{history?.requests.map((item) => <tr key={item.id}><td><code>{item.id.slice(0, 12)}</code></td><td>{item.sku_id}</td><td>{item.status}</td><td>{new Date(item.created_at).toLocaleString()}</td><td><code>{item.correlation_id}</code></td></tr>)}</tbody></table>{history?.requests.length === 0 && <p className="empty-state">No reviews in this workspace yet.</p>}</article>
    <div className="two-column"><article className="history-table-wrap"><h2>Sandbox purchase orders</h2>{history?.orders.map((order) => <div className="source-row" key={order.id}><strong>{order.id} / {order.status}</strong><small>{order.sku_id} · {order.quantity} units · {order.supplier_id}</small></div>)}{!history?.orders.length && <p className="empty-state">No local orders have been approved.</p>}</article><article className="history-table-wrap"><h2>Stock adjustments</h2>{history?.adjustments.map((adjustment) => <div className="source-row" key={adjustment.id}><strong>{adjustment.id}</strong><small>{adjustment.sku_id} · {adjustment.previous_on_hand} → {adjustment.new_on_hand}</small></div>)}{!history?.adjustments.length && <p className="empty-state">No stock adjustments have been approved.</p>}</article></div>
    <article className="history-table-wrap"><h2>Audit events</h2>{history?.audit.map((entry, index) => <div className="source-row" key={`${entry.resource}-${index}`}><strong>{entry.action} / {entry.outcome}</strong><code>{entry.resource}</code><small>{entry.correlation_id}</small></div>)}</article>
  </section>
}

function AdminPage({ workspaceId, capabilities, onChanged }: { workspaceId: string; capabilities: Capability[]; onChanged: () => void }) {
  const [states, setStates] = useState<Record<string, boolean>>({})
  const [message, setMessage] = useState('')
  const [metrics, setMetrics] = useState<{ request_count: number; mcp_tool_call_count: number; exporter: string } | null>(null)
  useEffect(() => { let active = true; Promise.all([api<{ capabilities: { name: string; enabled: boolean }[] }>(`/admin/capabilities?workspace_id=${encodeURIComponent(workspaceId)}`), api<typeof metrics>('/telemetry')]).then(([policy, snapshot]) => { if (active) { setStates(Object.fromEntries(policy.capabilities.map((item) => [item.name, item.enabled]))); setMetrics(snapshot) } }).catch((error: unknown) => { if (active) setMessage(errorMessage(error)) }); return () => { active = false } }, [workspaceId])
  return <section className="page"><header className="page-heading"><p className="eyebrow">ADMIN / WORKSPACE POLICY</p><h1>Capability controls</h1><p>Policy is enforced by the host and retail MCP server; telemetry remains local.</p></header>{message && <p role="status">{message}</p>}<div className="metric-strip"><div><strong>{metrics?.request_count ?? '—'}</strong><span>HTTP requests observed</span></div><div><strong>{metrics?.mcp_tool_call_count ?? '—'}</strong><span>MCP calls observed</span></div><div><strong>Local</strong><span>{metrics?.exporter ?? 'Telemetry loading'}</span></div></div><div className="capability-grid">{capabilities.map((item) => <article className="capability-card" key={item.id}><h2>{item.name}</h2><p>{item.description}</p><label className="toggle-row"><input type="checkbox" checked={states[item.name] ?? true} onChange={(event) => { const enabled = event.target.checked; void api(`/admin/capabilities/${item.name}`, { method: 'PATCH', body: { workspace_id: workspaceId, enabled } }).then(() => { setStates((current) => ({ ...current, [item.name]: enabled })); setMessage('Policy updated and audited.'); onChanged() }).catch((error: unknown) => setMessage(errorMessage(error))) }} />Enabled in this workspace</label></article>)}</div></section>
}

export default function App() {
  const [identity, setIdentity] = useState<Identity | null>(null)
  const [identities, setIdentities] = useState<Identity[]>([])
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [workspaceId, setWorkspaceId] = useState('north-store')
  const [skus, setSkus] = useState<RetailSku[]>([])
  const [capabilities, setCapabilities] = useState<Capability[]>([])
  const [failure, setFailure] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [menuOpen, setMenuOpen] = useState(false)
  const location = useLocation()

  async function loadIdentity(token: string) {
    sessionStorage.setItem('retail-demo-token', token)
    const person = await api<Identity>('/session')
    setIdentity(person)
    const options = await api<{ workspaces: Workspace[] }>('/workspaces')
    setWorkspaces(options.workspaces)
    const next = options.workspaces.some((item) => item.id === workspaceId) ? workspaceId : options.workspaces[0]?.id ?? ''
    setWorkspaceId(next)
    const [skuData, capabilityData] = await Promise.all([
      api<{ skus: RetailSku[] }>(`/skus?workspace_id=${encodeURIComponent(next)}`),
      api<{ capabilities: Capability[] }>(`/capabilities?workspace_id=${encodeURIComponent(next)}`),
    ])
    setSkus(skuData.skus); setCapabilities(capabilityData.capabilities)
  }

  useEffect(() => { void (async () => {
    try {
      const people = await api<{ identities: Identity[] }>('/demo-identities')
      setIdentities(people.identities)
      await loadIdentity(sessionStorage.getItem('retail-demo-token') ?? 'demo-manager')
    } catch (error) { setFailure(errorMessage(error)) }
  })() }, [])

  async function selectIdentity(token: string) {
    setFailure('')
    try { await loadIdentity(token) } catch (error) { setFailure(errorMessage(error)) }
  }
  async function selectWorkspace(next: string) {
    setWorkspaceId(next); setFailure('')
    try {
      const [skuData, capabilityData] = await Promise.all([
        api<{ skus: RetailSku[] }>(`/skus?workspace_id=${encodeURIComponent(next)}`),
        api<{ capabilities: Capability[] }>(`/capabilities?workspace_id=${encodeURIComponent(next)}`),
      ])
      setSkus(skuData.skus); setCapabilities(capabilityData.capabilities)
    } catch (error) { setFailure(errorMessage(error)) }
  }
  useEffect(() => { setMenuOpen(false); window.scrollTo({ top: 0 }) }, [location.pathname])
  const selectedWorkspace = workspaces.find((item) => item.id === workspaceId)

  return <div className="app-shell"><Navigation identity={identity} open={menuOpen} onClose={() => setMenuOpen(false)} />
    <main className="main-shell"><header className="topbar"><button className="menu-toggle" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} onClick={() => setMenuOpen((value) => !value)}>{menuOpen ? <X size={20} /> : <Menu size={20} />}</button><div className="current-context"><span className="eyebrow">CURRENT WORKSPACE</span><strong>{selectedWorkspace?.name ?? 'Loading retail workspace'}</strong></div><div className="context-selectors"><label>Demo identity<select aria-label="Demo identity" value={identity ? identities.find((person) => person.id === identity.id)?.token ?? '' : ''} onChange={(event) => void selectIdentity(event.target.value)}>{identities.map((person) => <option key={person.token} value={person.token}>{person.name} - {person.role}</option>)}</select></label><label>Store / channel<select aria-label="Retail workspace" value={workspaceId} onChange={(event) => void selectWorkspace(event.target.value)}>{workspaces.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label></div></header>
      <div className="environment-ribbon"><ShieldCheck size={16} /><span>Fictional retail data · synthetic inventory · approval before write</span><Link to="/knowledge/about">About this project</Link></div>
      {failure && <div className="global-error" role="alert"><CircleAlert size={18} />{failure}<button onClick={() => setFailure('')} aria-label="Dismiss error"><X size={15} /></button></div>}
      <div className="main-content"><Routes>
        <Route path="/" element={<InventoryDashboard skus={skus} workspaceId={workspaceId} onCreated={() => setRefreshKey((value) => value + 1)} refresh={() => setRefreshKey((value) => value + 1)} />} />
        <Route path="/capabilities" element={<CapabilitiesPage items={capabilities} />} />
        <Route path="/history" element={<HistoryPage workspaceId={workspaceId} refreshKey={refreshKey} />} />
        <Route path="/api" element={<ApiExplorer workspaceId={workspaceId} />} />
        <Route path="/knowledge/:topicId" element={<KnowledgeBase />} />
        <Route path="/knowledge" element={<Navigate to="/knowledge/about" replace />} />
        <Route path="/quiz" element={<CheckMyUnderstanding />} />
        <Route path="/admin" element={identity?.role === 'administrator' ? <AdminPage workspaceId={workspaceId} capabilities={capabilities} onChanged={() => void selectWorkspace(workspaceId)} /> : <section className="page"><h1>Administrator access required</h1><p>Choose the synthetic administrator identity to view policy controls.</p></section>} />
        <Route path="*" element={<section className="page"><h1>Page not found</h1><Link to="/">Return to inventory review</Link></section>} />
      </Routes></div>
      <footer><span>RETAIL OPERATIONS COPILOT / CHAPTER 04</span><span>Local sandbox only · approval before write</span><Link to="/api"><FileCode2 size={15} />API docs</Link></footer>
    </main>
  </div>
}
