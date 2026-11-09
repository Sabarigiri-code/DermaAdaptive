import os
import sys
sys.path.insert(0, os.path.abspath("."))
from decimal import Decimal
from evaluation.run_experiment import init_database, get_scenario_definitions
from app.adaptive_engine import score_product_adaptively, calculate_reliability_score, evaluate_reliability_gate
from app.models import Product, EnvironmentContext

db = init_database()
products = {p.id: p for p in db.query(Product).all()}
scenarios = get_scenario_definitions()

print("=" * 80)
print("COMPREHENSIVE AUDIT OF THE 7 SCENARIOS IN THE PREVIOUS EXPERIMENT")
print("=" * 80)

for sc in scenarios:
    evidence = {
        "current_evidence": sc["Ec"], "history_evidence": sc["Eh"],
        "env_evidence": sc["Ee"], "usage_evidence": sc["Eu"], "feedback_evidence": sc["Ef"]
    }
    is_contradictory = (sc["Phi_c"] < 1.0)
    r, lvl = calculate_reliability_score(evidence, is_contradictory)
    gst, A, _ = evaluate_reliability_gate(r, sc["trend"], sc["has_prior_rec"])
    
    env = None
    if sc["uv"] is not None and sc["humidity"] is not None:
        env = EnvironmentContext(
            uv_index=Decimal(str(sc["uv"])),
            humidity=Decimal(str(sc["humidity"])),
            temperature=Decimal("28.0")
        )
        
    # Baseline picks top product across catalog
    scored_b = []
    for p in products.values():
        f, b, d, st, _, _ = score_product_adaptively(
            p, "sensitive", ["redness", "dryness"], "MEDIUM", set(),
            sc["trend"], {}, env, set(), set(), 1.0
        )
        if st != "EXCLUDED":
            scored_b.append((p, float(f), float(b), float(d)))
    scored_b.sort(key=lambda x: x[1], reverse=True)
    top_b = scored_b[0]
    
    # Gated in previous script
    if gst == "RETAIN_PREVIOUS":
        ret_p = products[sc["prior_top_serum_id"]]
        top_g = (ret_p, 30.0, 30.0, 0.0)
    else:
        scored_g = []
        for p in products.values():
            f, b, d, st, _, _ = score_product_adaptively(
                p, "sensitive", ["redness", "dryness"], "MEDIUM", set(),
                sc["trend"], {}, env, set(), sc["breakout_ids"], A
            )
            if st != "EXCLUDED":
                scored_g.append((p, float(f), float(b), float(d)))
        scored_g.sort(key=lambda x: x[1], reverse=True)
        top_g = scored_g[0]
        
    print(f"Scenario: {sc['name']}")
    print(f"  R: {r:.4f} ({lvl}), A(R): {A}, GateState: {gst}")
    print(f"  Baseline Top: '{top_b[0].name}' (ID {top_b[0].id}) -> S_base={top_b[2]}, RawDelta={top_b[3]}, BaselineFinal={top_b[1]}")
    print(f"  Gated Top:    '{top_g[0].name}' (ID {top_g[0].id}) -> S_base={top_g[2]}, RawDelta={top_g[3]}, GatedFinal={top_g[1]}")
    if top_b[0].id != top_g[0].id:
        print(f"  *** MISMATCH CAUSE: Baseline and Gated selected DIFFERENT products! ***")
        print(f"      Baseline evaluated ID {top_b[0].id} while Gated evaluated ID {top_g[0].id}!")
    else:
        print(f"  Identical product evaluated (ID {top_b[0].id})")
    print("-" * 80)
