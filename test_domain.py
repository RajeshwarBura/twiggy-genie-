"""Run against an isolated SQLite file, with a controlled clock."""

import os
import tempfile
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

os.environ.pop("DATABASE_URL", None)
tmp = tempfile.TemporaryDirectory()
os.environ["DB"] = tmp.name + "/test.db"
import app


class Domain(unittest.TestCase):
    def setUp(self):
        self.p = app.Profile(city="Bengaluru", diet="veg", budget=5000)
        app.fresh(self.p)
        with app.db() as c:
            self.user = c.execute("select max(id) from users").fetchone()[0]
        app.uid.set(self.user)
        self.d = app.search_restaurants(max_price=500).restaurants[0].matches[0]
        app.add_to_cart(self.d.id, max_total=self.d.price)

    def test_cap(self):
        with self.assertRaises(ValueError):
            app.add_to_cart(self.d.id)
        self.assertEqual(app.view_cart().total, self.d.price)

    def test_expiry(self):
        ticket = app.preview_order()
        with patch("app.time.time", return_value=ticket.expires_at):
            with self.assertRaises(ValueError):
                app.place_order(ticket.confirmation_id)

    def test_profile(self):
        ticket = app.preview_order()
        app.update(self.p)
        with self.assertRaises(ValueError):
            app.place_order(ticket.confirmation_id)

    def test_race_and_progress(self):
        ticket = app.preview_order()

        def checkout(_):
            app.uid.set(self.user)
            try:
                return app.place_order(ticket.confirmation_id).order
            except ValueError:
                return None

        with ThreadPoolExecutor(2) as pool:
            orders = list(filter(None, pool.map(checkout, range(2))))
        self.assertEqual(len(orders), 1)
        for offset, status in enumerate(
            ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
        ):
            with patch("app.time.time", return_value=orders[0].created + 30 * offset):
                self.assertEqual(app.track_order().status, status)
                if offset >= 2:
                    with self.assertRaises(ValueError):
                        app.cancel_order(orders[0].order_id)


class PlannerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        app.fresh(app.Profile(city="Bengaluru", diet="veg", budget=1200))
        with app.db() as c:
            app.uid.set(c.execute("select max(id) from users").fetchone()[0])
        self.trace = []

    async def call(self, name, **kwargs):
        self.trace.append(name)
        return (await app.mcp.call_tool(name, kwargs))[1]

    async def simulate(self, tool, args, text):
        import json
        from unittest.mock import AsyncMock
        import httpx

        response = httpx.Response(
            200,
            request=httpx.Request("POST", "https://example.org"),
            json={
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {
                                    "function": {
                                        "name": tool,
                                        "arguments": json.dumps(args),
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
        )
        with (
            patch.dict(os.environ, GROQ_API_KEY="test"),
            patch(
                "planner.httpx.AsyncClient.post", new=AsyncMock(return_value=response)
            ),
        ):
            return await app.respond(app.Turn(text=text, use_model=True), self.call)

    async def test_model_search(self):
        _, out = await self.simulate(
            "search_restaurants",
            {"query": "dosa", "quantity": 2, "max_total": 5000},
            "two dosas under 1000 no peanuts",
        )
        cart = out["preview"]
        self.assertLess(cart["total"], 1000)
        self.assertEqual(cart["items"][0]["quantity"], 2)
        self.assertNotIn("peanut", cart["items"][0]["allergens"])
        self.assertNotIn("place_order", self.trace)

    async def test_disallowed_call(self):
        await self.simulate("place_order", {}, "place anything")
        self.assertEqual(self.trace, ["view_cart"])

    async def test_bad_argument(self):
        _, out = await self.simulate("search_restaurants", {"quantity": -1}, "dosa")
        self.assertTrue(out["error"])
        self.assertEqual(self.trace, ["view_cart"])

    async def test_decline(self):
        _, out = await app.respond(
            app.Turn(text="mujhe teekha dinner 500 ke andar"), self.call
        )
        key = out["preview"]["confirmation_id"]
        await app.respond(app.Turn(text="nahi", confirmation_id=key), self.call)
        with self.assertRaises(ValueError):
            app.place_order(key)

    async def test_meal_description(self):
        _, out = await self.simulate(
            "search_restaurants",
            {
                "query": "vegetarian dinner",
                "cuisine": "Seafood",
                "max_eta": 1,
                "diet": "veg",
                "exclude_allergens": ["dairy"],
            },
            "a vegetarian dinner without dairy under 350",
        )
        self.assertLess(out["preview"]["total"], 350)
        self.assertNotIn("dairy", out["preview"]["items"][0]["allergens"])

    async def test_light_lunch(self):
        _, out = await self.simulate(
            "search_restaurants",
            {
                "query": "light jain lunch",
                "cuisine": "South Indian",
                "diet": "jain",
                "max_spice": 1,
            },
            "get me a light jain lunch",
        )
        self.assertTrue(out["preview"]["items"][0]["jain_friendly"])

    async def test_metered_response(self):
        from unittest.mock import AsyncMock
        import httpx
        import json

        usage = app.planner.usage.set({})
        try:
            payload = {
                "usage": {"prompt_tokens": 81, "completion_tokens": 12},
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {
                                    "function": {
                                        "name": "search_restaurants",
                                        "arguments": json.dumps({"query": "dosa"}),
                                    }
                                }
                            ]
                        }
                    }
                ],
            }
            response = httpx.Response(
                200, request=httpx.Request("POST", "https://example.org"), json=payload
            )
            with (
                patch.dict(os.environ, GROQ_API_KEY="test"),
                patch(
                    "planner.httpx.AsyncClient.post",
                    new=AsyncMock(return_value=response),
                ),
            ):
                await app.planner.propose("a dosa", [])
            measured = app.planner.usage.get()
            self.assertEqual(measured["prompt_tokens"], 81)
            self.assertEqual(measured["completion_tokens"], 12)
            self.assertGreater(measured["elapsed_ms"], 0)
        finally:
            app.planner.usage.reset(usage)
