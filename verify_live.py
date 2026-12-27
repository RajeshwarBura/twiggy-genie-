"""Check one deployed Genie search. The Groq key stays on the host."""

import argparse
import json
import httpx


def verify(base, ai):
    with httpx.Client(base_url=base, timeout=100) as client:
        client.get("/").raise_for_status()
        token = (
            client.post(
                "/api/eval/token",
                json={
                    "city": "Bengaluru",
                    "diet": "veg",
                    "allergens": ["peanut"],
                    "budget": 900,
                },
            )
            .raise_for_status()
            .json()["token"]
        )
        client.headers["Authorization"] = "Bearer " + token
        try:
            enabled = client.get("/api/capabilities").raise_for_status().json()["groq"]
            if ai and not enabled:
                raise SystemExit("Groq is not configured on this deployment.")
            result = client.post(
                "/api/chat", json={"text": "Get me a dosa under 900", "use_model": ai}
            ).raise_for_status()
            events = [json.loads(line) for line in result.iter_lines() if line]
            trace = [event["tool"] for event in events if "tool" in event]
            preview = events[-1].get("preview")
            if (
                not preview
                or "search_restaurants" not in trace
                or "place_order" in trace
            ):
                raise SystemExit(
                    "No safe preview. Check the server model settings and quota."
                )
            assert 0 < preview["total"] < 900
            assert all(
                "dosa" in d["name"].lower()
                and d["veg_type"] == "veg"
                and "peanut" not in d["allergens"]
                for d in preview["items"]
            )
            assert client.post("/api/track_order", json={}).status_code == 400
            print(
                "Groq" if ai else "Local parser",
                "preview verified. No order placed.",
                trace,
            )
        finally:
            client.post("/api/logout")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument(
        "--ai", action="store_true", help="Send one test request to Groq"
    )
    args = parser.parse_args()
    verify(args.url, args.ai)
