export interface Workspace { id: string; name: string; region: string }
export interface Identity { token: string; id: string; name: string; role: string; workspaces: string[] }
export interface Source { provider: string; label: string; uri: string; updated_at: string; classification: string }
export interface RetailSku {
  id: string; name: string; category: string; workspace_id: string; location: string
  on_hand: number; reserved: number; available: number; reorder_point: number; target_stock: number
  unit_cost_cents: number; currency: 'USD'
}
export interface Supplier { id: string; name: string; lead_time_days: number; minimum_order_units: number; source: Source }
export interface Recommendation {
  sku: RetailSku; supplier: Supplier; priority: 'monitor' | 'review' | 'replenish'
  suggested_reorder_units: number; rationale: string[]; sources: Source[]; workflow_steps: string[]
  protocol_version: string; template_version: string; limitations: string
}
export interface Invocation { method: string; outcome: string; duration_ms: number; protocol: string; correlation_id: string }
export interface RetailRequest {
  id: string; actor: string; workspace_id: string; status: 'completed' | 'failed'
  payload: { workspace_id: string; sku_id: string; question: string }
  result: Recommendation | null; error: { category: string; message: string; retryable: boolean } | null
  created_at: string; correlation_id: string; invocations: Invocation[]
}
export interface Capability {
  id: string; name: string; kind: 'tool' | 'resource' | 'prompt'; description: string
  input_schema: Record<string, unknown>; uri: string | null; side_effect: boolean; owner: string; protocol_version: string
}
export interface Approval {
  id: string; request_id: string; actor: string; workspace_id: string; snapshot: Record<string, unknown>
  status: string; created_at: string; expires_at: string; explanation: string
}
export interface History {
  requests: { id: string; status: string; sku_id: string; created_at: string; correlation_id: string }[]
  approvals: { id: string; request_id: string; status: string; created_at: string; snapshot: Record<string, unknown> }[]
  orders: { id: string; sku_id: string; quantity: number; supplier_id: string; status: string; created_at: string }[]
  adjustments: { id: string; sku_id: string; quantity_delta: number; previous_on_hand: number; new_on_hand: number; created_at: string }[]
  audit: { action: string; resource: string; outcome: string; correlation_id: string; created_at: string }[]
}

export class ApiError extends Error {
  status: number
  category: string
  correlationId: string
  retryable: boolean
  constructor(status: number, detail: Record<string, unknown>) {
    const body = typeof detail.error === 'object' && detail.error !== null ? detail.error as Record<string, unknown> : detail
    super(typeof body.message === 'string' ? body.message : 'The API request could not be completed.')
    this.status = status
    this.category = typeof body.category === 'string' ? body.category : 'request_failed'
    this.correlationId = typeof body.correlation_id === 'string' ? body.correlation_id : ''
    this.retryable = body.retryable === true
  }
}

export async function api<T>(path: string, options: { method?: string; body?: unknown; headers?: Record<string, string>; signal?: AbortSignal } = {}): Promise<T> {
  const method = options.method ?? 'GET'
  const headers: Record<string, string> = {
    Authorization: `Bearer ${sessionStorage.getItem('retail-demo-token') ?? 'demo-manager'}`,
    ...options.headers,
  }
  if (method !== 'GET' && method !== 'HEAD') headers['X-Requested-With'] = 'retail-copilot'
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
    signal: options.signal,
    cache: 'no-store',
  })
  const value = await response.json().catch(() => ({})) as Record<string, unknown>
  if (!response.ok) throw new ApiError(response.status, value)
  return value as T
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return `${error.category}: ${error.message}${error.correlationId ? ` (trace ${error.correlationId})` : ''}`
  return error instanceof Error ? error.message : 'Unexpected request failure.'
}
