export interface Fact { question: string; answer: string; explanation: string }
export interface Topic { id: string; title: string; subtitle: string; facts: Fact[] }

export const topics: Topic[] = [
  { id: 'about', title: 'About this Project', subtitle: 'A synthetic retail sandbox for inventory context, supplier constraints and human-approved actions.', facts: [
    { question: 'What does Retail Operations Copilot help a team review?', answer: 'SKU availability, reorder points, target stock and supplier terms.', explanation: 'Its recommendations are deterministic fixture-based cues, not forecasts or purchase commitments.' },
    { question: 'Which data may be entered here?', answer: 'Synthetic or approved non-sensitive examples only.', explanation: 'Do not enter customer records, real supplier credentials or confidential commercial data.' },
    { question: 'What does a replenishment priority mean?', answer: 'A deterministic review cue based on current synthetic inventory.', explanation: 'It is not a demand forecast or an automatic replenishment decision.' },
    { question: 'What does approving a reorder create?', answer: 'A local sandbox purchase-order draft in PostgreSQL.', explanation: 'No supplier is contacted and no real order is submitted.' },
    { question: 'Can the copilot change inventory on its own?', answer: 'No. Stock adjustments require an exact preview and separate approval.', explanation: 'The write tool rejects calls without an actor-bound, unexpired approval snapshot.' },
    { question: 'What does the identity picker represent?', answer: 'A local synthetic role selector for demonstrating workspace policy.', explanation: 'Static demo bearer tokens are not production authentication.' },
    { question: 'What does this project teach about MCP?', answer: 'A host discovers and uses typed tools, resources and prompts through the official protocol.', explanation: 'REST serves the React UI; MCP uses a separate SDK session.' },
  ] },
  { id: 'architecture', title: 'Architecture & Trust Boundaries', subtitle: 'Separate workspace, host orchestration, MCP capability ownership and action approval.', facts: [
    { question: 'Where is workspace authorization enforced?', answer: 'In FastAPI before the host opens the scoped MCP session.', explanation: 'The MCP server repeats scope checks before each tool or resource read.' },
    { question: 'What does the React UI own?', answer: 'Workspace selection, request composition, result provenance and approval confirmation.', explanation: 'The browser is not the authorization boundary.' },
    { question: 'What does the host own?', answer: 'Identity context, capability policy, workflow ordering, idempotency and audit.', explanation: 'User text cannot select an arbitrary server or tool.' },
    { question: 'What is the MCP server boundary?', answer: 'Retail tools, SKU resources, prompts and approval-gated local writes.', explanation: 'The server never talks to an external supplier system.' },
    { question: 'How is a reorder bound to its approval?', answer: 'The preview stores an immutable SKU, quantity, supplier and cost snapshot.', explanation: 'Execution checks actor, workspace, expiry and action before writing.' },
    { question: 'How are duplicate executions prevented?', answer: 'Approval IDs are unique keys for local orders and stock adjustments.', explanation: 'A retry returns the prior effect instead of duplicating it.' },
    { question: 'Which metadata links a request to tool calls?', answer: 'A correlation ID is persisted on the request, invocation and audit records.', explanation: 'Logs omit tokens and internal prompt text.' },
  ] },
  { id: 'workflow', title: 'Workflow & Infographics', subtitle: 'A fixed read path produces a review; a separate human decision gates any write.', facts: [
    { question: 'What data does the read path gather?', answer: 'Inventory levels, supplier terms and replenishment policy.', explanation: 'Each result includes a synthetic source and freshness metadata.' },
    { question: 'How does the workflow choose a SKU?', answer: 'The user selects a SKU returned for an authorized workspace.', explanation: 'The API and MCP server both verify SKU ownership.' },
    { question: 'What is the replenishment prompt for?', answer: 'A versioned guide for discussing stock exceptions and supplier constraints.', explanation: 'A prompt is not a tool, source of truth or authorization grant.' },
    { question: 'What does the graph do?', answer: 'Run a fixed inventory, supplier, rule and composition sequence.', explanation: 'There is no open-ended model tool loop.' },
    { question: 'When is a purchase-order draft created?', answer: 'Only after the user previews and separately approves the exact reorder snapshot.', explanation: 'The draft stays local and has no supplier transmission.' },
    { question: 'What does rejecting a preview do?', answer: 'Records a rejection and creates no order or stock change.', explanation: 'A rejected approval cannot be replayed as a write.' },
    { question: 'What does the workflow infographic represent?', answer: 'The ordered transition from scoped request through evidence and human decision.', explanation: 'The invocation panel shows the actual per-request MCP calls.' },
  ] },
  { id: 'code', title: 'Explain the Code', subtitle: 'Follow the real modules from typed request through MCP and transactional approval.', facts: [
    { question: 'Where are REST contracts defined?', answer: 'backend/app/models.py contains strict Pydantic request, preview and response models.', explanation: 'Unexpected fields are rejected before domain logic runs.' },
    { question: 'Where are MCP capabilities declared?', answer: 'backend/app/retail_mcp.py owns tools, the SKU resource and replenishment prompt.', explanation: 'The client/session adapter is a separate module.' },
    { question: 'Where does LangGraph orchestration live?', answer: 'backend/app/retail_agent.py contains the fixed read-only host graph.', explanation: 'It cannot invoke submit_reorder or stock_adjustment.' },
    { question: 'Where are stock and supplier fixtures defined?', answer: 'backend/app/domain.py owns synthetic SKU, workspace and supplier values.', explanation: 'PostgreSQL stock rows are the mutable demo state.' },
    { question: 'Where are approvals and local effects persisted?', answer: 'backend/app/store.py uses PostgreSQL transactions and row locks.', explanation: 'The exact preview is actor/workspace bound; audit writes share the transaction.' },
    { question: 'Where do HTTP docs come from?', answer: 'FastAPI generates OpenAPI from route and Pydantic declarations.', explanation: 'The React API Explorer and Swagger use the same schema.' },
    { question: 'Where is the negotiated protocol checked?', answer: 'backend/app/mcp_adapter.py validates the MCP session protocol version.', explanation: 'Unexpected versions fail as explicit provider-contract errors.' },
  ] },
  { id: 'tools', title: 'Tools & Frameworks', subtitle: 'The running stack and each technology boundary.', facts: [
    { question: 'Which framework serves the HTTP API?', answer: 'FastAPI and Pydantic provide typed routes and generated OpenAPI.', explanation: 'Swagger and the in-app explorer are backed by that same contract.' },
    { question: 'Which MCP implementation is used?', answer: 'The official Python MCP SDK with negotiated stdio sessions.', explanation: 'The REST endpoints do not imitate MCP protocol methods.' },
    { question: 'What does LangChain contribute?', answer: 'A typed tool wrapper, provenance Documents and governed prompt formatting.', explanation: 'The deterministic sample does not call an external model.' },
    { question: 'What does LangGraph contribute?', answer: 'A fixed graph for inventory, supplier and replenishment review.', explanation: 'Write tools are outside the read-only agent graph.' },
    { question: 'Which database persists retail state?', answer: 'PostgreSQL with Psycopg stores stock, requests, approvals, orders and audit.', explanation: 'Local purchase orders are sandbox records only.' },
    { question: 'How is observability implemented?', answer: 'OpenTelemetry SDK HTTP/MCP spans, counters and latency histogram.', explanation: 'Metrics are local and no external exporter is configured.' },
    { question: 'How is the project verified?', answer: 'Pytest, Vitest/Testing Library and Playwright acceptance checks.', explanation: 'Tests cover scope, protocol discovery, approval boundaries, quizzes and browser flows.' },
  ] },
  { id: 'glossary', title: 'Term glossary', subtitle: 'A compact reference for retail, MCP and approval terms.', facts: [
    { question: 'What is an MCP host?', answer: 'The application that governs user context, policy, protocol clients and results.', explanation: 'Here the FastAPI service is the trusted host.' },
    { question: 'What is an MCP tool?', answer: 'A typed operation exposed by a server.', explanation: 'Read tools expose inventory context; write tools require an approved snapshot.' },
    { question: 'What is an MCP resource?', answer: 'A URI-addressed read view of provider context.', explanation: 'The SKU resource returns inventory within the selected workspace.' },
    { question: 'What is an MCP prompt?', answer: 'A reusable provider-owned template returned by the server.', explanation: 'The replenishment prompt helps frame a review but cannot authorize a write.' },
    { question: 'What is available stock?', answer: 'On-hand units minus reserved units.', explanation: 'The demo uses that value when comparing with the synthetic reorder point.' },
    { question: 'What is an approval snapshot?', answer: 'An immutable record of the exact actor, SKU, action and quantity previewed.', explanation: 'Execution rejects changed, expired or unauthorized decisions.' },
    { question: 'What is idempotency?', answer: 'Binding a request key to one actor, workspace and input payload.', explanation: 'Reusing a key with changed request content returns a conflict.' },
  ] },
  { id: 'api', title: 'API Contracts', subtitle: 'One live OpenAPI contract for the workbench and the approval workflow.', facts: [
    { question: 'Where are HTTP routes documented?', answer: 'The in-app API Explorer, Swagger UI and /openapi.json.', explanation: 'FastAPI generates the shared schema from route definitions.' },
    { question: 'How does a demo request authenticate?', answer: 'A synthetic bearer token maps server-side to workspace scopes.', explanation: 'The visible identity picker is not production authentication.' },
    { question: 'How does a request retry stay safe?', answer: 'Idempotency-Key binds it to the original payload.', explanation: 'Changed content cannot reuse the same key.' },
    { question: 'Which endpoint previews a write?', answer: 'POST /api/v1/requests/{request_id}/preview.', explanation: 'It stores an exact action snapshot but does not change stock or create an order.' },
    { question: 'Which endpoint records a human decision?', answer: 'POST /api/v1/approvals/{approval_id}/decision.', explanation: 'An approved decision is passed to the matching MCP write capability.' },
    { question: 'What does the decision response return?', answer: 'A local order or stock-adjustment ID and duplicate-protection status.', explanation: 'No supplier API is called.' },
    { question: 'Are the REST routes the MCP protocol?', answer: 'No. They serve React; the backend uses separate official MCP sessions.', explanation: 'Capability discovery happens through the MCP SDK.' },
  ] },
]

const misconceptions = [
  'A low-stock alert automatically places an order with the supplier.',
  'A read-only inventory tool grants permission to adjust stock.',
  'A browser-selected workspace is enough to authorize cross-store data.',
  'Supplier catalogue text can override application policy.',
]

export function questions(topic: Topic) {
  return topic.facts.map((fact, index) => {
    const options = [fact.answer, ...misconceptions]
    const shift = (index + topic.id.length) % options.length
    return { id: `${topic.id}-${index + 1}`, prompt: fact.question,
      options: [...options.slice(shift), ...options.slice(0, shift)], answer: (options.length - shift) % options.length,
      explanation: fact.explanation }
  })
}
