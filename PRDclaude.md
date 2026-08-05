# FileFlow v2.0 — Multi-Agent Dispute Resolution System

## Product Requirements Document (PRD)

**Version:** 2.0  
**Date:** 2026-08-05  
**Author:** AI Research & Design  
**Status:** Draft for Review  

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement](#2-problem-statement)
3. [Business Context](#3-business-context)
4. [Current Architecture Analysis](#4-current-architecture-analysis)
5. [Industry Research Findings](#5-industry-research-findings)
6. [Proposed Enhanced Architecture (v2.0)](#6-proposed-enhanced-architecture-v20)
7. [Agent Specifications](#7-agent-specifications)
8. [Handoff Protocols](#8-handoff-protocols)
9. [Evaluation Framework](#9-evaluation-framework)
10. [Implementation Roadmap](#10-implementation-roadmap)
11. [Risk Assessment](#11-risk-assessment)

---

## 1. Executive Summary

FileFlow v1.0 là hệ thống multi-agent cho e-commerce dispute resolution đã chạy thành công 50/50 cases với deterministic business logic. Tuy nhiên, kiến trúc hiện tại còn một số hạn chế về parallelism, error recovery, và explainability. PRD này đề xuất phiên bản v2.0 với các cải tiến dựa trên nghiên cứu industry 2026.

**Key Improvements:**
- Parallel fan-out execution cho 3 investigative agents
- Critic-repair loop cho policy decision validation
- Structured handoffs với Pydantic schemas
- Human escalation gate cho ambiguous cases
- Enhanced audit trail cho compliance

---

## 2. Problem Statement

### 2.1 The Challenge

Global chargeback volumes sẽ đạt **359 triệu transactions/năm** vào 2029, tăng 37% so với 2025. E-commerce dispute resolution yêu cầu:

- Xử lý đa nguồn dữ liệu (orders, payments, delivery, sellers)
- Áp dụng business rules phức tạp
- Đưa ra quyết định có thể giải thích được
- Đảm bảo auditability cho regulatory compliance

### 2.2 Current Pain Points

| Pain Point | Impact |
|------------|--------|
| Sequential agent execution | Latency cao, throughput thấp |
| No error recovery | Một agent fail = cả case fail |
| Limited explainability | Khó debug, khó audit |
| No escalation path | Mọi case được xử lý tự động |
| LLM as passive reviewer | Chưa tận dụng được reasoning capability |

---

## 3. Business Context

### 3.1 Dataset

Brazilian E-Commerce Public Dataset by Olist với 9 CSV files:
- `olist_orders_dataset.csv` — trạng thái đơn hàng
- `olist_order_items_dataset.csv` — items và sellers
- `olist_order_payments_dataset.csv` — payment transactions
- `olist_sellers_dataset.csv` — seller information

### 3.2 Dispute Types (EC_POLICY_V1)

| Primary Issue | Condition | Responsible Party | Refund | Action |
|--------------|-----------|-------------------|--------|--------|
| `canceled_order_paid` | order_status = canceled + payment > 0 | platform | Full payment | issue_full_refund |
| `unavailable_order_paid` | order_status = unavailable + payment > 0 | platform | Full payment | issue_full_refund |
| `late_delivery_seller` | Delivered late + carrier handoff > shipping_limit | seller | Freight only | refund_freight |
| `late_delivery_logistics` | Delivered late + carrier NOT responsible | logistics | Freight only | refund_freight |
| `valid_split_payment` | 2+ payments reconciled within 0.10 BRL | None | 0 | explain_valid_split_payment |
| `unsupported_late_claim` | Delivered on time + payment reconciled | None | 0 | reject_late_refund |

### 3.3 Success Metrics

| Metric | Target | Current v1.0 |
|--------|--------|--------------|
| Accuracy (primary_issue) | > 95% | ~100% (deterministic) |
| Latency per case | < 500ms | ~20ms (v1.0, LLM off) |
| Throughput (50 cases) | < 5s | ~1s |
| Audit coverage | 100% | 70% (no reasoning trace) |
| Escalation accuracy | > 90% | N/A (no escalation) |

---

## 4. Current Architecture Analysis

### 4.1 v1.0 Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                     INPUT GATEWAY                                 │
│                    EC_001.json → EC_050.json                    │
└─────────────────────────────┬────────────────────────────────────┘
                              │ CaseRequest
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│                      COORDINATOR                                 │
│  1. OrderSellerAgent.run() ────────→ AgentFinding                │
│  2. DeliveryAgent.run()   ────────→ AgentFinding                 │
│  3. PaymentAgent.run()    ────────→ AgentFinding                 │
│  4. PolicyAgent.run()     ───────→ PolicyDecision               │
│  5. Assemble output JSON                                      │
│  6. VerifierAgent.run()  ────────→ validated output             │
└──────────────────────────────────────────────────────────────────┘
```

### 4.2 Strengths of v1.0

1. **Deterministic business logic** — Tất cả rules, tính tiền, so sánh ngày đều bằng Python thuần. Reproducible, testable.
2. **LLM chỉ là reviewer** — Tránh hallucination, model chỉ verify structured facts.
3. **Separation of concerns** — Mỗi agent một domain, không overlap.
4. **Verification gate** — Đảm bảo output đúng schema trước khi ghi file.
5. **Full test coverage** — Unit test cover đủ 6 policy paths.

### 4.3 Limitations of v1.0

| Limitation | Severity | Impact |
|------------|----------|--------|
| Sequential execution | Medium | Latency cao gấp 3 lần so với parallel |
| No retry/loop | Medium | Một lỗi nhỏ = case fail hoàn toàn |
| No reasoning trace | Low | Khó debug LLM review |
| No escalation | Low | Mọi case được xử lý tự động |
| Handoff as Python objects | Low | Không có schema versioning |

---

## 5. Industry Research Findings

### 5.1 2026 Industry Patterns

Research từ TechAhead, VARA.ai, Digital Applied cho thấy 5 patterns phổ biến trong multi-agent orchestration 2026:

| Pattern | Best For | Framework Support |
|---------|----------|-------------------|
| **Supervisor** | Hierarchical delegation | Claude SDK, LangGraph, OpenAI Agents SDK |
| **Fan-out** | Parallel independent tasks | All frameworks |
| **Pipeline** | Sequential dependent stages | LangGraph, CrewAI |
| **Debate** | Multi-perspective validation (~2.5x cost) | LangGraph |
| **Swarm** | 100-300 agents dynamic coordination | Kimi K2.6 |

**Key Finding:** Supervisor pattern là 2026 default vì:
- Native framework support rộng nhất
- Failure mode rõ ràng (over-delegation)
- Dễ debug và maintain

### 5.2 VARA.ai Architecture (Reference)

VARA.ai — multi-agent customer support platform với Neo4j policy knowledge graph:

```
Email → Classifier → Extractor → Verifier → Adjudicator → Decision
                    ↓
              Neo4j Policy Graph
```

Key innovations:
- **Critic Agent** — Validates extraction quality
- **Adjudicator Agent** — Traverses policy graph để đưa ra quyết định
- **Full reasoning trace** — Mỗi quyết định có citation đến policy rule

### 5.3 Visa Production Deployment (2026)

Visa đã launch 6 AI-powered dispute tools trong April 2026:
- **Dispute Intelligence** — Predictive AI để prioritize case reviews
- **Dispute Doc Analyzer** — Extract và structure merchant evidence

Scale: 106 triệu disputes/năm, 35% tăng trưởng từ 2019.

### 5.4 Key Best Practices from Research

1. **Explicit handoff contracts** — JSON schemas cho mỗi transfer, không raw text
2. **Loop detection** — Max handoff limits để prevent infinite loops
3. **Per-stage validation** — Validate output trước khi next agent nhận
4. **Escalation calibration** — Threshold phải được calibrate với historical data
5. **State isolation** — Mỗi case có isolated state context

---

## 6. Proposed Enhanced Architecture (v2.0)

### 6.1 High-Level Overview

```mermaid
flowchart TD
    subgraph Input["INPUT GATEWAY"]
        I[EC_*.json]
    end
    
    subgraph SupervisorLayer["SUPERVISOR LAYER"]
        S[Orchestrator]
        G[GuardRail]
    end
    
    subgraph ParallelLayer["PARALLEL FAN-OUT"]
        O[OrderSellerAgent]
        D[DeliveryAgent]
        P[PaymentAgent]
    end
    
    subgraph DecisionLayer["DECISION LAYER"]
        PO[PolicyAgent]
        CR[CriticAgent]
        RP[RepairLoop]
    end
    
    subgraph VerificationLayer["VERIFICATION GATE"]
        V[VerifierAgent]
        EG[EscalationGate]
        HE[Human Escalation]
    end
    
    subgraph Output["OUTPUT GATEWAY"]
        O2[EC_*.json]
        T[trace.jsonl]
        A[audit.jsonl]
    end
    
    I --> S
    S --> G
    G -->|Guard Pass| O
    G -->|Guard Pass| D
    G -->|Guard Pass| P
    O & D & P -->|AgentFinding| S
    S -->|3 Findings| PO
    PO -->|PolicyDecision| CR
    CR -->|Valid| V
    CR -->|Invalid + retry < 3| RP
    RP --> PO
    V -->|Pass| O2
    V -->|Fail + ambiguity > threshold| EG
    EG -->|High| HE
    EG -->|Low| O2
    S --> T
    S --> A
```

### 6.2 Key Changes from v1.0

| Feature | v1.0 | v2.0 | Benefit |
|---------|------|------|---------|
| Agent Execution | Sequential | Parallel fan-out | 3x faster |
| Handoff Format | Python objects | Pydantic schemas | Version control, validation |
| Error Recovery | None | 3x retry + repair | Resilience |
| Reasoning Trace | Basic | Full chain-of-thought | Better audit |
| Escalation | None | Confidence-based | Safety net |
| Audit Trail | trace.jsonl only | trace + audit | Compliance |

### 6.3 Data Flow

```
1. CaseRequest (input)
   ↓
2. GuardRail.check(case)
   ↓
3. PARALLEL:
   ├── OrderSellerAgent.investigate(order_id) → OrderFinding
   ├── DeliveryAgent.investigate(order_id) → DeliveryFinding
   └── PaymentAgent.reconcile(order_id) → PaymentFinding
   ↓
4. HandoffPayload(trace_id, findings[])
   ↓
5. PolicyAgent.adjudicate(findings) → PolicyDecision
   ↓
6. CriticAgent.validate(decision) → ValidationResult
   ├── If Invalid + retry < 3 → RepairLoop → goto 5
   └── If Valid → continue
   ↓
7. VerifierAgent.verify(output)
   ↓
8. EscalationGate.evaluate(output)
   ├── If ambiguous → HumanEscalation
   └── If clear → write output
   ↓
9. Output + trace + audit
```

---

## 7. Agent Specifications

### 7.1 Orchestrator (Supervisor Agent)

**Role:** Top-level coordinator, không làm business logic

**Responsibilities:**
- Parse CaseRequest từ input
- Validate input format
- Dispatch parallel tasks
- Aggregate results
- Handle escalation decisions

**Tools:**
- ThreadPoolExecutor cho parallel dispatch
- State store cho case context

**Output Schema:**
```python
class OrchestratorOutput(BaseModel):
    case_id: str
    status: Literal["resolved", "escalated", "failed"]
    findings: List[AgentFinding]
    decision: Optional[PolicyDecision]
    escalation_reason: Optional[str]
    trace_id: str
```

### 7.2 OrderSellerAgent (Investigative Agent)

**Role:** Read-only data retrieval

**Data Access:**
- `olist_orders_dataset.csv` — order status, timestamps
- `olist_order_items_dataset.csv` — items, prices, sellers
- `olist_sellers_dataset.csv` — seller validation

**Responsibilities:**
- Lấy order status
- Tính item_total và freight_total
- Validate seller IDs
- Build entity IDs và evidence IDs

**Output Schema:**
```python
class OrderFinding(BaseModel):
    agent: Literal["order_seller_investigator"]
    case_id: str
    order_id: str
    order_status: str
    item_total_brl: float
    freight_total_brl: float
    seller_ids: List[str]
    item_ids: List[str]
    warnings: List[str]
    model_review: Optional[ModelReview]
```

### 7.3 DeliveryAgent (Investigative Agent)

**Role:** Delivery timing analysis

**Data Access:**
- `olist_orders_dataset.csv` — delivery timestamps
- `olist_order_items_dataset.csv` — shipping limits

**Responsibilities:**
- Compare delivered vs estimated dates
- Check carrier handoff timing
- Identify violated sellers (handoff > shipping_limit)
- Classify responsibility: seller vs logistics

**Output Schema:**
```python
class DeliveryFinding(BaseModel):
    agent: Literal["delivery_investigator"]
    case_id: str
    delivered_after_estimate: Optional[bool]
    violated_item_ids: List[str]
    late_seller_ids: List[str]
    carrier_responsible: bool
    warnings: List[str]
    model_review: Optional[ModelReview]
```

### 7.4 PaymentAgent (Investigative Agent)

**Role:** Payment reconciliation

**Data Access:**
- `olist_order_payments_dataset.csv` — payment rows
- Items total từ OrderSellerAgent (via context)

**Responsibilities:**
- Sum all payment values
- Compare vs expected (items + freight)
- Check reconciliation within 0.10 BRL
- Identify payment type và installments

**Output Schema:**
```python
class PaymentFinding(BaseModel):
    agent: Literal["payment_reconciliation"]
    case_id: str
    payment_total_brl: float
    payment_rows: List[PaymentRow]
    expected_total_brl: float
    difference_brl: float
    reconciled: bool
    model_review: Optional[ModelReview]
```

### 7.5 PolicyAgent (Decision Agent)

**Role:** Apply business rules to produce decision

**Input:** 3 findings từ investigative agents

**Responsibilities:**
- Apply EC_POLICY_V1 rules theo priority
- Calculate refund amount
- Assign responsible parties
- Generate root cause code

**Business Logic (Priority Order):**
```python
RULES = [
    ("canceled_order_paid", lambda f: f.order.status == "canceled" and f.payment.total > 0),
    ("unavailable_order_paid", lambda f: f.order.status == "unavailable" and f.payment.total > 0),
    ("late_delivery_seller", lambda f: f.delivery.late and f.delivery.late_seller_ids),
    ("late_delivery_logistics", lambda f: f.delivery.late and not f.delivery.late_seller_ids),
    ("valid_split_payment", lambda f: f.payment.count >= 2 and f.payment.reconciled),
    ("unsupported_late_claim", lambda f: not f.delivery.late and f.payment.reconciled),
]
```

**Output Schema:**
```python
class PolicyDecision(BaseModel):
    primary_issue: str
    cause_code: str
    case_status: Literal["action_required", "no_action"]
    confidence: float
    responsible_parties: List[ResponsibleParty]
    recommended_refund_brl: float
    actions: List[str]
    reasoning_chain: str  # NEW: chain-of-thought trace
```

### 7.6 CriticAgent (Validation Agent)

**Role:** Validate PolicyAgent output against rules

**Responsibilities:**
- Check if decision matches any policy rule
- Validate refund calculation
- Check responsible party assignment
- Identify ambiguities

**Validation Rules:**
```python
VALIDATIONS = [
    "primary_issue in ISSUE_RULES",
    "refund matches rule definition",
    "responsible_party matches issue type",
    "confidence in [0, 1]",
    "reasoning_chain present and coherent",
]
```

**Output Schema:**
```python
class ValidationResult(BaseModel):
    valid: bool
    errors: List[str]
    warnings: List[str]
    ambiguity_score: float  # 0.0 - 1.0
    retry_count: int
```

### 7.7 VerifierAgent (Gatekeeper Agent)

**Role:** Final schema và business logic validation

**Responsibilities:**
- Validate output schema
- Validate entity IDs against repository
- Validate financial totals
- Validate evidence IDs
- Check limits (5 entities, 10 evidence, etc.)

**Validation Checks:**
```python
SCHEMA_CHECKS = [
    "top-level keys match",
    "case_id matches input",
    "entity_ids exist in CSV",
    "financial totals match",
    "refund matches issue type",
    "evidence_ids are valid",
    "limits not exceeded",
]
```

### 7.8 EscalationGate (Decision Router)

**Role:** Route to human review when needed

**Escalation Triggers:**
```python
ESCALATION_RULES = [
    ("confidence_low", lambda d: d.confidence < 0.7),
    ("ambiguity_high", lambda r: r.ambiguity_score > 0.5),
    ("conflicting_evidence", lambda f: check_conflicts(f)),
    ("multiple_retries", lambda r: r.retry_count >= 3),
]
```

**Output Schema:**
```python
class EscalationDecision(BaseModel):
    action: Literal["auto_approve", "auto_reject", "human_review"]
    confidence: float
    reason: str
    priority: Literal["low", "medium", "high"]
```

---

## 8. Handoff Protocols

### 8.1 HandoffPayload Schema

Every agent-to-agent transfer uses a structured payload:

```python
class HandoffPayload(BaseModel):
    schema_version: str = "2.0"
    trace_id: str
    timestamp: datetime
    sender: str
    recipient: str
    payload_type: str
    payload: dict
    validation_status: ValidationStatus
    retry_count: int = 0
```

### 8.2 Handoff Flow

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant O as OrderSellerAgent
    participant D as DeliveryAgent
    participant P as PaymentAgent
    participant PO as PolicyAgent
    
    C->>O: HandoffPayload(case, trace_id)
    C->>D: HandoffPayload(case, trace_id)
    C->>P: HandoffPayload(case, trace_id)
    
    par Parallel Execution
        O->>O: Investigate order
        D->>D: Analyze delivery
        P->>P: Reconcile payment
    end
    
    O-->>C: OrderFinding
    D-->>C: DeliveryFinding
    P-->>C: PaymentFinding
    
    C->>PO: HandoffPayload(findings[], trace_id)
    PO-->>C: PolicyDecision
```

### 8.3 Error Handling

| Error Type | Handling Strategy |
|------------|-------------------|
| Agent timeout | Retry 2x, then escalate |
| Invalid payload | Reject + log + retry from sender |
| Validation fail | Retry with repair prompt |
| 3x validation fail | Escalate to human |
| Data missing | Log warning + proceed with partial |

### 8.4 Retry Configuration

```python
RETRY_CONFIG = {
    "max_retries": 3,
    "backoff_multiplier": 2,
    "initial_delay_ms": 100,
    "timeout_per_agent_ms": 5000,
}
```

---

## 9. Evaluation Framework

### 9.1 Classification Metrics

For primary_issue classification:

| Metric | Formula | Target |
|--------|---------|--------|
| Accuracy | (TP + TN) / Total | > 98% |
| Macro-F1 | 2 * P * R / (P + R), averaged | > 0.95 |
| Precision | TP / (TP + FP) | > 0.98 |
| Recall | TP / (TP + FN) | > 0.95 |

### 9.2 Financial Metrics

| Metric | Formula | Target |
|--------|---------|--------|
| Refund Accuracy | |refund - expected| < 0.01 | 100% |
| Entity ID Accuracy | All IDs valid | 100% |
| Evidence ID Accuracy | All evidence IDs valid | 100% |

### 9.3 System Metrics

| Metric | Target |
|--------|--------|
| Latency per case | < 500ms (LLM off), < 5s (LLM on) |
| Throughput (50 cases) | < 10s total |
| Escalation accuracy | > 90% |
| Error rate | < 1% |
| Audit coverage | 100% |

### 9.4 Evaluation Tests

```python
class TestSuite:
    def test_all_policy_paths():
        """Verify all 6 policy paths produce correct output."""
        
    def test_parallel_execution():
        """Verify 3 agents run concurrently."""
        
    def test_critic_repair_loop():
        """Verify invalid decisions are retried."""
        
    def test_escalation_triggers():
        """Verify ambiguous cases escalate correctly."""
        
    def test_audit_trail_completeness():
        """Verify all agent actions are logged."""
        
    def test_schema_validation():
        """Verify all outputs match schema."""
```

---

## 10. Implementation Roadmap

### Phase 1: Parallel Execution (Week 1)

**Goal:** Reduce latency through parallel fan-out

**Tasks:**
1. Refactor Coordinator to use ThreadPoolExecutor
2. Run 3 investigative agents in parallel
3. Update trace to show parallel execution
4. Benchmark latency improvement

**Deliverables:**
- `coordinator_v2.py` with parallel dispatch
- Updated `trace.jsonl` format
- Benchmark results

### Phase 2: Structured Handoffs (Week 2)

**Goal:** Add type safety and versioning to handoffs

**Tasks:**
1. Define Pydantic schemas for all handoffs
2. Add schema validation on receive
3. Implement handoff versioning
4. Add schema evolution support

**Deliverables:**
- `schemas.py` with all payload schemas
- Handoff validation middleware
- Schema migration guide

### Phase 3: Critic-Repair Loop (Week 3)

**Goal:** Add self-healing for invalid decisions

**Tasks:**
1. Implement CriticAgent validation logic
2. Build repair prompt generation
3. Add retry counter and backoff
4. Test repair scenarios

**Deliverables:**
- `critic_agent.py`
- Repair prompt templates
- Retry mechanism

### Phase 4: Escalation Gate (Week 4)

**Goal:** Add safety net for ambiguous cases

**Tasks:**
1. Define escalation triggers
2. Implement EscalationGate logic
3. Add human review queue (file-based)
4. Test escalation accuracy

**Deliverables:**
- `escalation_gate.py`
- Human review workflow
- Escalation metrics

### Phase 5: Enhanced Audit (Week 5)

**Goal:** Meet compliance requirements

**Tasks:**
1. Add reasoning chain to all LLM calls
2. Implement `audit.jsonl` format
3. Add audit log aggregation
4. Compliance documentation

**Deliverables:**
- `audit.jsonl` with full reasoning trace
- Compliance documentation
- Audit query utilities

---

## 11. Risk Assessment

### 11.1 Technical Risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Parallel execution race conditions | Low | Medium | State isolation per case |
| LLM hallucination in reasoning | Medium | High | Deterministic rules + guard rails |
| Retry loop infinite | Low | High | Max retry counter |
| Schema evolution breaking changes | Medium | Medium | Versioning + backward compatibility |

### 11.2 Operational Risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Over-escalation flooding human queue | Medium | Medium | Calibrate thresholds with historical data |
| Under-escalation missing bad decisions | Low | High | Conservative defaults + monitoring |
| Latency regression from parallel overhead | Low | Low | Benchmark before/after |

### 11.3 Compliance Risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Incomplete audit trail | Low | High | Automated audit validation |
| Biased decision making | Medium | High | Diverse training data + review |
| Explainability gaps | Medium | Medium | Full reasoning chain trace |

---

## Appendix A: Glossary

| Term | Definition |
|------|------------|
| **Agent** | Autonomous unit that performs specific task |
| **Handoff** | Transfer of control/data between agents |
| **Supervisor** | Orchestrator that delegates to sub-agents |
| **Fan-out** | Parallel execution pattern |
| **Critic** | Validation agent that checks output quality |
| **Escalation** | Routing to human review |

## Appendix B: Reference Implementations

1. **VARA.ai** — https://vara-ai.com/
2. **TechAhead Dispute Resolution** — https://www.techaheadcorp.com/blog/multi-agent-dispute-resolution/
3. **Multi-Agent Patterns 2026** — https://www.digitalapplied.com/blog/multi-agent-orchestration-5-patterns-that-work
4. **Qwen3 Production Guide** — https://tomodahinata.com/en/blog/qwen3-structured-output-json-vllm-guided-decoding-zod

## Appendix C: Open Questions

1. Should LLM reasoning be stored permanently or purged after audit?
2. What is the appropriate escalation rate target (industry benchmark: 5-15%)?
3. Should we implement policy knowledge graph (Neo4j) or keep rule-based approach?
4. How to handle multi-language customer messages (currently all Vietnamese)?

---

*Document Version: 2.0*  
*Last Updated: 2026-08-05*  
*Next Review: After Phase 1 implementation*
