"""s03 - Recover verified RxNorm identities (ingredient, precise ingredient, brand names and all
source-vocabulary synonyms) for the five study anticoagulants from the local RxNorm Full release.
Read-only streaming of the RxNorm zip; output: 04_DRUG_IDENTITY/rxnorm_anticoag_concepts.csv
"""
import zipfile, csv, io, re
from common import load_cfg, ws, RunLog

cfg = load_cfg(); L = RunLog("s03_rxnorm_anticoag")
ZP = cfg["source_roots_readonly"]["rxnorm_full_zip"]
z = zipfile.ZipFile(ZP)
L.log(f"RxNorm zip {ZP}; readme first line: {z.read('Readme_Full_10052026.txt').decode('latin-1').splitlines()[0]}")
AGENTS = {"warfarin": "WARFARIN", "apixaban": "APIXABAN", "rivaroxaban": "RIVAROXABAN",
          "dabigatran": "DABIGATRAN", "dabigatran etexilate": "DABIGATRAN", "edoxaban": "EDOXABAN"}

def rows(member):
    with z.open(member) as f:
        for ln in io.TextIOWrapper(f, encoding="utf-8", errors="replace"):
            yield ln.rstrip("\n").split("|")

# pass 1: RXNORM IN/PIN rxcuis for the agents
conso = {}
seed = {}
for r in rows("rrf/RXNCONSO.RRF"):
    rxcui, lat, sab, tty, s, suppress = r[0], r[1], r[11], r[12], r[14], r[16]
    if sab == "RXNORM" and tty in ("IN", "PIN", "BN", "MIN") and s.lower() in AGENTS and tty in ("IN", "PIN"):
        seed[rxcui] = (AGENTS[s.lower()], tty, s)
L.log(f"seed ingredient concepts: {seed}")
# precise ingredients / salts of the seeds and brand names via RXNREL
rel_targets = {}
for r in rows("rrf/RXNREL.RRF"):
    rxcui1, rxcui2, rela, sab = r[0], r[4], r[7], r[10]
    if sab != "RXNORM":
        continue
    # RXNREL: RXCUI1 <RELA> RXCUI2 means "RXCUI2 has RELA RXCUI1" per NLM docs; keep both directions
    if rxcui2 in seed and rela in ("has_form", "has_tradename", "tradename_of", "form_of", "precise_ingredient_of", "has_precise_ingredient"):
        rel_targets.setdefault(rxcui1, set()).add((seed[rxcui2][0], rela))
    if rxcui1 in seed and rela in ("has_form", "has_tradename", "tradename_of", "form_of", "precise_ingredient_of", "has_precise_ingredient"):
        rel_targets.setdefault(rxcui2, set()).add((seed[rxcui1][0], rela))
L.log(f"related concepts found: {len(rel_targets)}")
want = set(seed) | set(rel_targets)
out = []
for r in rows("rrf/RXNCONSO.RRF"):
    rxcui, sab, tty, s, suppress = r[0], r[11], r[12], r[14], r[16]
    if rxcui in want and r[1] == "ENG":
        agent = seed[rxcui][0] if rxcui in seed else sorted({a for a, _ in rel_targets[rxcui]})[0]
        rels = "seed_ingredient" if rxcui in seed else ";".join(sorted({x for _, x in rel_targets[rxcui]}))
        out.append({"agent": agent, "rxcui": rxcui, "sab": sab, "tty": tty, "string": s, "suppress": suppress, "relation_to_seed": rels})
# keep only RXNORM IN/PIN/BN rows + synonyms from other SABs for those rxcuis
out = [o for o in out if not (o["sab"] == "RXNORM" and o["tty"] not in ("IN", "PIN", "BN", "SY", "TMSY"))]
mult = {}
for o in out:
    if o["sab"] == "RXNORM" and o["tty"] == "BN":
        mult.setdefault(o["string"].upper(), set()).add(o["agent"])
with open(ws("04_DRUG_IDENTITY", "rxnorm_anticoag_concepts.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()) + ["bn_maps_to_multiple_agents"]); w.writeheader()
    for o in sorted(out, key=lambda o: (o["agent"], o["sab"] != "RXNORM", o["tty"], o["string"])):
        o["bn_maps_to_multiple_agents"] = "YES" if len(mult.get(o["string"].upper(), ())) > 1 else ""
        w.writerow(o)
for a in sorted(set(AGENTS.values())):
    bns = sorted({o["string"] for o in out if o["agent"] == a and o["sab"] == "RXNORM" and o["tty"] == "BN"})
    pins = sorted({o["string"] for o in out if o["agent"] == a and o["sab"] == "RXNORM" and o["tty"] == "PIN"})
    L.log(f"{a}: BN={bns} PIN={pins}")
L.close()
