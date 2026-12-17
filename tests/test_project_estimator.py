import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ESTIMATOR_JS = ROOT / "project-estimator.js"
INDEX_HTML = ROOT / "index.html"
ESTIMATOR_CSS = ROOT / "project-estimator.css"


class ProjectEstimatorMathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("node"):
            raise unittest.SkipTest("Node.js is required to exercise the production estimator module")

    def calculate(self, architecture, accelerated=False, addons=None):
        payload = json.dumps({
            "architecture": architecture,
            "accelerated": accelerated,
            "addons": addons or [],
        })
        script = (
            "const e=require('./project-estimator.js');"
            "let p='';process.stdin.setEncoding('utf8');"
            "process.stdin.on('data',x=>p+=x);"
            "process.stdin.on('end',()=>{const x=JSON.parse(p);"
            "process.stdout.write(JSON.stringify(e.calculateEstimate(x.architecture,x.accelerated,x.addons)));});"
        )
        result = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            input=payload,
            text=True,
            capture_output=True,
            check=True,
        )
        return json.loads(result.stdout)

    def test_all_architecture_base_prices_and_days(self):
        expected = {
            "nextjs": (2500, 14),
            "agents": (1800, 10),
            "workflow": (1200, 7),
            "modernization": (4500, 21),
        }
        for key, values in expected.items():
            with self.subTest(architecture=key):
                estimate = self.calculate(key)
                self.assertEqual((estimate["investment"], estimate["days"]), values)

    def test_addons_are_summed_once_and_acceleration_applies_25_percent(self):
        estimate = self.calculate("nextjs", True, ["database", "payments", "database"])
        self.assertEqual(estimate["addonTotal"], 800)
        self.assertEqual(estimate["accelerationFee"], 825)
        self.assertEqual(estimate["investment"], 4125)
        self.assertEqual(estimate["days"], 9)
        self.assertEqual(len(estimate["addons"]), 2)

    def test_rag_addon_and_standard_delivery(self):
        estimate = self.calculate("workflow", False, ["rag"])
        self.assertEqual(estimate["investment"], 1950)
        self.assertEqual(estimate["days"], 7)
        self.assertEqual(estimate["accelerationFee"], 0)

    def test_invalid_architecture_or_addon_is_rejected(self):
        for args in (("unknown", False, []), ("nextjs", False, ["unknown"])):
            with self.subTest(args=args):
                payload = json.dumps({"architecture": args[0], "accelerated": args[1], "addons": args[2]})
                script = (
                    "const e=require('./project-estimator.js');"
                    "let p='';process.stdin.on('data',x=>p+=x);"
                    "process.stdin.on('end',()=>{const x=JSON.parse(p);"
                    "try{e.calculateEstimate(x.architecture,x.accelerated,x.addons);process.exit(0);}"
                    "catch(err){process.exit(7);}});"
                )
                result = subprocess.run(["node", "-e", script], cwd=ROOT, input=payload, text=True)
                self.assertEqual(result.returncode, 7)


class ProjectEstimatorDomRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = INDEX_HTML.read_text(encoding="utf-8")
        cls.css = ESTIMATOR_CSS.read_text(encoding="utf-8")
        cls.js = ESTIMATOR_JS.read_text(encoding="utf-8")

    def test_estimator_is_before_existing_inquiry_form(self):
        self.assertLess(self.html.index('id="project-estimator"'), self.html.index('id="inquiry-form"'))
        for selector in ("nextjs", "agents", "workflow", "modernization"):
            self.assertIn(f'data-architecture="{selector}"', self.html)
        self.assertIn('id="estimator-lock"', self.html)

    def test_estimator_preserves_supabase_pipeline_without_mailto(self):
        self.assertIn("/rest/v1/portfolio_inquiries", self.html)
        self.assertIn('method: "POST"', self.html)
        self.assertIn('name="project_tier"', self.html)
        self.assertIn('name="project_brief"', self.html)
        self.assertNotIn("mailto:", self.html)

    def test_accessibility_touch_targets_and_responsive_layout(self):
        self.assertIn('aria-pressed="true"', self.html)
        self.assertIn('aria-live="polite"', self.html)
        self.assertRegex(self.css, r"\.estimator-choice\s*\{[^}]*min-height:\s*64px")
        self.assertRegex(self.css, r"\.estimator-cta\s*\{[^}]*min-height:\s*48px")
        self.assertIn("@media(max-width:700px)", self.css)
        self.assertIn("focus-visible", self.css)

    def test_scope_handoff_sets_tier_and_exact_breakdown(self):
        self.assertIn('tier.value = estimate.tier', self.js)
        self.assertIn('brief.value = breakdown', self.js)
        self.assertIn('"Estimated Investment: " + formatCurrency(estimate.investment)', self.js)
        self.assertIn('form.scrollIntoView({ behavior: "smooth"', self.js)

    def test_compliance_footer_and_contact_guardrails_remain(self):
        self.assertIn("71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom", self.html)
        self.assertNotRegex(self.html, re.compile(re.escape(chr(43) + "92") + "|" + re.escape("wa" + ".me") + "|" + re.escape("api." + "whats" + "app.com"), re.I))


if __name__ == "__main__":
    unittest.main()
