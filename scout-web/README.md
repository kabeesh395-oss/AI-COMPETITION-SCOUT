# Competition Scout for the Open Agentic Web

This additive change targets AI-COMPETITION-SCOUT at e986395f443200b3e207d3180637b1d78ced9fc6. It leaves the Python scanner, user profile, drafts, existing exports and daily workflow alone. Serve only the site folder. No login, paid service, background job or server secret is needed for search and planning.

## What changed

The [initial commit](https://github.com/kabeesh395-oss/AI-COMPETITION-SCOUT/commit/555f14ace9e6d0d588dff31cb89382805d0dcd46) was on 3 December 2026. The default branch had a Python discovery and verification tool and report exports. The challenge patch makes this public snapshot usable by people and other agent runtimes through a browser network, public manifests, an action bridge, two agents and a deadline planner. Keep that history and describe the starting point accurately.

The page loads the published JSON through the reference Engine. The front agent searches the snapshot or delegates to the deadline planner. Both actions read public data. Other sites can call the read-only bridge. No outbound partner or write action is enabled. Local mode uses a deterministic command grammar and real action results. It is not a hosted LLM. Optional Otari mode uses a visitor-selected model and a key in tab memory. It sends the question and tool results to Otari. Do not provide personal information. Clear settings or reload to discard the session.

The 11 titles, source URLs and timestamps are selected from the [public Scout report](https://github.com/kabeesh395-oss/AI-COMPETITION-SCOUT/blob/public-reports/latest.json) dated 23 December 2026. This is a snapshot, not a live eligibility decision. Expired records disappear against the visitor's clock. The planner uses suggested offsets of seven days, three days, one day and two hours. It folds missed milestones into an immediate step.

To regenerate from a reviewed public export, use `node scout-web/import-report.mjs path/to/latest.json` from the repository root. Review the resulting diff, the data permissions, example queries and test fixtures before publishing any refreshed snapshot. Never pass a private report.

## Local checks

Use Node 24. The tests use no external dependencies, accounts or keys. The test transport simulates the provider and asserts the request destination. A successful test does not prove remote inference or browser compliance.

```sh
node --test scout-web/test/*.test.mjs
git clone https://github.com/cognizant-ai-labs/agentic-web.git ../agentic-web
git -C ../agentic-web checkout 2775370b561495317472a1edaf879d1dbf28f353
node ../agentic-web/skills/agentify-website/scripts/build_network.mjs scout-web/site/competition_scout.hocon --manifest scout-web/site/agent-manifest.json --check
node ../agentic-web/skills/agentify-website/scripts/serve_site.mjs scout-web/site --host 127.0.0.1 --port 8080
```

From a second terminal, with sandboxed Chrome available, run `node ../agentic-web/conformance/check_site.mjs http://127.0.0.1:8080/ --local-site`. The included branch-only workflow repeats this without secrets. It does not deploy. No real inference check runs without a dedicated conformance key. Do not put keys in the site, repository, URLs or logs.

## Hosting and judging

After approval, use a separate static Vercel project, root directory scout-web/site, no framework or build command, no sign-in or deployment protection on production. Its vercel.json adds public CORS for discovery, restricts the main page and allows the read-only bridge to be framed. Do not publish the repo root. Verify the stable production URL in a fresh browser, including the manifest, network, links, module MIME types and bridge. Run the latest organizer validator on the actual HTTPS URL without --files-only. A local pass alone is insufficient.

Keep the same production alias accessible for free until at least 19 January 2027 06:30 IST, preferably through that whole day. Check daily during judging and after any hosting change. Re-run the public validator before the deadline. Keep a verified deployment available for rollback. Do not automatically refresh data or change the submitted build during judging.

## Attribution

The unchanged runtime modules used here and the bridge template come from [Cognizant AI Lab's agentic-web](https://github.com/cognizant-ai-labs/agentic-web/tree/2775370b561495317472a1edaf879d1dbf28f353/skills/agentify-website), under Apache-2.0. See site/runtime/LICENSE.txt and site/runtime/README.md. The site uses the Engine directly. Unused default UI and optional LangChain bundle are excluded. The manifest adapts their example. Confirm ownership, distribution rights and the license for original contributions before release. No license is granted here over third-party listings or the rest of the repository.
