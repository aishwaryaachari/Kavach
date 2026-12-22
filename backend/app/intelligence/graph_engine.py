from __future__ import annotations

from typing import Any
import networkx as nx


def build_fraud_graph(
    users: list[dict[str, Any]],
    merchants: list[dict[str, Any]],
    lenders: list[dict[str, Any]],
    pan_profiles: list[dict[str, Any]],
    relationships: list[dict[str, Any]],
    crypto_txns: list[dict[str, Any]],
    risk_by_entity: dict[str, int] | None = None,
) -> nx.DiGraph:
    """Builds a unified cross-domain directed graph using NetworkX."""
    G = nx.DiGraph()
    risk_map = risk_by_entity or {}

    for u in users:
        upi = u.get("upi_id") or u.get("user_id")
        if upi:
            G.add_node(
                upi,
                label=u.get("name", upi),
                node_type="merchant" if u.get("role") == "merchant" else ("lender" if u.get("role") == "lender" else "user"),
                risk_score=int(risk_map.get(upi, 0)),
            )

    for m in merchants:
        upi = m.get("upi_id")
        if upi:
            G.add_node(
                upi,
                label=m.get("name", upi),
                node_type="merchant",
                category=m.get("category", "retail"),
                risk_score=int(risk_map.get(upi, m.get("drift_score", 0))),
            )

    for l in lenders:
        lid = l.get("upi_id") or l.get("lender_id")
        if lid:
            G.add_node(
                lid,
                label=l.get("name", lid),
                node_type="lender",
                regulated=bool(l.get("regulated_entity", False)),
                risk_score=int(risk_map.get(lid, 0 if l.get("regulated_entity") else 55)),
            )

    for p in pan_profiles:
        pid = p.get("pan_id")
        if pid:
            G.add_node(pid, label=f"PAN {pid}", node_type="pan", risk_score=int(risk_map.get(pid, 20)))
            for linked in p.get("linked_upis", []):
                if linked not in G:
                    G.add_node(linked, label=linked, node_type="account", risk_score=int(risk_map.get(linked, 15)))
                G.add_edge(
                    pid,
                    linked,
                    relationship_type="shared_identifier_with",
                    status="inferred",
                    confidence=0.88,
                    evidence_source="synthetic_pan_registry",
                )

    for rel in relationships:
        src = rel.get("source_id")
        dst = rel.get("target_id")
        if not src or not dst:
            continue
        if src not in G:
            G.add_node(src, label=src, node_type="account", risk_score=int(risk_map.get(src, 10)))
        if dst not in G:
            G.add_node(dst, label=dst, node_type="account", risk_score=int(risk_map.get(dst, 10)))
        if G.has_edge(src, dst):
            G[src][dst]["amount"] = round(float(G[src][dst].get("amount", 0.0)) + float(rel.get("amount", 0.0)), 2)
            G[src][dst]["count"] = int(G[src][dst].get("count", 1)) + 1
        else:
            G.add_edge(
                src,
                dst,
                relationship_type=rel.get("relationship_type", "sent_payment_to"),
                amount=round(float(rel.get("amount", 0.0)), 2),
                count=1,
                status=rel.get("investigation_status", "observed"),
                confidence=float(rel.get("confidence", 1.0)),
                evidence_source=rel.get("evidence_source", "transaction_ledger"),
                timestamp=rel.get("timestamp", ""),
            )

    for ctx in crypto_txns:
        src = ctx.get("source_upi") or ctx.get("source_account_id")
        dst = ctx.get("destination_exchange") or ctx.get("destination_wallet")
        if not src or not dst:
            continue
        if src not in G:
            G.add_node(src, label=src, node_type="account", risk_score=int(risk_map.get(src, 35)))
        G.add_node(dst, label=f"Crypto: {dst}", node_type="crypto", risk_score=85)
        G.add_edge(
            src,
            dst,
            relationship_type="crypto_transfer",
            amount=round(float(ctx.get("amount", 0.0)), 2),
            status="observed",
            confidence=0.95,
            evidence_source="crypto_gateway_sim",
            timestamp=ctx.get("timestamp", ""),
        )

    return G


def export_cytoscape_graph(G: nx.DiGraph) -> dict[str, Any]:
    """Exports graph metrics, communities, and Cytoscape.js compatible elements."""
    pagerank = nx.pagerank(G) if len(G.nodes) > 0 else {}
    in_deg = dict(G.in_degree())
    out_deg = dict(G.out_degree())

    # Simple community detection on undirected projection
    communities: dict[str, int] = {}
    if len(G.nodes) >= 3:
        und = G.to_undirected()
        try:
            comms = list(nx.community.greedy_modularity_communities(und))
            for idx, c in enumerate(comms):
                for n in c:
                    communities[n] = idx
        except Exception:
            pass

    nodes = []
    for nid, attrs in G.nodes(data=True):
        nodes.append(
            {
                "data": {
                    "id": nid,
                    "label": attrs.get("label", nid),
                    "node_type": attrs.get("node_type", "account"),
                    "risk_score": int(attrs.get("risk_score", 0)),
                    "pagerank": round(float(pagerank.get(nid, 0.0)), 4),
                    "in_degree": int(in_deg.get(nid, 0)),
                    "out_degree": int(out_deg.get(nid, 0)),
                    "community": communities.get(nid, 0),
                }
            }
        )

    edges = []
    for src, dst, attrs in G.edges(data=True):
        edges.append(
            {
                "data": {
                    "id": f"{src}->{dst}",
                    "source": src,
                    "target": dst,
                    "relationship_type": attrs.get("relationship_type", "sent_payment_to"),
                    "amount": float(attrs.get("amount", 0.0)),
                    "count": int(attrs.get("count", 1)),
                    "status": attrs.get("status", "observed"),
                    "confidence": float(attrs.get("confidence", 1.0)),
                    "evidence_source": attrs.get("evidence_source", "transaction_ledger"),
                }
            }
        )

    high_centrality = sorted(
        [{"entity_id": n, "pagerank": round(float(p), 4), "risk_score": int(G.nodes[n].get("risk_score", 0))} for n, p in pagerank.items()],
        key=lambda x: x["pagerank"],
        reverse=True,
    )[:6]

    return {
        "nodes": nodes,
        "edges": edges,
        "metrics": {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "community_count": len(set(communities.values())) if communities else 0,
            "high_centrality_entities": high_centrality,
        },
    }


def analyze_entity_graph_risk(G: nx.DiGraph, entity_id: str) -> dict[str, Any]:
    if entity_id not in G:
        return {
            "graph_risk_score": 0,
            "flagged_neighbors": [],
            "crypto_hops": 0,
            "in_degree": 0,
            "out_degree": 0,
            "evidence": [],
        }

    neighbors = set(G.predecessors(entity_id)) | set(G.successors(entity_id))
    flagged_neighbors = [
        {"entity_id": n, "risk_score": int(G.nodes[n].get("risk_score", 0)), "node_type": G.nodes[n].get("node_type")}
        for n in neighbors
        if int(G.nodes[n].get("risk_score", 0)) >= 55 or G.nodes[n].get("node_type") == "crypto"
    ]

    crypto_reachable = [
        n for n in nx.descendants(G, entity_id) if G.nodes[n].get("node_type") == "crypto"
    ]
    shared_pan = [
        n for n in G.predecessors(entity_id) if G.nodes[n].get("node_type") == "pan"
    ]

    score = 0.0
    score += min(40.0, len(flagged_neighbors) * 18.0)
    score += min(35.0, len(crypto_reachable) * 28.0)
    score += min(15.0, len(shared_pan) * 10.0)
    if G.in_degree(entity_id) >= 4 and G.out_degree(entity_id) >= 1:
        score += 15.0

    evidence: list[str] = []
    if flagged_neighbors:
        evidence.append(
            f"Connected to {len(flagged_neighbors)} elevated-risk or flagged entity node(s)."
        )
    if crypto_reachable:
        evidence.append(
            f"Observed fund-flow path reaches {len(crypto_reachable)} simulated crypto destination(s)."
        )
    if shared_pan:
        evidence.append(
            f"Linked to synthetic identity cluster node(s): {', '.join(shared_pan)}."
        )

    return {
        "graph_risk_score": int(max(0, min(100, round(score)))),
        "flagged_neighbors": flagged_neighbors,
        "crypto_destinations": crypto_reachable,
        "in_degree": int(G.in_degree(entity_id)),
        "out_degree": int(G.out_degree(entity_id)),
        "evidence": evidence,
    }


def trace_money_trail(G: nx.DiGraph, entity_id: str) -> dict[str, Any]:
    """
    Returns money trails explicitly categorized into:
    - observed_paths: actual recorded transactions
    - inferred_links: shared identifiers / PAN clusters
    - predicted_paths: estimated next destinations (never presented as actual txns)
    """
    if entity_id not in G:
        return {
            "entity_id": entity_id,
            "observed_paths": [],
            "inferred_links": [],
            "predicted_paths": [],
            "disclaimer": "No graph records found for this entity yet.",
        }

    observed_paths: list[dict[str, Any]] = []
    inferred_links: list[dict[str, Any]] = []

    # Incoming observed edges
    for src in G.predecessors(entity_id):
        attrs = G[src][entity_id]
        item = {
            "source": src,
            "target": entity_id,
            "relationship_type": attrs.get("relationship_type"),
            "amount": float(attrs.get("amount", 0.0)),
            "status": attrs.get("status", "observed"),
            "confidence": float(attrs.get("confidence", 1.0)),
        }
        if attrs.get("status") == "inferred":
            inferred_links.append(item)
        else:
            observed_paths.append(item)

    # Outgoing observed edges (2 hops)
    for mid in G.successors(entity_id):
        attrs = G[entity_id][mid]
        observed_paths.append(
            {
                "source": entity_id,
                "target": mid,
                "relationship_type": attrs.get("relationship_type"),
                "amount": float(attrs.get("amount", 0.0)),
                "status": attrs.get("status", "observed"),
                "confidence": float(attrs.get("confidence", 1.0)),
            }
        )
        for nxt in G.successors(mid):
            if nxt == entity_id:
                continue
            attrs2 = G[mid][nxt]
            observed_paths.append(
                {
                    "source": mid,
                    "target": nxt,
                    "relationship_type": attrs2.get("relationship_type"),
                    "amount": float(attrs2.get("amount", 0.0)),
                    "status": attrs2.get("status", "observed"),
                    "confidence": float(attrs2.get("confidence", 0.9)),
                }
            )

    # Predicted future hops (clearly marked as predictive estimates)
    predicted_paths: list[dict[str, Any]] = []
    crypto_nodes = [n for n, d in G.nodes(data=True) if d.get("node_type") == "crypto"]
    already_crypto = {p["target"] for p in observed_paths if G.nodes.get(p["target"], {}).get("node_type") == "crypto"}
    if not already_crypto and crypto_nodes and int(G.nodes[entity_id].get("risk_score", 0)) >= 50:
        predicted_paths.append(
            {
                "source": entity_id,
                "predicted_target": crypto_nodes[0],
                "relationship_type": "predicted_exit_to_crypto",
                "probability": 0.68,
                "status": "predicted",
                "rationale": "Elevated pass-through activity resembles historical exit paths toward simulated exchange wallets.",
            }
        )
    elif G.out_degree(entity_id) >= 1:
        predicted_paths.append(
            {
                "source": entity_id,
                "predicted_target": "shell.layer2@kavach",
                "relationship_type": "predicted_next_mule_hop",
                "probability": 0.54,
                "status": "predicted",
                "rationale": "Sequential layering pattern suggests potential forwarding to a secondary mule account.",
            }
        )

    return {
        "entity_id": entity_id,
        "observed_paths": observed_paths[:30],
        "inferred_links": inferred_links[:15],
        "predicted_paths": predicted_paths,
        "disclaimer": (
            "Predicted paths are probabilistic estimates based on historical patterns "
            "and have NOT occurred as actual transactions."
        ),
    }
