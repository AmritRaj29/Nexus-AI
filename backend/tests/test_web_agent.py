from unittest.mock import patch, AsyncMock
import os
import io
import zipfile
from test_api import WorkspaceFixture
from app.web_agent import Source, package, audit
from app.providers.google_ai import TEXT


def sample():
    return Source(
        html="<html><body><h1>Birds</h1><button>Start</button></body></html>",
        css="body{background:white;color:black}button{transition:color .2s}",
        js='document.querySelector("button").addEventListener("click",e=>e.target.textContent="Done")',
    )


class AgentTests(WorkspaceFixture):
    brief = {"model": "local", "task": "Make a quiz"}

    def test_package_and_export(self):
        files, preview = package(sample())
        self.assertIn("sha256-", preview)
        self.assertIn('src="app.js"', files["index.html"])
        self.assertIn('href="style.css"', files["index.html"])
        r = self.client.post("/api/studio/export", json=dict(files=files, revision=0))
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            self.assertEqual({k: z.read(k).decode() for k in z.namelist()}, files)

    def test_reject_active_markup(self):
        for item in [
            "<iframe></iframe>",
            '<a onclick="x()">x</a>',
            '<img src="https://example.org">',
            "<script>alert(1)</script>",
            '<meta http-equiv="refresh" content="0">',
        ]:
            s = sample()
            s.html = s.html.replace("<h1>", item + "<h1>")
            with self.assertRaises(ValueError):
                package(s)

    def test_repair_feedback(self):
        with patch(
            "app.web_agent.write", new=AsyncMock(return_value=sample())
        ) as write, patch(
            "app.web_agent.audit",
            side_effect=[
                dict(widths=[360], issues=["overflow"]),
                dict(widths=[360], issues=[]),
            ],
        ):
            d = self.client.post("/api/studio/generate", json=self.brief).json()
            self.assertTrue(d["repaired"])
            self.assertEqual(write.await_count, 2)
            self.assertEqual(write.call_args.args[2], ["overflow"])
            self.assertEqual(self.client.get("/api/studio").json()["revision"], 0)

    def test_keep_best(self):
        with patch(
            "app.web_agent.write", new=AsyncMock(side_effect=[sample(), ValueError()])
        ), patch(
            "app.web_agent.audit", return_value=dict(widths=[360], issues=["error"])
        ):
            d = self.client.post("/api/studio/generate", json=self.brief).json()
            self.assertEqual(d["attempts"], 2)
            self.assertFalse(d["repaired"])

    def test_revision(self):
        s = sample()
        raw = "\n".join(
            f"```{lang}\n{code}\n```" for lang, code in s.model_dump().items()
        )
        with patch(
            "app.web_agent.google_ai.reply", new=AsyncMock(return_value=raw)
        ) as reply, patch(
            "app.web_agent.audit", return_value=dict(widths=[360], issues=["error"])
        ):
            r = self.client.post(
                "/api/studio/generate",
                json={
                    **self.brief,
                    "model": next(iter(TEXT)),
                    "previous": s.model_dump(),
                    "repair": False,
                },
            )
            self.assertEqual(r.status_code, 200)
            reply.assert_awaited_once()
            self.assertIn("Birds", reply.call_args.args[0][0]["content"])

    def test_real_browser(self):
        s = sample()
        review = audit(package(s)[1])
        if (
            not review["widths"]
            and not os.getenv("CI")
            and not os.getenv("NEXUS_TEST_CHROMIUM")
        ):
            self.skipTest("Browser unavailable")
        self.assertEqual(review["issues"], [])
        self.assertEqual(review["clicks"], 3)
        self.assertEqual(len(review["images"]), 3)
        s.css = "body{width:1700px;background:#fff;color:#eee}"
        s.js = "throw Error('broken')"
        problems = " ".join(audit(package(s)[1])["issues"])
        for expected in ["broken", "overflow", "contrast", "no button"]:
            self.assertIn(expected, problems)

    def test_body_fragment_is_packaged(self):
        site = sample()
        site.html = "<main><h1>Tempo</h1><button>Add</button></main>"
        files, _ = package(site)
        self.assertTrue(files["index.html"].endswith("</html>"))
        site.html = "<main><h1>Partial"
        with self.assertRaises(ValueError):
            package(site)

    def test_missing_heading_uses_authored_title(self):
        for markup in [
            "<title>Glacier</title><body><button>Go</button></body>",
            "<main><h2>Glacier</h2></main>",
            "<title>Glacier</title><main><div>Glacier</div></main>",
        ]:
            site = sample()
            site.html = markup
            files, preview = package(site)
            for content in (files["index.html"], preview):
                self.assertEqual(content.count("<h1>Glacier</h1>"), 1)

    def test_measured_repair(self):
        site = sample()
        site.css += "button{color:#fff;background:#eee}"
        with patch("app.web_agent.write", new=AsyncMock(return_value=site)) as write:
            data = self.client.post("/api/studio/generate", json=self.brief).json()
            if (
                not data["widths"]
                and not os.getenv("CI")
                and not os.getenv("NEXUS_TEST_CHROMIUM")
            ):
                self.skipTest("Browser unavailable")
            self.assertEqual(data["issues"], [])
            self.assertIn("color: black !important", data["files"]["style.css"])
            write.assert_awaited_once()

    def test_zip_recheck_no_model(self):
        import base64

        site = sample()
        files, _ = package(site)
        files["index.html"] = files["index.html"].replace("Birds", "Birds · उड़ान")
        blob = self.client.post(
            "/api/studio/export", json={"files": files, "revision": 0}
        ).content
        with patch("app.web_agent.write", new=AsyncMock()) as model, patch(
            "app.web_agent.audit",
            return_value=dict(widths=[], clicks=0, images=[], issues=["No browser"]),
        ):
            result = self.client.post(
                "/api/studio/review", json={"archive": base64.b64encode(blob).decode()}
            )
            self.assertEqual(result.json()["files"], files)
            self.assertEqual(result.json()["attempts"], 0)
            model.assert_not_awaited()
            self.assertEqual(
                self.client.post(
                    "/api/studio/review", json={"archive": "broken"}
                ).status_code,
                422,
            )

    def test_no_generation_retry_when_browser_unavailable(self):
        with patch(
            "app.web_agent.write", new=AsyncMock(return_value=sample())
        ) as model, patch(
            "app.web_agent.audit",
            return_value=dict(widths=[], clicks=0, images=[], issues=["No browser"]),
        ):
            result = self.client.post("/api/studio/generate", json=self.brief)
            self.assertEqual(result.json()["attempts"], 1)
            model.assert_awaited_once()

    def test_fallback_after_crash(self):
        from app import web_review
        from playwright.sync_api import Error

        with patch.dict(
            os.environ, {"NEXUS_REVIEW_BROWSER": "", "NEXUS_TEST_CHROMIUM": ""}
        ), patch.object(web_review, "sync_playwright") as pw, patch.object(
            web_review, "measure", side_effect=[Error("closed"), {"widths": [360]}]
        ):
            self.assertEqual(web_review.inspect("hello")["widths"], [360])
            self.assertEqual(
                pw.return_value.__enter__.return_value.chromium.launch.call_count, 2
            )
