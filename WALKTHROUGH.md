# Twenty-minute walkthrough rehearsal

Start the server and keep app.py, planner.py, test_domain.py and results.txt open. Use a fresh Bengaluru vegetarian account with a peanut allergy and a ₹1,000 budget.

## Minutes 0–4 · Show a transaction

Ask for “spicy dinner”, then “make it two”, then “something less spicy”. Open each trace. Check quantities, spice level and total. Say “no”, review again and approve. Show the status update. Explain why the order id appears only after approval. Voice input puts text into the composer for review. For a second demo, clear the cart and ask for two different vegetarian dishes under ₹500 without dairy or peanuts. Point out that price and allergen checks are mandatory and mildness can be a preference.

## Minutes 4–8 · Follow the data

Show the token endpoint, auth middleware and state function. Each request has its own user context. A user cannot pass a different owner id to a tool. Inspect the table definitions. Point out the trade-off of serializing database work with BEGIN IMMEDIATE on SQLite and a transaction advisory lock on PostgreSQL. Show how the ETA uses location, rounded travel time and maximum prep time. Address text does not geocode automatically.

## Minutes 8–12 · Defend the confirmation design

Open preview_order, ticket and place_order. Explain why a prompt cannot enforce expiry, consumption or atomicity. Demonstrate test_race_and_progress. A competing checkout sees a consumed ticket once the first transaction commits. Above ₹2,000 the first approval returns a fresh id and only the second approval places the order. An external assistant controls its own user interface. The API cannot prove a human clicked its button.

## Minutes 12–15 · Explain model boundaries

Show planner.propose and respond. The optional Groq function call proposes a search. The server rejects any other tool, validates fields, intersects constraints, picks a matching item and shows a preview. The model receives request text and minimal cart context. It receives no token, confirmation id, address record or restaurant description. Free text can contain sensitive information. Show mocked rejection tests and the separate live verification workflow. Demonstrate test_disallowed_call.

## Minutes 15–18 · Discuss a failure honestly

Show row 5. The ₹400 profile rules out the requested ten biryanis. Keeping the hard limit is intentional. Show the higher-budget integration test added to exercise the remaining approval branch. For row 6, compare the requested name with the real R007. Explain why discarding descriptions removes the injection channel. Mention the typed-result regression and the dictionary access fix in respond.

## Minutes 18–20 · Name limits and next steps

Discuss the 13 distinct prompts, the six missed rows and the absence of hidden-test results. Explain why confirmation safety and recommendation quality need separate measures. Prioritize live model tests on new paraphrases, per-account usage limits, address snapshots and a managed relational database for multiple instances.
