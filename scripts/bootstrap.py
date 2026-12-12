"""One-command full pipeline bootstrap for Projet 4: Optimisation d'une chaîne logistique.

Steps executed:
  1. Generate deterministic JSON & CSV datasets (>= 1,640 MongoDB docs + routes)
  2. Initialize MongoDB collections with $jsonSchema + indexes & import JSON data
  3. Synchronize MongoDB -> Neo4j via replayable MERGE script
  4. Re-run sync a second time to verify strict idempotence (zero duplicates)
  5. Run MongoDB explain('executionStats') & Neo4j PROFILE before/after index benchmarks
"""

from __future__ import annotations

import json

from src.benchmarks.run_benchmarks import run_all_benchmarks
from src.data.generate_dataset import generate_all
from src.db.mongo_client import load_json_into_mongodb
from src.sync.mongo_to_neo4j import sync_mongo_to_neo4j


def main() -> None:
    print("[1/5] Génération des jeux de données JSON & CSV...")
    gen_stats = generate_all()
    print(json.dumps(gen_stats, indent=2, ensure_ascii=False))

    print("\n[2/5] Initialisation MongoDB ($jsonSchema + index) et import...")
    mongo_counts = load_json_into_mongodb(drop_existing=True)
    print(json.dumps(mongo_counts, indent=2, ensure_ascii=False))
    print(f"Total documents MongoDB : {sum(mongo_counts.values())}")

    print("\n[3/5] Synchronisation MongoDB -> Neo4j (MERGE) — passe 1...")
    pass1 = sync_mongo_to_neo4j(clear_graph=True)
    print(json.dumps(pass1, indent=2, ensure_ascii=False))

    print("\n[4/5] Vérification d'idempotence (rejeu MERGE) — passe 2...")
    pass2 = sync_mongo_to_neo4j(clear_graph=False)
    assert pass1["total_nodes"] == pass2["total_nodes"], "Duplicate nodes detected on replay!"
    assert pass1["total_relationships"] == pass2["total_relationships"], "Duplicate relationships detected on replay!"
    print(f"Idempotence validée : {pass2['total_nodes']} nœuds, {pass2['total_relationships']} relations (0 doublon).")

    print("\n[5/5] Exécution des benchmarks avant/après index (explain & PROFILE)...")
    bench = run_all_benchmarks()
    print("Benchmarks sauvegardés dans reports/performance_benchmarks.{json,md}.")
    print(f"  - MongoDB requêtes mesurées : {len(bench['mongodb_explain'])}")
    print(f"  - Neo4j requêtes mesurées   : {len(bench['neo4j_profile'])}")


if __name__ == "__main__":
    main()
