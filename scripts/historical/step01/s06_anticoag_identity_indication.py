"""s06 - Study anticoagulant identity (F03), drug-specific indication linkage (F04) and exposure
feasibility (F06) on deduplicated report versions.

STOP BOUNDARY: this script never reads REAC. No drug-event counts, no disproportionality.

Matching tiers (no fuzzy matching, no forced mapping):
  A  exact     normalised DRUGNAME or PROD_AI equals a verified alias (RxNorm IN/PIN/BN or curated international brand)
  B  token     normalised string contains exactly ONE study-agent alias as a whole word token (e.g. 'WARFARIN SODIUM 5 MG')
               and no second study agent -> candidate, counted separately, requires review before use
  X  ambiguous string contains aliases of >=2 different study agents -> excluded, listed in ambiguity register
"""
import os, re, csv
import duckdb
from common import load_cfg, ws, RunLog

cfg = load_cfg(); L = RunLog("s06_anticoag_identity_indication")
PQ = cfg["parquet_store"]; DER = ws("06_DATA_ENGINEERING", "derived")
con = duckdb.connect(os.path.join(DER, "anticoag_step01.duckdb"))
con.execute(f"SET memory_limit='{cfg['duckdb_memory_limit']}'; SET threads={cfg['duckdb_threads']}; SET preserve_insertion_order=false")
con.execute(f"SET temp_directory='{cfg['staging_dir']}/duckdb_tmp'")
for t in ("drug", "indi"):
    con.execute(f"CREATE OR REPLACE VIEW {t} AS SELECT * FROM read_parquet('{PQ}/{t}/*/*.parquet', hive_partitioning=true)")
con.execute(f"CREATE OR REPLACE VIEW sel AS SELECT * FROM read_parquet('{DER}/selected_report_versions.parquet')")

# ---------------------------------------------------------------- alias dictionary
ALIASES = []  # (agent, alias, alias_type, source, rxcui)
with open(ws("04_DRUG_IDENTITY", "rxnorm_anticoag_concepts.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["sab"] == "RXNORM" and r["tty"] in ("IN", "PIN", "BN"):
            ALIASES.append((r["agent"], r["string"].upper(), {"IN": "generic", "PIN": "salt/precise ingredient", "BN": "US brand"}[r["tty"]],
                            "RxNorm 2026-10-05 (RXNCONSO SAB=RXNORM)", r["rxcui"]))
CURATED = [  # international brands - curated, require regulator-label verification before protocol freeze
    ("WARFARIN", "MAREVAN", "international brand", "curated; verify (EU/AU/NZ national labels)"),
    ("WARFARIN", "COUMADINE", "international brand", "curated; verify (FR label)"),
    ("WARFARIN", "WARFARINE", "international generic spelling", "curated; verify (FR INN spelling)"),
    ("WARFARIN", "WARFARIN NA", "salt abbreviation", "curated"),
    ("DABIGATRAN", "PRADAX", "international brand", "curated; verify (Health Canada label)"),
    ("DABIGATRAN", "PRAZAXA", "international brand", "curated; verify (Japan PMDA label)"),
    ("DABIGATRAN", "DABIGATRAN ETEXILATE MESILATE", "salt (INN spelling)", "curated"),
    ("EDOXABAN", "LIXIANA", "international brand", "curated; verify (EMA/PMDA label)"),
    ("EDOXABAN", "ROTEAS", "international brand", "curated; verify (EMA label)"),
    ("EDOXABAN", "EDOXABAN TOSILATE", "salt (INN spelling)", "curated"),
    ("APIXABAN", "ELIQUIS", "brand", "RxNorm"),
]
have = {(a, s) for a, s, *_ in ALIASES}
for a, s, t, src in CURATED:
    if (a, s) not in have:
        ALIASES.append((a, s, t, src, ""))
AGENTS = sorted({a for a, *_ in ALIASES})
con.execute("CREATE OR REPLACE TABLE alias (agent VARCHAR, alias VARCHAR, alias_type VARCHAR, source VARCHAR, rxcui VARCHAR)")
con.executemany("INSERT INTO alias VALUES (?,?,?,?,?)", ALIASES)
L.log(f"aliases: {len(ALIASES)} for agents {AGENTS}")

NORM = "trim(regexp_replace(regexp_replace(upper(coalesce({x},'')), '[^A-Z0-9 ]', ' ', 'g'), ' +', ' ', 'g'))"
con.execute(f"""CREATE OR REPLACE TABLE dn AS SELECT DISTINCT {NORM.format(x='drugname')} AS s FROM drug
               UNION SELECT DISTINCT {NORM.format(x='prod_ai')} FROM drug""")
L.log(f"distinct normalised drug strings: {con.execute('select count(*) from dn').fetchone()[0]}")
# token matching: alias as whole-word token sequence
alias_rx = {}
for a, s, *_ in ALIASES:
    alias_rx.setdefault(a, set()).add(re.sub(r"[^A-Z0-9 ]", " ", s).strip())
case_sql = []
for a in AGENTS:
    pats = "|".join(sorted(re.escape(x) for x in alias_rx[a]))
    case_sql.append(f"CASE WHEN regexp_matches(s, '(^| )({pats})( |$)') THEN '{a}' END")
con.execute(f"""CREATE OR REPLACE TABLE dn_match AS SELECT s, list_filter([{', '.join(case_sql)}], x -> x IS NOT NULL) AS agents FROM dn""")
con.execute("""CREATE OR REPLACE TABLE string_map AS
   SELECT d.s, CASE WHEN len(d.agents) > 1 THEN 'X'
                    WHEN regexp_matches(d.s, '(BLIND|PLACEBO|CODE NOT BROKEN|MATCHING|INVESTIGATIONAL|STUDY DRUG)') THEN 'BL'
                    WHEN a.alias IS NOT NULL THEN 'A' ELSE 'B' END AS tier,
          CASE WHEN len(d.agents)=1 THEN d.agents[1] END AS agent, array_to_string(d.agents, ';') AS agents_found
   FROM dn_match d LEFT JOIN alias a ON a.alias = d.s WHERE len(d.agents) >= 1""")
L.log("string tiers: " + str(con.execute("select tier, count(*) from string_map group by 1 order by 1").fetchall()))

# ---------------------------------------------------------------- study drug rows (all versions)
con.execute(f"""CREATE OR REPLACE TABLE ac_rows AS
   SELECT d.quarter, d.src_system, d.rid, d.drug_seq, upper(trim(d.role_cod)) AS role_cod, d.drugname, d.prod_ai,
          coalesce(m1.agent, m2.agent) AS agent,
          CASE WHEN 'A' IN (m1.tier, m2.tier) THEN 'A' WHEN 'B' IN (m1.tier, m2.tier) THEN 'B' ELSE 'X' END AS tier,
          -- coalesce: legacy rows have no PROD_AI, and NULL logic must not silently drop them
          coalesce(m1.tier IN ('X','BL'), false) OR coalesce(m2.tier IN ('X','BL'), false)
            OR coalesce(m1.agent IS NOT NULL AND m2.agent IS NOT NULL AND m1.agent<>m2.agent, false) AS ambiguous
   FROM drug d
   LEFT JOIN string_map m1 ON m1.s = {NORM.format(x='d.drugname')}
   LEFT JOIN string_map m2 ON m2.s = {NORM.format(x='d.prod_ai')}
   WHERE m1.s IS NOT NULL OR m2.s IS NOT NULL""")
con.execute("""CREATE OR REPLACE TABLE ac_sel AS SELECT r.*, s.caseid, s.fda_date, s.reporter_country,
        CAST(substr(r.quarter,1,4) AS INTEGER) AS fda_year
   FROM ac_rows r JOIN sel s ON s.quarter=r.quarter AND s.rid=r.rid
   WHERE NOT r.ambiguous AND r.agent IS NOT NULL""")
L.log("study-agent rows in selected versions by tier: " + str(con.execute("select tier, count(*) from ac_sel group by 1").fetchall()))
by_sys = dict(con.execute("select src_system, count(*) from ac_sel group by 1").fetchall())
L.log(f"study-agent rows in selected versions by system: {by_sys}")
assert by_sys.get("AERS", 0) > 0, "QC FAIL: no legacy AERS rows retained (NULL-logic regression)"
n_amb = con.execute("select count(*) from ac_rows where ambiguous").fetchone()[0]
n_nullamb = con.execute("select count(*) from ac_rows where ambiguous is null").fetchone()[0]
L.log(f"ambiguous study-agent rows excluded: {n_amb}; rows with NULL ambiguity flag: {n_nullamb}")
assert n_nullamb == 0, "QC FAIL: NULL ambiguity flags"

def dump(sql, path, params=None):
    cur = con.execute(sql, params or []); cols = [d[0] for d in cur.description]; data = cur.fetchall()
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(cols); w.writerows(data)
    L.log(f"wrote {os.path.basename(path)} ({len(data)} rows)")
    return data

# ---------------------------------------------------------------- 04 identity register
dump(f"""WITH hits AS (SELECT r.*, {NORM.format(x='r.drugname')} AS sd, {NORM.format(x='r.prod_ai')} AS sp FROM ac_rows r),
     sel_hits AS (SELECT h.* FROM hits h JOIN sel s ON s.quarter=h.quarter AND s.rid=h.rid)
   SELECT a.agent, a.alias, a.alias_type, a.source, a.rxcui,
          (SELECT count(*) FROM hits h WHERE h.sd=a.alias OR h.sp=a.alias) AS drug_rows_exact_all_versions,
          (SELECT count(DISTINCT quarter||'|'||rid) FROM sel_hits h WHERE h.sd=a.alias OR h.sp=a.alias) AS dedup_reports_exact,
          (SELECT count(*) FROM sel_hits h WHERE (h.sd=a.alias OR h.sp=a.alias) AND h.role_cod='PS') AS dedup_rows_PS,
          (SELECT count(*) FROM sel_hits h WHERE (h.sd=a.alias OR h.sp=a.alias) AND h.role_cod='SS') AS dedup_rows_SS,
          (SELECT count(*) FROM sel_hits h WHERE (h.sd=a.alias OR h.sp=a.alias) AND h.role_cod='C') AS dedup_rows_C,
          (SELECT count(*) FROM sel_hits h WHERE (h.sd=a.alias OR h.sp=a.alias) AND h.role_cod='I') AS dedup_rows_I,
          'A_exact' AS match_tier, 'PROPOSED' AS status
   FROM alias a ORDER BY a.agent, a.alias_type, a.alias""", ws("04_DRUG_IDENTITY", "04_ANTICOAGULANT_IDENTITY_REGISTER.csv"))
dump(f"""SELECT m.tier, m.agent, m.agents_found, m.s AS normalised_string,
          count(r.rid) AS drug_rows_all_versions,
          CASE m.tier WHEN 'B' THEN 'token match: candidate, needs review' WHEN 'X' THEN 'multiple study agents: excluded' WHEN 'BL' THEN 'blinded/placebo/investigational: exposure unknown, excluded' END AS register_note
   FROM string_map m LEFT JOIN ac_rows r ON {NORM.format(x='r.drugname')} = m.s OR {NORM.format(x='r.prod_ai')} = m.s
   WHERE m.tier IN ('B','X','BL') GROUP BY ALL ORDER BY m.tier DESC, drug_rows_all_versions DESC""",
     ws("04_DRUG_IDENTITY", "anticoagulant_ambiguity_register.csv"))
# near-miss strings (stem fragments not matched by any alias) - listed for review only, never mapped
dump("""SELECT s AS normalised_string, regexp_extract(s, '(WARFAR|APIXAB|ELIQ|RIVAROX|XAREL|DABIGA|PRADA|EDOXAB|SAVAYS|LIXIAN|COUMAD|JANTOV)') AS stem
   FROM dn WHERE regexp_matches(s, '(WARFAR|APIXAB|ELIQ|RIVAROX|XAREL|DABIGA|PRADA|EDOXAB|SAVAYS|LIXIAN|COUMAD|JANTOV)')
     AND s NOT IN (SELECT s FROM string_map) ORDER BY stem, s""", ws("04_DRUG_IDENTITY", "anticoagulant_near_miss_strings_for_review.csv"))

# ---------------------------------------------------------------- report x agent units
con.execute("""CREATE OR REPLACE TABLE ra AS SELECT quarter, rid, caseid, agent, fda_year, src_system,
      CASE WHEN bool_or(role_cod='PS') THEN 'PS' WHEN bool_or(role_cod='SS') THEN 'SS' WHEN bool_or(role_cod='I') THEN 'I'
           WHEN bool_or(role_cod='C') THEN 'C' ELSE 'UNK' END AS best_role,
      bool_and(tier='A') AS exact_only, list(DISTINCT drug_seq) AS seqs
   FROM ac_sel GROUP BY ALL""")
con.execute("""CREATE OR REPLACE TABLE multi AS SELECT quarter, rid, count(DISTINCT agent) n_agents,
      count(DISTINCT agent) FILTER (WHERE best_role IN ('PS','SS')) n_suspect_agents FROM ra GROUP BY ALL""")

# ---------------------------------------------------------------- indication mapping to MedDRA 29.1 PT
MD = cfg["source_roots_readonly"]["meddra_ascii_dir"]
con.execute(f"""CREATE OR REPLACE TABLE md_pt AS SELECT column0 AS pt_code, column1 AS pt_name FROM read_csv('{MD}/pt.asc', delim='$', header=false, quote='', all_varchar=true, auto_detect=false, columns={{'column0':'VARCHAR','column1':'VARCHAR','c2':'VARCHAR','c3':'VARCHAR','c4':'VARCHAR','c5':'VARCHAR','c6':'VARCHAR','c7':'VARCHAR','c8':'VARCHAR','c9':'VARCHAR','c10':'VARCHAR','c11':'VARCHAR'}}, null_padding=true, encoding='latin-1')""")
con.execute(f"""CREATE OR REPLACE TABLE md_llt AS SELECT column0 AS llt_code, column1 AS llt_name, column2 AS pt_code FROM read_csv('{MD}/llt.asc', delim='$', header=false, quote='', all_varchar=true, auto_detect=false, columns={{'column0':'VARCHAR','column1':'VARCHAR','column2':'VARCHAR','c3':'VARCHAR','c4':'VARCHAR','c5':'VARCHAR','c6':'VARCHAR','c7':'VARCHAR','c8':'VARCHAR','c9':'VARCHAR','c10':'VARCHAR','c11':'VARCHAR'}}, null_padding=true, encoding='latin-1')""")
con.execute(f"CREATE OR REPLACE TABLE ind_grp AS SELECT pt_name, indication_group FROM read_csv('{ws('05_CLINICAL_PHENOTYPES','candidate_indication_concept_terms.csv')}', header=true, all_varchar=true)")
con.execute("""CREATE OR REPLACE TABLE ind_link AS
   SELECT i.quarter, i.rid, i.indi_drug_seq AS drug_seq, i.indi_pt,
          coalesce(p.pt_name, p2.pt_name) AS pt_mapped,
          CASE WHEN p.pt_name IS NOT NULL THEN 'PT_exact' WHEN p2.pt_name IS NOT NULL THEN 'LLT_to_PT' ELSE 'UNMAPPED' END AS map_status
   FROM indi i
   JOIN (SELECT DISTINCT quarter, rid FROM ra) r ON r.quarter=i.quarter AND r.rid=i.rid
   LEFT JOIN md_pt p ON lower(p.pt_name)=lower(trim(i.indi_pt))
   LEFT JOIN (SELECT DISTINCT l.llt_name, pp.pt_name FROM md_llt l JOIN md_pt pp ON pp.pt_code=l.pt_code
              WHERE lower(l.llt_name) NOT IN (SELECT lower(pt_name) FROM md_pt)) p2 ON lower(p2.llt_name)=lower(trim(i.indi_pt))""")
con.execute("""CREATE OR REPLACE TABLE ind_link_g AS SELECT l.*, coalesce(g.indication_group,
          CASE WHEN l.map_status='UNMAPPED' THEN 'I8_UNMAPPED_TEXT' ELSE 'I9_OTHER_SPECIFIED' END) AS indication_group
   FROM ind_link l LEFT JOIN ind_grp g ON g.pt_name=l.pt_mapped""")

# drug-specific linkage per report x agent
con.execute("""CREATE OR REPLACE TABLE ra_ind AS
   WITH rep_has AS (SELECT DISTINCT quarter, rid FROM ind_link),
        lk AS (SELECT a.quarter, a.rid, a.agent, list(DISTINCT g.indication_group) FILTER (WHERE g.indication_group IS NOT NULL) grps,
                      count(g.indi_pt) n_ind_rows
               FROM (SELECT quarter, rid, agent, unnest(seqs) AS drug_seq FROM ra) a
               LEFT JOIN ind_link_g g ON g.quarter=a.quarter AND g.rid=a.rid AND g.drug_seq=a.drug_seq GROUP BY ALL),
        repg AS (SELECT quarter, rid, list(DISTINCT indication_group) rep_grps FROM ind_link_g GROUP BY ALL)
   SELECT ra.*, lk.grps, lk.n_ind_rows, (h.rid IS NOT NULL) AS report_has_any_indi, repg.rep_grps
   FROM ra JOIN lk USING (quarter, rid, agent)
   LEFT JOIN rep_has h USING (quarter, rid) LEFT JOIN repg USING (quarter, rid)""")
con.execute("""CREATE OR REPLACE TABLE ra_status AS SELECT *,
     list_filter(coalesce(grps, []), x -> x NOT IN ('I0_UNKNOWN_INDICATION','I5_ANTICOAGULATION_NONSPECIFIC','I8_UNMAPPED_TEXT')) AS informative,
     CASE WHEN n_ind_rows > 0 THEN 'LINKED' WHEN report_has_any_indi THEN 'UNLINKED_REPORT_HAS_OTHER_INDI' ELSE 'NO_INDI_IN_REPORT' END AS link_status
   FROM ra_ind""")
con.execute("""CREATE OR REPLACE TABLE ra_final AS SELECT *,
     CASE WHEN link_status<>'LINKED' THEN 'MISSING_UNLINKED'
          WHEN len(informative)=0 THEN 'LINKED_NONINFORMATIVE_ONLY'
          WHEN len(list_distinct(list_transform(informative, x -> CASE WHEN x LIKE 'I1%' OR x LIKE 'I6%' THEN 'AF_OR_STROKE_PREVENTION' WHEN x LIKE 'I2%' THEN 'VTE' WHEN x LIKE 'I3%' THEN 'VALVE' WHEN x LIKE 'I4%' THEN 'TE_UNSPEC' ELSE 'OTHER' END)))>1 THEN 'LINKED_MULTIPLE_INDICATION_DOMAINS'
          ELSE 'LINKED_SINGLE_INFORMATIVE_DOMAIN' END AS indication_status,
     list_contains(informative,'I1_ATRIAL_FIBRILLATION_OR_FLUTTER') OR list_contains(informative,'I1b_STROKE_OR_EMBOLISM_PREVENTION') AS ind_af,
     len(list_filter(informative, x -> x LIKE 'I2%'))>0 AS ind_vte_any,
     list_contains(informative,'I2a_DEEP_VEIN_THROMBOSIS') AS ind_dvt, list_contains(informative,'I2b_PULMONARY_EMBOLISM') AS ind_pe,
     list_contains(informative,'I2d_VTE_PROPHYLAXIS_INCL_ORTHOPAEDIC') AS ind_vte_proph,
     list_contains(informative,'I3_MECHANICAL_OR_PROSTHETIC_VALVE') AS ind_valve,
     list_contains(informative,'I4_THROMBOSIS_OR_EMBOLISM_UNSPECIFIED') AS ind_te_unspec,
     list_contains(informative,'I9_OTHER_SPECIFIED') AS ind_other,
     list_contains(informative,'I6_PRIOR_STROKE_OR_TIA_SECONDARY_PREVENTION') AS ind_prior_stroke,
     list_contains(coalesce(grps,[]),'I0_UNKNOWN_INDICATION') AS ind_unknown_pt,
     coalesce(list_contains(rep_grps,'I1_ATRIAL_FIBRILLATION_OR_FLUTTER'),false) AS report_level_af_any_drug
   FROM ra_status""")
con.execute(f"COPY (SELECT quarter, rid, caseid, agent, fda_year, src_system, best_role, exact_only, link_status, indication_status, ind_af, ind_vte_any, ind_dvt, ind_pe, ind_vte_proph, ind_valve, ind_te_unspec, ind_other, ind_prior_stroke, ind_unknown_pt FROM ra_final) TO '{DER}/report_agent_indication_status.parquet' (FORMAT parquet)")

PER = """CASE WHEN fda_year<=2009 THEN '2004-2009' WHEN fda_year<=2012 THEN '2010-2012' WHEN fda_year<=2016 THEN '2013-2016'
              WHEN fda_year<=2020 THEN '2017-2020' ELSE '2021-2025' END"""
AGG = """count(*) n_report_agent_units,
   count(*) FILTER (WHERE link_status='LINKED') n_linked, round(avg((link_status='LINKED')::INT),4) p_linked,
   count(*) FILTER (WHERE link_status='UNLINKED_REPORT_HAS_OTHER_INDI') n_unmatched_drug_seq,
   count(*) FILTER (WHERE link_status='NO_INDI_IN_REPORT') n_no_indi_in_report,
   count(*) FILTER (WHERE indication_status='LINKED_NONINFORMATIVE_ONLY') n_noninformative_only,
   count(*) FILTER (WHERE indication_status='LINKED_SINGLE_INFORMATIVE_DOMAIN') n_single_informative,
   count(*) FILTER (WHERE indication_status='LINKED_MULTIPLE_INDICATION_DOMAINS') n_multiple_domains,
   count(*) FILTER (WHERE ind_af) n_af, count(*) FILTER (WHERE ind_vte_any) n_vte_any, count(*) FILTER (WHERE ind_dvt) n_dvt,
   count(*) FILTER (WHERE ind_pe) n_pe, count(*) FILTER (WHERE ind_vte_proph) n_vte_prophylaxis, count(*) FILTER (WHERE ind_valve) n_valve,
   count(*) FILTER (WHERE ind_te_unspec) n_te_unspecified, count(*) FILTER (WHERE ind_other) n_other_specified,
   count(*) FILTER (WHERE ind_unknown_pt) n_unknown_indication_pt, count(*) FILTER (WHERE ind_prior_stroke) n_prior_stroke_tia,
   round(avg((indication_status IN ('LINKED_SINGLE_INFORMATIVE_DOMAIN','LINKED_MULTIPLE_INDICATION_DOMAINS'))::INT),4) p_informative,
   count(*) FILTER (WHERE report_level_af_any_drug AND NOT ind_af) n_af_only_via_other_drug_in_report"""
dump(f"""SELECT 'agent_x_year_x_role' AS stratum_type, agent, fda_year::VARCHAR AS calendar_year, best_role AS drug_role, {AGG}
         FROM ra_final GROUP BY ALL
         UNION ALL SELECT 'agent_x_year_anyrole', agent, fda_year::VARCHAR, 'ANY', {AGG} FROM ra_final GROUP BY ALL
         UNION ALL SELECT 'agent_x_period_x_role', agent, {PER}, best_role, {AGG} FROM ra_final GROUP BY ALL
         UNION ALL SELECT 'agent_overall_x_role', agent, 'ALL', best_role, {AGG} FROM ra_final GROUP BY ALL
         UNION ALL SELECT 'agent_overall', agent, 'ALL', 'ANY', {AGG} FROM ra_final GROUP BY ALL
         ORDER BY 1,2,3,4""", ws("09_RESULTS", "05_INDICATION_LINKAGE_FEASIBILITY.csv"))
dump(f"""SELECT agent, src_system AS reporting_system, {PER} AS reporting_period,
            CASE WHEN best_role IN ('PS','SS') THEN 'SUSPECT(PS/SS)' ELSE 'CONCOMITANT/INTERACTING' END AS role_group,
            count(*) n_units,
            round(avg((link_status<>'LINKED')::INT),4) p_missing_or_unlinked,
            round(avg((link_status='UNLINKED_REPORT_HAS_OTHER_INDI')::INT),4) p_unmatched_drug_seq,
            round(avg((link_status='NO_INDI_IN_REPORT')::INT),4) p_no_indi_in_report,
            round(avg((indication_status='LINKED_NONINFORMATIVE_ONLY')::INT),4) p_noninformative_only,
            round(avg((indication_status IN ('MISSING_UNLINKED','LINKED_NONINFORMATIVE_ONLY'))::INT),4) p_effectively_missing_C4,
            round(avg((indication_status='LINKED_MULTIPLE_INDICATION_DOMAINS')::INT),4) p_multiple_domains_C3
         FROM ra_final GROUP BY ALL ORDER BY 1,2,3,4""", ws("09_RESULTS", "06_INDICATION_MISSINGNESS_SUMMARY.csv"))
# indication term frequencies (indication side only) per agent
dump("""SELECT * FROM (SELECT a.agent, g.indication_group, g.pt_mapped, g.map_status, count(DISTINCT a.quarter||'|'||a.rid) n_reports
   FROM (SELECT quarter, rid, agent, unnest(seqs) AS drug_seq FROM ra) a
   JOIN ind_link_g g ON g.quarter=a.quarter AND g.rid=a.rid AND g.drug_seq=a.drug_seq
   GROUP BY a.agent, g.indication_group, g.pt_mapped, g.map_status) t
   QUALIFY row_number() OVER (PARTITION BY agent ORDER BY n_reports DESC) <= 60 ORDER BY agent, n_reports DESC""",
     ws("09_RESULTS", "indication_terms_top60_by_agent.csv"))
dump("""SELECT map_status, count(*) n_rows, count(DISTINCT indi_pt) n_distinct_strings FROM ind_link GROUP BY 1""",
     ws("08_VALIDATION", "indication_meddra_mapping_status.csv"))
# multiple indications per drug, multiple anticoagulants per report
dump("""SELECT agent, CASE WHEN n_ind_rows=0 THEN '0' WHEN n_ind_rows=1 THEN '1' WHEN n_ind_rows=2 THEN '2' ELSE '3+' END n_indication_rows_for_agent,
        count(*) n FROM ra_final GROUP BY ALL ORDER BY 1,2""", ws("09_RESULTS", "indications_per_agent_distribution.csv"))
dump("""SELECT n_agents, n_suspect_agents, count(*) n_reports FROM multi GROUP BY ALL ORDER BY 1,2""",
     ws("09_RESULTS", "multiple_anticoagulant_reports.csv"))
dump("""SELECT a.agent, b.agent AS co_reported_agent, count(*) n_reports FROM ra a JOIN ra b USING (quarter, rid)
        WHERE a.agent<b.agent GROUP BY ALL ORDER BY 3 DESC""", ws("09_RESULTS", "anticoagulant_co_reporting_pairs.csv"))
# exposure (report counts only) for comparator feasibility
dump(f"""SELECT agent, fda_year, count(*) n_any_role, count(*) FILTER (WHERE best_role='PS') n_ps, count(*) FILTER (WHERE best_role IN ('PS','SS')) n_suspect,
        count(*) FILTER (WHERE best_role IN ('PS','SS') AND ind_af) n_suspect_af, count(*) FILTER (WHERE best_role IN ('PS','SS') AND ind_vte_any) n_suspect_vte,
        count(*) FILTER (WHERE best_role IN ('PS','SS') AND ind_valve) n_suspect_valve,
        count(*) FILTER (WHERE best_role IN ('PS','SS') AND (q.n_agents=1)) n_suspect_single_anticoag,
        count(*) FILTER (WHERE best_role IN ('PS','SS') AND reporter_us) n_suspect_us
     FROM (SELECT f.*, coalesce(s.reporter_country IN ('US','USA','UNITED STATES'), false) AS reporter_us FROM ra_final f
           JOIN sel s ON s.quarter=f.quarter AND s.rid=f.rid) x JOIN multi q USING (quarter, rid)
     GROUP BY ALL ORDER BY 1,2""", ws("09_RESULTS", "exposure_counts_by_agent_year.csv"))
# cross-version consistency of agent-specific indication (all versions of cases whose selected version has the agent)
con.execute("""CREATE OR REPLACE TABLE allv AS
   SELECT r.quarter, r.rid, r.agent, dm.caseid, r.drug_seq FROM ac_rows r
   JOIN read_parquet('""" + PQ + """/demo/*/*.parquet', hive_partitioning=true) dm ON dm.quarter=r.quarter AND dm.rid=r.rid
   WHERE NOT r.ambiguous AND r.agent IS NOT NULL AND dm.caseid IN (SELECT caseid FROM ra)""")
con.execute(f"""CREATE OR REPLACE TABLE allv_ind AS
   SELECT v.caseid, v.agent, v.quarter, v.rid,
          list_sort(list(DISTINCT coalesce(g.indication_group,'NONE'))) grpset
   FROM allv v LEFT JOIN (SELECT i.quarter, i.rid, i.indi_drug_seq drug_seq, coalesce(gg.indication_group, 'OTHER') indication_group
                          FROM indi i JOIN (SELECT DISTINCT quarter, rid FROM allv) k USING (quarter, rid)
                          LEFT JOIN ind_grp gg ON lower(gg.pt_name)=lower(trim(i.indi_pt))) g
     ON g.quarter=v.quarter AND g.rid=v.rid AND g.drug_seq=v.drug_seq GROUP BY ALL""")
dump("""WITH o AS (SELECT *, row_number() OVER (PARTITION BY caseid, agent ORDER BY quarter DESC, try_cast(rid AS BIGINT) DESC) k FROM allv_ind),
     p AS (SELECT a.agent, a.grpset cur, b.grpset prev FROM o a JOIN o b ON a.caseid=b.caseid AND a.agent=b.agent AND a.k=1 AND b.k=2)
   SELECT agent, count(*) n_cases_with_prior_version, count(*) FILTER (WHERE cur<>prev) n_indication_set_changed,
          round(avg((cur<>prev)::INT),4) p_changed,
          count(*) FILTER (WHERE list_contains(prev,'NONE') AND NOT list_contains(cur,'NONE')) n_missing_to_present,
          count(*) FILTER (WHERE NOT list_contains(prev,'NONE') AND list_contains(cur,'NONE')) n_present_to_missing
   FROM p GROUP BY 1 ORDER BY 1""", ws("08_VALIDATION", "indication_cross_version_consistency.csv"))
L.close()
