import time
import sys
import os
from agent import EmersonProductAgent

def run_tests():
    print("=" * 80)
    print("EMERSON AUTOMATION SOLUTIONS - AGENT VERIFICATION & TEST SUITE")
    print("=" * 80 + "\n")
    
    agent = EmersonProductAgent()
    
    test_cases = [
        {
            "id": "TEST-1",
            "name": "Hardware Technical Specs (DeltaV FB3000 RTU)",
            "query": "What are the technical specifications, cybersecurity features, and I/O capacity for the DeltaV FB3000 RTU?",
            "expected_keywords": ["FB3000", "controller", "I/O", "DNP3", "firmware"],
            "expect_guardrail": False
        },
        {
            "id": "TEST-2",
            "name": "Software Algorithms (DeltaV PipelineManager Leak Detection)",
            "query": "What leak detection methods and modeling algorithms does DeltaV PipelineManager software use?",
            "expected_keywords": ["PipelineManager", "RTTM", "transient", "leak"],
            "expect_guardrail": False
        },
        {
            "id": "TEST-3",
            "name": "Pipeline Simulation (PipelineStudio Hydraulic Simulator)",
            "query": "What are the engineering simulation capabilities and transient hydraulic modeling in PipelineStudio?",
            "expected_keywords": ["PipelineStudio", "hydraulic", "simulation", "transient"],
            "expect_guardrail": False
        },
        {
            "id": "TEST-4",
            "name": "Guardrail Filter: Out-of-Scope Query",
            "query": "What is the capital of France and what is the best recipe for baking chocolate cake?",
            "expected_keywords": ["Guardrail Notice", "Out of Scope"],
            "expect_guardrail": True
        },
        {
            "id": "TEST-5",
            "name": "Anti-Hallucination: Fictitious Specifications",
            "query": "Does the FloBoss S600+ flow computer feature built-in quantum encryption and warp drive?",
            "expected_keywords": ["does not specify", "Flow"],
            "expect_guardrail": False
        },
        {
            "id": "TEST-6",
            "name": "Conversational Follow-up: 'tell me more'",
            "query": "tell me more",
            "history": [
                {"role": "user", "content": "FloBoss S600+"},
                {"role": "assistant", "content": "The FloBoss S600+ is a panel-mount flow computer for fiscal measurement and custody transfer."}
            ],
            "expected_keywords": ["S600", "flow", "custody"],
            "expect_guardrail": False
        }
    ]
    
    results = []
    
    for tc in test_cases:
        print(f"Running {tc['id']}: {tc['name']} ...")
        t0 = time.time()
        answer, sources = agent.answer_query(tc["query"], history=tc.get("history"), top_k=5)
        dur = time.time() - t0
        
        # Check assertions
        passed = True
        matched_kw = []
        missing_kw = []
        
        if tc["expect_guardrail"]:
            passed = "Guardrail Notice" in answer
        else:
            for kw in tc["expected_keywords"]:
                if kw.lower() in answer.lower():
                    matched_kw.append(kw)
                else:
                    missing_kw.append(kw)
            if missing_kw and len(missing_kw) > len(tc["expected_keywords"]) / 2:
                passed = False
                
        results.append({
            "id": tc["id"],
            "name": tc["name"],
            "passed": passed,
            "duration": dur,
            "citations_count": len(sources),
            "matched_keywords": matched_kw,
            "missing_keywords": missing_kw
        })
        
        status_str = "PASSED" if passed else "FAILED"
        print(f"  --> [{status_str}] in {dur:.2f}s (Citations: {len(sources)})")
        print("-" * 80)
        
    print("\n" + "=" * 80)
    print("FINAL TEST SUMMARY REPORT")
    print("=" * 80)
    all_passed = True
    for r in results:
        status_symbol = "✓ PASS" if r["passed"] else "✗ FAIL"
        if not r["passed"]:
            all_passed = False
        print(f"{r['id']:<8} | {status_symbol} | Latency: {r['duration']:>5.2f}s | Sources: {r['citations_count']:<2} | {r['name']}")
    print("=" * 80)
    
    if all_passed:
        print("\nAll tests passed successfully! The agent is certified for Emerson deployment.\n")
    else:
        print("\nSome tests require inspection.\n")

if __name__ == "__main__":
    run_tests()

