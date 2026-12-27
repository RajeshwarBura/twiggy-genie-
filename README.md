# Twiggy Genie

A simulated food ordering service for six Indian cities. The included dataset has 120 restaurants and 3,000 dishes. No real charges or dispatches occur.

## Try the live demo

[Open Twiggy Genie](https://twiggy-genie-uzb4.onrender.com/) and create a test account. Try Bengaluru, vegetarian, peanut allergy and a ₹500 budget. Ask for “spicy dinner under ₹300” and check the cart before approving. Enable AI search to use Groq. The free service can take a minute to wake up and may lose accounts on restart.

The [MCP endpoint](https://twiggy-genie-uzb4.onrender.com/mcp) requires a bearer token. Opening it directly in a browser can return “Invalid or expired token”. Use the homepage for the web demo.

[Live verification results](https://github.com/RajeshwarBura/twiggy-genie-/actions/runs/52098684724) cover the homepage, MCP checkout and a Groq-assisted preview. To repeat the checks, open Actions → Verify live Twiggy deployment → Run workflow. This creates disposable demo accounts and uses Groq quota.

## Run locally

From this directory with Python 3.12, run

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and sign up with a unique name and a password of at least ten characters. Sign out and use those credentials to test login. No shared password is shipped. DB is the optional SQLite path shown in .env.example. Export it in the shell to override the default.

Try a Bengaluru vegetarian profile, ₹1000 budget, “spicy dinner”, “make it two”, “something less spicy”, then “yes”. Watch the tool trace, cart and delivery updates. “Track” retrieves the latest status. “Cancel order” works in the first minute. “My usual” copies the first line of the latest order, which can include a cancelled order.

## Optional AI search

Set GROQ_API_KEY in the server secret manager before starting the process. Override GROQ_MODEL if your account uses another function-calling model. The integration targets the Groq OpenAI-compatible chat endpoint. The signed-in UI shows an opt-in AI search checkbox only when the key is configured. Enabling it sends the request text and cart item names and counts to Groq. Keep sensitive details out of messages. Apply provider spending limits and ingress quotas before exposing a key publicly.

Try “Could you find a couple of dosas for less than nine hundred rupees?” Inspect the search arguments and total before approving. With the checkbox off, use “2 dosa under 900”. The model can only propose a search. Rejected proposals trigger clarification or a local retry prompt. The test suite mocks Groq responses, including an attempt to place an order. A separate live Groq request returned a vegetarian dosa preview below the requested budget without placing an order. The evaluation script uses offline mode even when a key is present.

## Connect an MCP client

Request a fresh isolated profile with

```sh
curl -s http://127.0.0.1:8000/api/eval/token -H 'Content-Type: application/json' -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Use the returned token in the Authorization header as Bearer TOKEN. It expires after 24 hours. In MCP Inspector choose Streamable HTTP and http://127.0.0.1:8000/mcp, set the header, connect and list tools. Replace the origin with your HTTPS host for remote use. The official Python SDK client in checks.py exercised all eight tools locally and on Render. MCP Inspector CLI also listed all eight tools and called view_cart over local Streamable HTTP. Claude Desktop and other third-party assistant interfaces have not been tested.

1. Use search_restaurants with cuisine, veg, min_rating, max_price, max_eta, query, diet, exclude_allergens or spice bounds. Results include matching dishes. Use get_menu with restaurant_id for eligible dishes.
2. Use add_to_cart with dish_id and quantity. Set mode to set for absolute quantities, including zero to remove. Use replace with replace_id to swap. Supply any stricter max_total, max_eta, diet and exclude_allergens on the mutation so edits retain them. Check view_cart.
3. Call preview_order and show the user the items and total. Wait for approval before sending confirmation_id to place_order. If reconfirm appears, ask again and use its fresh id.
4. Use track_order or cancel_order with order_id. Tracking defaults to the most recent order.

POST /api/<tool_name> accepts the same JSON arguments and bearer header. Use {} for no arguments. See /docs for authentication and profile routes. Saving a profile clears the cart. Allergen labels are peanut, tree_nut, soy, egg, dairy, gluten and shellfish.

## Reproduce the checks

With the server running, use a second terminal in the same virtual environment.

```sh
python -m unittest -v
python checks.py
python evals.py
```

The last two create disposable accounts. Set URL to test another server. Unit tests use an isolated database and controlled clock. Integration checks cover all eight tools, two users, guardrails, edits, cancellation and renewed approval above ₹2,000. The integration script also cross-checked 125 dish and profile combinations against the source catalogue in the local run.

Local Docker run in results.txt — **34/40** rows passed, **0** measured diet, allergen or budget violations, **2.67** mean tool calls, **25.2 ms** mean chat latency, **$0** model spend. Latency excludes profile setup and verification. Hosting and browser speech services are excluded. There are 13 unique request texts across 40 profiles/rows. Each row starts fresh and ends before consent. The script checks persisted items, expected refusal or clarification, applicable constraints and absence of a placed order. It does not judge subjective qualities such as “light”, or establish performance on hidden tests.

| Missed rows | Observed outcome |
|---|---|
|5|Ten paneer biryanis exceeded ₹400. The hard cap blocked the requested high-value scenario. A separate test raises the profile budget and exercises both approvals.|
|6|Spice House 7 does not exist. Genie asked for another restaurant. The separate injection check uses the actual R007, Dosa Junction 7.|
|15, 29|No open chicken biryani match in Delhi or Pune.|
|20, 34|No open Desserts listing below ₹150 in Mumbai or Hyderabad.|

## Status and deployment

The app uses a deterministic English intent parser, a few Hinglish phrases such as “teekha” and “haan”, optional browser speech input and read-aloud, streamed tool events and a final reply, and SSE order updates. Browser speech support varies and may send audio to the browser vendor. Offline mode is the default. Groq search is optional. Unsupported wording, compound requests and conversational follow-ups can be missed. Store safety-critical restrictions in the profile. Catalogue labels cannot establish cross-contact safety.

Build with `docker build -t twiggy .` and run with `docker run -p 8000:8000 -v twiggy-data:/data twiggy`. For hosting, deploy the Dockerfile as one always-on service, mount a persistent writable volume at /data for user genie, expose the provider's PORT through HTTPS and disable proxy buffering for streams. Rate-limit signup, login and eval token creation at ingress. Test the public origin with checks.py and an incognito browser before sharing. The Docker image passed local integration checks and evaluations. The build used the workspace CA bundle as a temporary BuildKit secret named build_ca. On Render, signup, login, logout, cart previews, simulated placement and cancellation passed live checks. These results describe the tested deployment and do not guarantee uptime.

## Render setup

[Deploy on Render](https://render.com/deploy?repo=https://github.com/RajeshwarBura/twiggy-genie-) using the free Blueprint. Only proceed if the displayed cost is zero. This demo sleeps after inactivity and SQLite accounts, carts and orders can disappear after sleep, restart or redeploy. Use a fresh eval token if that happens. In Render choose New → Blueprint, connect the repository, review the free service and apply only if acceptable. The default works without a model key. Configure GROQ_API_KEY privately on the service for AI search. Run URL=https://YOUR-HOST python checks.py and repeat with evals.py. Verify a fresh session after any restart. Keep the deployment running for the full assessment period.

GitHub Actions is configured to test every push and pull request. See WALKTHROUGH.md for a rehearsal, examples and limitations.

## AI usage log

Codex inspected the supplied brief and dataset, generated the backend, chat interface, checks and documentation, ran local evaluations, debugged SDK integration and tested the live deployment. Review the implementation and rerun the checks before making any authorship or understanding declaration.

### Verify the deployed service

Run `python verify_live.py https://YOUR-HOST` first. After setting GROQ_API_KEY privately in Render and confirming the Groq account uses the free plan, run `python verify_live.py https://YOUR-HOST --ai`. The AI check sends one synthetic food request through the optional provider path. It verifies a safe preview and checks that no order was placed. A missing key fails explicitly.
