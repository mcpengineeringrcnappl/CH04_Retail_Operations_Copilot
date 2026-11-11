import { useState } from 'react'
import { Activity, ArrowRight, BookOpen, Braces, Code2, Database, Link as LinkIcon, Network, PackageCheck, ShieldCheck, Store } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { questions, topics } from './knowledge'

const systems = [
  { icon: Store, label: '01 / Workspace', title: 'React + TypeScript', note: 'Store, SKU and action review' },
  { icon: Braces, label: '02 / Host', title: 'Python + FastAPI', note: 'Identity, policy and contracts' },
  { icon: Network, label: '03 / Protocol', title: 'Official MCP SDK', note: 'Tools, resource and prompt' },
  { icon: PackageCheck, label: '04 / Approval', title: 'LangChain + LangGraph', note: 'Read evidence, then stop' },
  { icon: Database, label: '05 / Persistence', title: 'PostgreSQL', note: 'Snapshots, orders and audit' },
  { icon: Activity, label: '06 / Observability', title: 'OpenTelemetry SDK', note: 'HTTP and MCP spans/metrics' },
]

function RetailMap() {
  return <ol className="architecture-map" aria-label="Retail copilot trust and data flow">
    {systems.map(({ icon: Icon, label, title, note }) => <li className="architecture-node" key={label}>
      <span className="architecture-icon"><Icon size={20} aria-hidden /></span><small>{label}</small><strong>{title}</strong><span>{note}</span>
    </li>)}
  </ol>
}

export function KnowledgeBase() {
  const { topicId = 'about' } = useParams()
  const topic = topics.find((item) => item.id === topicId)
  if (!topic) return <section className="page"><h1>Topic not found</h1><Link to="/knowledge/about">About this Project</Link></section>
  return <section className="page knowledge-page">
    <header className="page-heading"><p className="eyebrow">KNOWLEDGE BASE / CHAPTER 04</p><h1>{topic.title}</h1><p>{topic.subtitle}</p></header>
    <nav className="knowledge-tabs" aria-label="Knowledge Base topics">{topics.map((item) => <Link className={item.id === topic.id ? 'selected' : ''} key={item.id} to={`/knowledge/${item.id}`}>{item.title}</Link>)}</nav>
    {topic.id === 'about' && <>
      <div className="about-banner"><div><p className="eyebrow">RETAIL OPERATIONS / HUMAN CONTROL</p><h2>Stock signals.<br /><em>Decisions stay yours.</em></h2><p>Bring SKU availability and supplier constraints into a traceable replenishment review. Approve only the exact action you inspected.</p></div><div className="retail-art" aria-label="Illustration of stocked retail shelves"><span /><span /><span /><span /><span /><span /></div></div>
      <div className="metric-strip"><div><strong>6</strong><span>discovered MCP tools</span></div><div><strong>1</strong><span>SKU inventory resource</span></div><div><strong>2</strong><span>approval-gated writes</span></div></div>
    </>}
    {topic.id === 'architecture' && <><div className="callout"><ShieldCheck size={20} /><p><strong>Decision boundary:</strong> inventory reads are separate from writes. A preview binds SKU, supplier, quantity and reason; only an authorized actor can confirm it.</p></div><RetailMap /></>}
    {topic.id === 'workflow' && <div className="workflow-infographic" aria-label="Retail replenishment review flow">
      {['Inventory lookup', 'Supplier terms', 'Replenishment rule', 'Exact action preview'].map((step, index) => <div className="workflow-step" key={step}><span>0{index + 1}</span><strong>{step}</strong><small>{index < 3 ? 'Read-only MCP context' : 'Approval required before write'}</small></div>)}
      <div className="workflow-output"><ShieldCheck size={19} /><strong>Human decision</strong><span>Approve local sandbox effect or reject without changes</span></div>
    </div>}
    {topic.id === 'code' && <div className="code-map">
      <div className="code-flow"><span>React</span><b>→</b><span>api.py</span><b>→</b><span>retail_agent.py</span><b>→</b><span>mcp_adapter.py</span><b>→</b><span>retail_mcp.py</span><b>→</b><span>store.py</span></div>
      <article className="code-note"><Code2 size={20} /><p><strong>Two separate paths.</strong> The LangGraph host can call read-only MCP tools. Reorder and stock-adjustment tools are invoked only after the backend records an actor-bound, expiring approval snapshot.</p></article>
    </div>}
    {topic.id === 'tools' && <><RetailMap /><div className="tool-version"><Database size={18} /><span>Python dependencies: <code>backend/requirements.lock</code></span><span>React dependencies: <code>frontend/package-lock.json</code></span><span>Compose: PostgreSQL · API · React/nginx</span></div></>}
    {topic.id === 'glossary' && <div className="glossary-banner"><BookOpen size={24} /><div><strong>Retail and MCP terminology</strong><p>A stock level is a source fact; a replenishment rule is an advisory; a preview is a proposed change; an approval is a separate, scoped human decision.</p></div></div>}
    {topic.id === 'api' && <div className="callout"><Braces size={20} /><p>The API Explorer and Swagger render FastAPI's same OpenAPI contract. REST serves the browser; the Python host independently uses MCP.</p><Link className="inline-link" to="/api">Open API Explorer</Link><a className="inline-link" href="/docs" target="_blank" rel="noreferrer">Open Swagger UI</a></div>}
    <div className={topic.id === 'glossary' ? 'glossary-grid' : 'fact-grid'}>
      {topic.facts.map((fact, index) => <article className="fact-item" key={fact.question}><span className="fact-index">{String(index + 1).padStart(2, '0')}</span><div><h2>{fact.question}</h2><p><strong>{fact.answer}</strong></p><p className="muted">{fact.explanation}</p></div></article>)}
    </div>
    {topic.id === 'code' && <article className="source-boundary"><h2>One host agent and one MCP server</h2><p><code>backend/app/retail_agent.py</code> owns the fixed read graph. <code>backend/app/retail_mcp.py</code> owns tools, resource and prompt declarations. <code>backend/app/store.py</code> owns transactional approvals and local effects.</p><Link to="/capabilities">Explore discovered capabilities <ArrowRight size={15} /></Link><Link to="/history"><LinkIcon size={15} />View audit history</Link></article>}
    <Link className="quiz-cta" to="/quiz">Check My Understanding <span>7 questions for this topic →</span></Link>
  </section>
}

export function CheckMyUnderstanding() {
  const [topicId, setTopicId] = useState(topics[0].id)
  const [answers, setAnswers] = useState<Record<string, number>>({})
  const [graded, setGraded] = useState(false)
  const topic = topics.find((item) => item.id === topicId) ?? topics[0]
  const quiz = questions(topic)
  const score = quiz.filter((item) => answers[item.id] === item.answer).length
  return <section className="page quiz-page"><header className="page-heading"><p className="eyebrow">7 TOPICS / 49 QUESTIONS</p><h1>Check My Understanding</h1><p>Seven questions per Knowledge Base topic. Review each explanation before resetting.</p></header>
    <div className="topic-picker" role="group" aria-label="Quiz topic">{topics.map((item) => <button type="button" className={topicId === item.id ? 'selected' : ''} aria-pressed={topicId === item.id} key={item.id} onClick={() => { setTopicId(item.id); setAnswers({}); setGraded(false) }}>{item.title}<small>7 questions</small></button>)}</div>
    <form onSubmit={(event) => { event.preventDefault(); setGraded(true) }}>
      {graded && <div className="score-banner" role="status">Score: {score} / {quiz.length}. Review the explanations below.</div>}
      {quiz.map((item, index) => <fieldset className="quiz-question" key={item.id}><legend><span>Q{index + 1}</span>{item.prompt}</legend>{item.options.map((option, optionIndex) => <label className={`quiz-option ${graded && optionIndex === item.answer ? 'correct' : ''} ${graded && answers[item.id] === optionIndex && optionIndex !== item.answer ? 'incorrect' : ''}`} key={`${item.id}-${optionIndex}`}><input type="radio" name={item.id} required checked={answers[item.id] === optionIndex} disabled={graded} onChange={() => setAnswers((current) => ({ ...current, [item.id]: optionIndex }))} />{option}</label>)}{graded && <p className="quiz-explanation">{item.explanation}</p>}</fieldset>)}
      {!graded ? <button className="primary-button" disabled={Object.keys(answers).length !== quiz.length}>Check answers</button> : <button className="quiet-button" type="button" onClick={() => { setAnswers({}); setGraded(false) }}>Reset questions</button>}
    </form>
  </section>
}
