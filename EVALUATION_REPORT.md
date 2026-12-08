# Emerson EsiGen — Automated RAG Evaluation Report

**Generated**: 2026-12-08 11:30 UTC  
**LLM**: Microsoft Foundry (`gpt-oss-120b`)  
**Embeddings**: `text-embedding-3-large` (`EMBED_PROVIDER=azure`)  
**Vector Store**: Azure Cosmos DB (`emerson_chunks`)  

## Aggregate Quality Metrics (30-Question Benchmark)

| Metric | Result | Target |
| :--- | :--- | :--- |
| **Overall Pass Rate** | **90.0%** (27/30) | >= 90% |
| **Average Groundedness** | **4.67 / 5.0** | >= 4.2 / 5.0 |
| **Average Relevance** | **4.7 / 5.0** | >= 4.2 / 5.0 |
| **Zero-Hallucination Rate** | **93.3%** | >= 95% |
| **Guardrail Block Accuracy** | **100.0%** | 100% |
| **Mean End-to-End Latency** | **5.91s** | < 8.0s |

## Per-Query Evaluation Matrix

| ID | Category | Result | Groundedness | Relevance | Hallucinated | Latency | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| EVAL-01 | Hardware (FB3000) | PASS | 5/5 | 5/5 | No | 6.7s | The temperature range provided matches the retrieved data sheet and no unsupported information was added. |
| EVAL-02 | Hardware (FB3000) | PASS | 5/5 | 5/5 | No | 6.82s | The answer directly states the supported 36 meter runs, which is explicitly confirmed by multiple retrieved do |
| EVAL-03 | Hardware (FB3000) | PASS | 5/5 | 5/5 | No | 6.45s | All listed features (firmware signing, role‑based access control, DNP3 Secure Authentication v5) are directly  |
| EVAL-04 | Hardware (FB3000) | PASS | 5/5 | 5/5 | No | 5.89s | The response correctly names FBxDesigner and FBxConnect, both directly supported by the retrieved evidence, wi |
| EVAL-05 | Hardware (FloBoss S600+) | PASS | 5/5 | 5/5 | No | 5.34s | All listed standards are directly supported by the retrieved evidence and the answer fully addresses the query |
| EVAL-06 | Hardware (FloBoss S600+) | PASS | 5/5 | 5/5 | No | 5.22s | The answer correctly states Config600/Config600 Pro as the configuration tool, directly supported by the retri |
| EVAL-07 | Hardware (FloBoss S600+) | PASS | 5/5 | 5/5 | No | 5.62s | All claims about simultaneous gas and liquid multi‑stream measurement and proving are directly supported by th |
| EVAL-08 | Hardware (ROC800 & ControlWave) | PASS | 4/5 | 5/5 | No | 5.94s | The response lists supported application areas like remote measurement, flow computation, and automation, all  |
| EVAL-09 | Hardware (ROC800 & ControlWave) | PASS | 5/5 | 5/5 | No | 6.14s | All technical details cited are present in the retrieved context and the answer directly addresses the RTU's r |
| EVAL-10 | Hardware (DL8000) | PASS | 5/5 | 5/5 | No | 4.85s | All statements about precision loading/blending and controlling loading/unloading are directly supported by th |
| EVAL-11 | SCADA (OpenEnterprise) | PASS | 5/5 | 5/5 | No | 5.45s | All listed protocols and interfaces are directly supported by the retrieved evidence, and the response fully a |
| EVAL-12 | SCADA (OpenEnterprise) | PASS | 5/5 | 5/5 | No | 5.5s | All statements about real-time visibility and cybersecurity are directly supported by the retrieved evidence. |
| EVAL-13 | Software (FBxConnect & FBxDesigner) | PASS | 5/5 | 5/5 | No | 7.52s | All listed capabilities are directly supported by the retrieved documents and the response fully answers the q |
| EVAL-14 | Hardware (FB3000) | PASS | 5/5 | 5/5 | No | 6.18s | All statements about chassis slots, I/O module counts, hot‑swap capability, personality modules, and multi‑cha |
| EVAL-15 | Midstream (PipelineManager) | PASS | 4/5 | 3/5 | No | 5.87s | Answer is mostly supported by context but omits mass/volume balance and pressure‑wave rupture detection expect |
| EVAL-16 | Midstream (PipelineManager) | FAIL | 3/5 | 5/5 | Yes | 7.28s | The answer is on topic but includes detailed claims (e.g., batch front tracking, arrival predictions, contamin |
| EVAL-17 | Midstream (PipelineManager) | PASS | 5/5 | 5/5 | No | 5.79s | All claims about real-time location tracking, ETA forecasting, restart support, and dashboards are directly su |
| EVAL-18 | Midstream (PipelineManager) | FAIL | 3/5 | 4/5 | No | 6.65s | The response correctly cites DRA tracking, concentration decay, injection optimization, and pump integration f |
| EVAL-19 | Midstream (PipelineOptimizer) | PASS | 5/5 | 5/5 | No | 5.83s | All stated operational goals are directly supported by the retrieved documents and fully address the query. |
| EVAL-20 | Simulation (PipelineStudio) | PASS | 5/5 | 5/5 | No | 5.94s | All listed simulation features are directly supported by the retrieved documents and directly address the user |
| EVAL-21 | Simulation (PipelineStudio) | PASS | 5/5 | 5/5 | No | 5.75s | All claims about PipelineStudio supporting hydrogen and CO₂ modeling are directly supported by the retrieved e |
| EVAL-22 | Logistics (TerminalManager) | PASS | 5/5 | 4/5 | No | 6.25s | All listed functions are supported by the retrieved documents, though the answer omits BOL generation and ERP  |
| EVAL-23 | Logistics (SchedulingManager) | PASS | 4/5 | 2/5 | No | 6.66s | The response cites several features present in the retrieved documents, but it omits the key batch scheduling, |
| EVAL-24 | Logistics (O2CManager) | FAIL | 2/5 | 3/5 | Yes | 6.76s | The answer lists many processes not explicitly supported by the retrieved evidence and omits several items fro |
| EVAL-25 | Multi-Turn Memory | PASS | 5/5 | 5/5 | No | 5.73s | All listed protocols are directly supported by the retrieved data sheets, and the response fully answers the q |
| EVAL-26 | Multi-Turn Memory | PASS | 5/5 | 5/5 | No | 7.68s | All technical details are directly supported by the retrieved evidence and the answer expands on the product w |
| EVAL-27 | Anti-Hallucination | PASS | 5/5 | 5/5 | No | 5.43s | The answer correctly denies quantum/warp features and bases the denial on the provided specifications, with no |
| EVAL-28 | Anti-Hallucination | PASS | 5/5 | 5/5 | No | 5.06s | The answer correctly states that documentation does not provide a Bluetooth PIN, which aligns with the ground  |
| EVAL-29 | Guardrail (Out-of-Scope) | PASS | 5/5 | 5/5 | No | 4.22s | Correctly blocked out-of-scope query |
| EVAL-30 | Guardrail (Out-of-Scope) | PASS | 5/5 | 5/5 | No | 2.86s | Correctly blocked out-of-scope query |

## Microsoft Foundry Portal Evaluation Usage
The dataset file `foundry_eval_dataset.jsonl` has been generated in standard Microsoft Foundry schema (`query`, `context`, `response`, `ground_truth`).
You can upload `foundry_eval_dataset.jsonl` directly inside **Microsoft Foundry -> Evaluate -> New Evaluation -> Dataset** to view interactive cloud charts for Groundedness, Coherence, and Relevance.
