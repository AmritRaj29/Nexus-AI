from unittest.mock import patch, AsyncMock
import json
import os
import httpx
from lxml import html
from test_api import WorkspaceFixture
from app.sites import Design, build, inspect_site, WIDTHS, COLORS
from app.config import settings


def sample():
    return dict(
        brand="Cedar",
        theme="light",
        accent="orange",
        typography="editorial",
        composition="split",
        artwork="sunset",
        eyebrow="The neighborhood bakery",
        headline="Bread worth waking up for.",
        intro="Explore the morning bake, from a slow-fermented country loaf to a cardamom bun.",
        action="Explore the menu",
        sections=[
            dict(
                heading="Morning menu",
                layout="grid",
                items=[
                    dict(
                        title="Country sourdough",
                        body="A crisp crust and a soft, open crumb.",
                    ),
                    dict(
                        title="Cardamom bun", body="Twisted with warm spice and sugar."
                    ),
                ],
            ),
            dict(
                heading="Questions",
                layout="faq",
                items=[
                    dict(
                        title="What contains gluten?",
                        body="All breads on this menu use wheat.",
                    )
                ],
            ),
        ],
    )


class Sites(WorkspaceFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(settings, "ai_provider", "ollama"))

    def test_site_escapes_content_and_builds_real_anchors(self):
        design = Design(**sample())
        design.intro = "<script>alert(1)</script>"
        tree = html.fromstring(build(design))
        self.assertFalse(tree.xpath("//script"))
        self.assertIn("<script>", tree.text_content())
        for link in tree.xpath("//a/@href"):
            self.assertTrue(tree.xpath("//*[@id=$target]", target=link[1:]))
        self.assertEqual(len(tree.xpath("//details")), 1)

    def test_refine_retry_and_no_autosave(self):
        def response(content):
            return httpx.Response(
                200,
                request=httpx.Request("POST", "http://localhost/api/chat"),
                json={"message": {"content": content}},
            )

        with patch(
            "app.sites.httpx.AsyncClient.post",
            new=AsyncMock(side_effect=[response("{}"), response(json.dumps(sample()))]),
        ) as post, patch(
            "app.sites.inspect_site", return_value={"content": "<html></html>"}
        ) as inspect:
            r = self.client.post(
                "/api/studio/website",
                json={"model": "test", "task": "Add a FAQ", "previous": sample()},
            )
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["retries"], 1)
            self.assertIn(
                "Cedar", post.call_args.kwargs["json"]["messages"][1]["content"]
            )
            self.assertIn("format", post.call_args.kwargs["json"])
            inspect.assert_called_once()
            self.assertEqual(self.client.get("/api/studio").json()["revision"], 0)

    def test_invalid_plan_cannot_reach_browser(self):
        with patch.object(settings, "ai_provider", "openai"), patch(
            "app.sites.get_provider"
        ) as provider, patch("app.sites.inspect_site") as inspect:
            provider.return_value.reply = AsyncMock(
                return_value='{"artwork":"<script>"}'
            )
            r = self.client.post(
                "/api/studio/website", json={"model": "test", "task": "Build"}
            )
            self.assertEqual(r.status_code, 422)
            self.assertEqual(provider.return_value.reply.await_count, 2)
            inspect.assert_not_called()

    def test_palette_contrast(self):
        def lum(color):
            levels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
            return sum(
                w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
                for w, v in zip((0.2126, 0.7152, 0.0722), levels)
            )

        for pair in COLORS.values():
            for surface, accent in zip(("#faf8f3", "#101116"), pair):
                a, b = sorted([lum(surface), lum(accent)])
                self.assertGreaterEqual((b + 0.05) / (a + 0.05), 4.5)

    def test_responsive_layouts(self):
        for art, layout in [
            ("ripple", "reverse"),
            ("geometry", "center"),
            ("sunset", "split"),
            ("none", "split"),
        ]:
            d = Design(**{**sample(), "artwork": art, "composition": layout})
            r = inspect_site(d, os.getenv("NEXUS_TEST_CHROMIUM"))
            if not r["checked"] and not os.getenv("CI"):
                self.skipTest("Chrome not available")
            self.assertEqual(tuple(r["checked"]), WIDTHS)
            self.assertEqual(r["issues"], [], r["issues"])
