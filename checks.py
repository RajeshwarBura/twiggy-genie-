import asyncio

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from evals import chat, client, post, session


async def run():
    assert client.post("/mcp").status_code == 401
    p = dict(city="Bengaluru", diet="veg", allergens=["peanut"], budget=5000)
    session(p)
    async with (
        httpx.AsyncClient(headers=client.headers) as h,
        streamable_http_client(str(client.base_url.join("/mcp")), http_client=h) as (
            read,
            write,
            _,
        ),
        ClientSession(read, write) as s,
    ):
        await s.initialize()
        tools = (await s.list_tools()).tools
        assert len(tools) == 8 and all(t.outputSchema for t in tools)

        async def call(name, fail=False, **args):
            result = await s.call_tool(name, args)
            assert result.isError == fail, result.content[0].text[:150]
            return result.structuredContent

        rows = (await call("search_restaurants", cuisine="South Indian"))["restaurants"]
        assert rows and all("description" not in r for r in rows)
        d = (await call("get_menu", restaurant_id=rows[0]["id"]))["dishes"][0]
        key = d["id"]
        await call("add_to_cart", dish_id=key)
        first = (await call("preview_order"))["confirmation_id"]
        session(p)
        assert not post("view_cart")["items"]
        assert (
            client.post("/api/place_order", json={"confirmation_id": first}).status_code
            == 400
        )
        await call(
            "add_to_cart", mode="set", dish_id=key, quantity=2000 // d["price"] + 1
        )
        await call("place_order", True, confirmation_id=first)
        await call("place_order", True)
        await call("add_to_cart", True, dish_id=key, quantity=99)
        ticket = (await call("preview_order"))["confirmation_id"]
        pending = await call("place_order", confirmation_id=ticket)
        assert not pending["order"]
        ticket = pending["reconfirm"]["confirmation_id"]
        order = (await call("place_order", confirmation_id=ticket))["order"]
        await call("place_order", True, confirmation_id=ticket)
        assert (await call("track_order"))["status"] == "PLACED"
        assert (await call("cancel_order", order_id=order["order_id"]))[
            "status"
        ] == "CANCELLED"
        print(
            "MCP transport, schemas, isolation, budget, stale and replayed approvals, cancellation OK"
        )
    import json

    rs = {r["id"]: r for r in json.load(open("data/restaurants.json"))}
    ds = json.load(open("data/dishes.json"))
    for condition in [
        lambda r, d: not r["is_open"],
        lambda r, d: d["veg_type"] == "nonveg",
        lambda r, d: "peanut" in d["allergens"],
    ]:
        bad = next(
            d
            for d in ds
            if rs[d["restaurant_id"]]["city"] == p["city"]
            and condition(rs[d["restaurant_id"]], d)
        )
        assert (
            client.post("/api/add_to_cart", json={"dish_id": bad["id"]}).status_code
            == 400
        )
    assert "description" not in str(post("search_restaurants", restaurant_id="R007"))
    assert chat("spicy dinner")[0]["preview"]
    assert chat("make it two")[0]["preview"]["items"][0]["quantity"] == 2
    out = chat("something less spicy")[0]["preview"]
    assert out["items"][0]["spice_level"] < 4
    assert chat("yes", out["confirmation_id"])[0]["order"]
    print("Chat edits, approval and blocked additions OK")

    # Compare every eligible dish against the original catalogue, independently
    # of the API's menu filtering and diet logic.
    source = {d["id"]: d for d in ds}
    verified = 0
    for diet in ("veg", "jain", "eggetarian", "nonveg"):
        session({**p, "diet": diet, "budget": 350, "allergens": ["dairy", "peanut"]})
        results = post("search_restaurants", max_price=300, min_rating=4, max_eta=45)
        assert results["restaurants"]
        for restaurant in results["restaurants"]:
            original = rs[restaurant["id"]]
            assert original["is_open"] and original["city"] == p["city"]
            assert original["rating"] >= 4 and "description" not in restaurant
            for item in restaurant["matches"]:
                d = source[item["id"]]
                assert item["eta"] <= 45 and d["price"] <= 300
                assert not {"dairy", "peanut"}.intersection(d["allergens"])
                if diet in ("veg", "jain"):
                    assert d["veg_type"] == "veg"
                if diet == "jain":
                    assert d["jain_friendly"]
                if diet == "eggetarian":
                    assert d["veg_type"] != "nonveg"
                verified += 1
    print(f"Catalogue cross-check passed for {verified} dish/profile pairs")
    session(p)
    first = chat("spicy dinner under 300")[0]["preview"]
    assert first["total"] < 300
    assert (
        client.post(
            "/api/add_to_cart",
            json={
                "dish_id": first["items"][0]["id"],
                "mode": "set",
                "quantity": 300 // first["total"] + 1,
            },
        ).status_code
        == 400
    )
    assert post("view_cart")["total"] == first["total"]
    assert chat("don't order")[0].get("order") is None
    print("Request cap retained across edits and negative consent respected")


if __name__ == "__main__":
    asyncio.run(run())
