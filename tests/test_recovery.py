import math
import re
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import synthetic as demo
from src.recovered import (archive, bibliography, document_parts, harmonize, historical,
                           identity, intervals, models, multiplicity, precision,
                           reference_dates, sensitivity, support, token_rules)


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.path = cls.root / "input.txt"
        demo.fixture(cls.path)
        cls.db = demo.build(cls.path)
        cls.frame = cls.db.sql("SELECT * FROM outcomes WHERE best_role='PS'").df()
        cls.frame["archive_period"] = "2017_2020"
        cls.frame["sex_group"] = "F"
        cls.frame["reporter_region"] = "US"

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls.temp.cleanup()

    def scalar(self, query):
        return self.db.sql(query).fetchall()[0][0]

    def test_header(self):
        self.assertEqual(archive.header_cols(self.path)[0], "rid")
        self.assertEqual(archive.count_lines(self.path), 603)

    def test_duplicate(self):
        p = self.root / "duplicates"
        p.write_text(self.path.read_text() + "11$1$1$WARFARIN\n")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            demo.ingest(p)

    def test_schema(self):
        p = self.root / "bad"
        p.write_text("rid$agent\n")
        with self.assertRaisesRegex(ValueError, "columns"):
            demo.ingest(p)

    def test_selection(self):
        self.assertEqual(self.scalar("SELECT rid FROM selected WHERE caseid='1000'"), "1000")

    def test_deletion(self):
        self.assertTrue(self.scalar("SELECT fda_deleted FROM selected WHERE rid='12'"))
        self.assertEqual(self.scalar("SELECT count(*) FROM outcomes WHERE rid='12'"), 0)

    def test_role_hierarchy(self):
        self.assertEqual(self.scalar("SELECT best_role FROM outcomes WHERE rid='1000'"), "PS")

    def test_two_agents(self):
        self.assertEqual(self.scalar("SELECT count(*) FROM outcomes WHERE rid='1001'"), 2)
        self.assertEqual(len(self.frame), 600)

    def test_sequence(self):
        self.assertEqual(self.scalar("SELECT DISTINCT link_status FROM outcomes WHERE rid='1001'"),
                         "UNLINKED_REPORT_HAS_OTHER_INDI")

    def test_outcomes(self):
        self.assertEqual(self.db.sql("SELECT broad_c4, strict_c4 FROM outcomes WHERE rid IN ('1000','1002','1004') ORDER BY rid").fetchall(),
                         [(1, 1), (1, 0), (0, 0)])
        self.assertTrue((self.frame.strict_c4 <= self.frame.broad_c4).all())

    def test_wilson(self):
        low, high = intervals.wilson(5, 10)
        self.assertAlmostEqual(low, .23659309)
        self.assertAlmostEqual(high, 1 - low)
        self.assertEqual(intervals.wilson(0, 8)[0], 0)
        with self.assertRaises(ValueError):
            intervals.wilson(11, 10)

    def test_holm(self):
        p = [.04, .01, .03]
        self.assertEqual(historical.holm(p), [.06, .03, .06])
        np.testing.assert_allclose(np.exp(multiplicity.holm_log(np.log(p))), historical.holm(p))
        self.assertEqual(historical.bonferroni([.1, .8]), [.2, 1])
        np.testing.assert_allclose(historical.bh([.1, .8]), [.2, .8])
        self.assertEqual(historical.quantile7([1, 3], .5), 2)

    def test_extreme_tail(self):
        p = [-1000, -999, -999, -.01]
        np.testing.assert_allclose(precision.independent_holm(p), multiplicity.holm_log(p))
        with self.assertRaises(ValueError):
            precision.independent_holm([1])

    def test_age(self):
        self.assertTrue(math.isnan(harmonize.age_years(None, "YR")))
        self.assertTrue(math.isnan(harmonize.age_years(121, "YR")))
        self.assertEqual(harmonize.age_years(24, "MON"), 2)
        self.assertEqual(harmonize.age_group(np.nan), "UNKNOWN")

    def test_region(self):
        self.assertEqual(harmonize.normalize_country("usa"), "US")
        self.assertEqual(harmonize.normalize_country("XX"), "UNKNOWN")
        self.assertEqual(harmonize.period(2021), "2021_2025")

    def test_identity(self):
        self.assertTrue(identity.exact_term(" alpha  5", "Alpha"))
        self.assertFalse(identity.exact_term("alphabet", "Alpha"))
        token_rules.configure(neutral=set(), tokens={"A": {"ALPHA"}}, aliases={"ALPHA": ("A", "generic")},
                              salts=set(), blind=re.compile("BLIND"), reversal=re.compile("REVERSAL"),
                              combo=re.compile("PLUS"))
        self.assertEqual(token_rules.classify("ALPHA 5MG", "B", "A", "A")[0], "VERIFIED_EXACT_INGREDIENT")
        self.assertEqual(token_rules.classify("ALPHA PLUS BETA", "B", "A", "A")[1], "excluded")

    def test_common_support(self):
        f = self.frame
        self.assertEqual(support.qualify_support(f, "broad_c4", "synthetic", 10)[1],
                         sensitivity.common_periods(f, "broad_c4"))
        self.assertIsNone(models.common_target(f[f.agent != "WARFARIN"]))
        self.assertIsNone(models.common_target(f, 121))
        self.assertEqual(models.common_target(f).weight.sum(), 1)

    def test_specification(self):
        f = self.frame.copy()
        f.loc[f.index[0], "archive_period"] = "2021_2025"
        formula = sensitivity.make_formula(f, "y", "spline", True)
        self.assertIn('reference="WARFARIN"', formula)
        self.assertIn(" * ", formula)
        self.assertIn("bs(age_years, df=4, degree=3)", formula)
        self.assertIn("+ age_years", sensitivity.make_formula(f, "y", "continuous"))

    def test_clustered_fit(self):
        fit = models.fit_model(self.frame, "broad_c4", "SYNTHETIC")
        self.assertEqual(fit["result"].cov_type, "cluster")
        self.assertEqual(models.MODEL_ROWS[-1]["clusters"], 600)
        self.assertEqual(multiplicity.agent_from_term("C(agent)[T.A]"), "A")

    def test_document_helpers(self):
        self.assertTrue(document_parts.is_comment_part("word/comments.xml"))
        self.assertEqual(bibliography.normalize_doi("https://doi.org/10.X/A."), "10.x/a")
        self.assertEqual(reference_dates.metadata_years({"issued": {"date-parts": [[2020]]}}), ["2020"])

    def test_determinism(self):
        a, b = self.root / "first", self.root / "second"
        demo.run(a)
        demo.run(b)
        self.assertEqual((a / "SHA256SUMS").read_bytes(), (b / "SHA256SUMS").read_bytes())
        self.assertEqual(len(models.CONTRASTS), 10)
        np.testing.assert_allclose([r["holm_log_p"] for r in models.CONTRASTS],
                                   precision.independent_holm([r["log_p"] for r in models.CONTRASTS]))
        for row in models.MARGINALS:
            expected = self.frame.loc[self.frame.agent == row["agent"], "broad_c4"].mean()
            self.assertAlmostEqual(row["adjusted_probability"], expected)


    def test_sheet_contract(self):
        from types import SimpleNamespace
        from src.recovered.evidence import rows_from_sheet
        sheet = SimpleNamespace(title="Synthetic", values=[["key"], [None], ["A"]])
        self.assertEqual(rows_from_sheet(sheet), [{"key": "A"}])
        sheet.values = [["key", "key"]]
        with self.assertRaises(RuntimeError):
            rows_from_sheet(sheet)

    def test_schema_contract(self):
        from src.recovered import schema
        schema.CON = self.db
        schema.require_columns("demo", ["rid", "caseid"])
        with self.assertRaisesRegex(RuntimeError, "Missing columns"):
            schema.require_columns("demo", ["unknown_field"])

    def test_precision_display(self):
        self.assertEqual(precision.max_error([1, 2], [1, 4]), 2)
        self.assertEqual(precision.format_p(-900), "<1e-300")

    def test_archive_integrity(self):
        import zipfile
        from src.recovered import archive_integrity as audit
        from src.recovered.document_integrity import protected_parts
        for content in (b"fixture", b"altered"):
            path = self.root / content.decode()
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("word/media/test", content)
                z.writestr("FINAL_SHA256_MANIFEST.csv", "relative_path,sha256,size_bytes\n"
                           + "word/media/test," + audit.sha_bytes(b"fixture") + ",7\n")
            self.assertEqual(protected_parts(path), {"word/media/test": audit.sha_bytes(content)})
            with zipfile.ZipFile(path) as z:
                self.assertEqual(audit.read_member(z, "test"), content)
                if content == b"fixture":
                    self.assertEqual(len(audit.verify_archive(z, 1)), 1)
                else:
                    with self.assertRaises(RuntimeError):
                        audit.verify_archive(z, 1)

    def test_multistratum_fit(self):
        f = self.frame.copy()
        j = f.rid.astype(int)
        f["archive_period"] = np.where(j % 3 == 0, "2017_2020", "2021_2025")
        f["sex_group"] = np.where(j % 7 < 3, "F", "M")
        f["reporter_region"] = np.where(j % 11 < 6, "US", "NON_US")
        result = models.fit_model(f, "broad_c4", "SYNTHETIC_STRATA")
        self.assertEqual(result["formula"], sensitivity.make_formula(f, "broad_c4"))
        target = models.common_target(f)
        self.assertGreater(len(target), 1)
        self.assertAlmostEqual(target.weight.sum(), 1)
