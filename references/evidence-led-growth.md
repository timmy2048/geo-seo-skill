# Evidence-led growth, independent audits and release gates

Use this reference for SaaS, API, e-commerce, marketplaces, content and tool sites. Keep the existing architecture; do not introduce another backend or CMS simply for SEO.

## 0. Scope and baseline

Record public hosts, locale/market, business model, actual products and restrictions, current source revision, production deployment, public URL inventory, existing analytics, webmaster access and available research budget. Separate evidence from source, live HTTP/DOM, webmaster data, independent sources and owner statements. A feature present in code is not proof that production serves it. Do not duplicate working infrastructure. Record status as verified pass, verified issue, source-only, unknown or not applicable.

Select a mode: read-only audit (default), research/plan, authorized implementation, or independent re-audit. For a new site, do a brand-supplied readiness review before interpreting low natural visibility; for an existing site, baseline both readiness and natural visibility. Do not confuse introducing a site in a conversation with training a global model.

## 1. Demand research and URL decision

Gather real queries from Search Console (28/90 days by query/page/country/device), support/sales, search suggestions, related searches, trends and licensed keyword providers. Keep source, date, language, country, device, match type, search volume if available and actual impressions/clicks. No credentials in exports. Unknown data stays blank. Start with 100–200 candidates and 20–30 clusters if justified by scope; these are planning examples, not quotas.

Label transaction, commercial investigation, information, navigation or after-sales intent. Record the user job, product, eligibility and expected answer. Group near synonyms by shared user task and actual SERP overlap; review ambiguous terms. High overlap supports a shared page, not a mandatory numerical cutoff. Existing inventory is the first candidate. Decide keep/update/merge/new/no page; justify each decision by observed intent, independent information value, current URL and competitor gap. If combining pages, plan redirects, canonical, internal links and sitemap migration only after verifying equivalence. Do not make a URL per synonym or mass-translate unavailable offers.

## 2. Competitor Top 10 research

For each priority query, use a lawful search/API or manual search with fixed engine, country, language, device and timestamp. Capture the first ten organic results where available; record ads, AI summaries, local features separately. A general web-search result list is not a verified Google SERP. If only six accessible results exist, report six; never fill missing positions. An example 30 queries × 10 results = 300 records before URL deduplication; reuse audits for duplicate pages but retain query-specific ranks.

For each result collect final URL/status, title/description/H1/H2, page type, intent, substantive content, factual sources/date, visible price and currency when relevant, terms/eligibility, comparison methodology, CTA, screenshots/alt, internal links, canonical and actual schema. Compare information gaps, not competitors' marketing claims as verified facts. Respect robots, rate limits, site terms and access controls. No scraping private pages or circumventing challenges.

Free and first-party sources come first. Paid SERP, keyword, backlink, or AI-mention data is optional and must never become a prerequisite for completing the playbook. Before any paid call, record the provider, endpoint, market/language/device, expected rows/depth, unit price, estimated total, account limit, and approval; prefer a sandbox or one-row probe, pin client versions, request only fields needed as evidence, and report the provider-returned cost. Vendor volume, difficulty, authority, and mention figures are modeled estimates, not first-party facts. The same selection rule applies to external MCP servers and connectors: read-only by default, minimum scopes, credentials stay with the owner, and every write (sitemap/index submission, site changes) needs separate explicit authorization. Never hand a search-console account to an unknown hosted service merely because the connector is free.

Suggested exports (CSV or JSON): keywords (query, locale, country, device, source, date, volume, impressions, clicks, intent, cluster); serp-results (query, engine, locale, country, device, checked_at, organic_rank, url, title, page_type); page-audits (url, evidence, observations, gaps); url-map (cluster, existing_url, proposed_url, action, rationale, unique_value, priority, owner, acceptance). Preserve raw evidence and limitations. Use licensed APIs only with authorized credentials and budget.

## 3. Quantitative content and real product evidence

Analyze 1–4 grams of visible main text, excluding repeated chrome; preserve original and stopword-filtered counts. Use a real language-aware tokenizer for Chinese/Japanese and suitable tokenizers for other languages; do not treat space splitting as Chinese segmentation. Define denominator for each n (number of contiguous n-token windows), report token count and count/denominator. Inspect sections, title/H1/H2, FAQ, alt and link anchors separately. Frequency is a diagnostic for topic drift, repetition and coverage, not a ranking factor or target. No universal minimum words, density, or requirement to rank first in n-grams. The case-specific 1200–1600 English words is not a general standard.

Maintain a proof ledger for reusable claims. Each fact card records the exact value/wording, primary source, source type, checked date, review-by date, owner, and every first-party/off-site page that uses it. External platform rules and crawler behavior get shorter review cycles than stable product facts. When a value changes, search source, rendered pages, schema, sitemaps, llms.txt (if any), and profiles for stale copies; update the canonical page first, then syndicated copies. An expired fact is unknown until rechecked, not “probably still true.”

For each page brief specify intent, user question, direct answer, factual summary, unique evidence, outline, comparison criteria, sources and dates, limitations, internal links and CTA. Use current public catalog for price/stock/terms. Disclose commercial relationship when comparing your own product. Do not represent a warranty as unconditional returns or merchant assertions as provider authorization. Match structured data to visible content, product semantics and eligibility; no invented ratings. For sensitive accounts, payment or digital goods prioritize lawful non-credential delivery, privacy, ownership, refund and actual terms; never collect or expose full sessions, tokens or customer records in audits.

Use genuine current interface screenshots, descriptive alt/captions, visible screenshot labels, optional zoom and link to live action; remove PII, order IDs, keys and payment tokens. Update screenshots, FAQ and schema when product flow changes. Use appropriate brand visuals, favicon and social preview, not a generic mandatory style. Test real iOS Safari/Android Chrome/desktop when available; record device, version, outcome and remaining simulated-only checks. Use sandbox/test transactions with authorization, never real customer credentials. Do not declare a flow successful until actual business state confirms it.

## 4. Independent review and release

Separate developer from independent SEO and GEO reviewers. Read-only review first, then owner-approved implementation in existing repo, PR, independent recheck and controlled release. High-risk payment, credentials, legal, privacy, infrastructure and production changes need explicit authorization. Keep rollback point and revision. Audit findings include ID, severity P0/P1/P2/P3, evidence URL/source path/line, observed vs expected, change, owner, test, status and limitation. P0 = security/access/major factual or indexing blocker; P1 = important discovery/content; P2 = incremental; P3 = optional. No score inflation or universal AI recommendation score.

Machine-readable audit evidence should use a small envelope: tool/version, checked-at time, input URLs/files, environment, limitations, and findings with ID, severity, code, URL, observed evidence, expected state, recommendation, owner, and retest result. `scripts/audit-pages.py --json` emits page evidence and findings in that spirit and can save/diff snapshots; `scripts/check-crawlers.sh --json --strict` does the same for crawler access. Do not collapse findings into a health/GEO score: report counts by severity, the actual blockers, and measured outcomes separately.

Release gates: initial HTML + rendered DOM, public HTTP/redirect/real body, final CDN robots and sitemap, canonical/hreflang reciprocity, indexability, actual auth and noindex for private paths, schema validity and visible parity, link integrity, price/stock/terms parity, screenshots, accessibility, real mobile flows and available CWV field/lab evidence. A spoofed UA probe does not prove verified crawler access; check legitimate crawler logs and vendor identity verification when authorized. Robots is not security; a blocked URL may still be indexed and a crawler cannot read noindex behind a robots block. Never weaken WAF globally. Run existing tests and report actual exit status; the crawler script exits 0 by default on completed HTTP requests even if status is 403; use `--strict` for release gates and still interpret rows. Unknown tests remain unknown.

IndexNow only for eligible canonical public changes, including deleted previously public URLs as appropriate. Use official documented integration or owner-approved dashboard; avoid duplicate submissions and private paths. It does not replace GSC or guarantee indexing. Validate actual production after deploy. Do not publish or submit externally without appropriate authorization.

## 5. Off-site eligibility and measurement

Select channels by audience and business type: developer communities for developer tools, merchant comparison/price directories for commerce, relevant review platforms and industry directories where eligible. Verify actual submission link, public contact, price, moderation rules, data feed support, and current listing status; unknown is not absent. Track submitted/reviewed/accepted/rejected and actual public URL, verified date, independent ownership and price accuracy. Avoid paid links, fake reviews, covert promotion, ranking manipulation, and duplicate sister sites counted as independent. Owned GitHub profiles are first-party, not third-party corroboration. Never conceal a product's risks to pass moderation.

Track GSC impressions/clicks/CTR/position and indexed pages, Bing data where available, and consent-aware conversion events (view, selection, checkout, success, support) without PII/credentials. Compare 28/90-day windows, segment by locale/device and annotate releases. A/B only with sufficient samples and correct indexing; never cloaking.

Use deterministic diagnostics before interpretation. With owner-exported GSC CSV files, `scripts/analyze-gsc.py` reports position 8–20 quick-win candidates, CTR outliers against the export's own position-bucket median, possible query cannibalization (page click/impression shares and HHI), and queries/pages whose impressions collapsed below 20% of the prior period. Default minimums are explicit inputs, not universal truths; inspect intent, SERP features, seasonality, tracking changes, and index status before rewriting, merging, or redirecting. Do not convert a flag into predicted clicks.

Keep measurement families separate:

- **Search performance:** GSC/Bing clicks, impressions, CTR, position, index coverage.
- **Google generative-AI reporting:** record only dimensions the account actually exposes; an aggregate without query/position must stay aggregate.
- **Hidden queries:** property total minus complete query-detail rows under identical property/dates/filters. A negative difference means mismatched or truncated inputs and must be reported unavailable.
- **AI referrals:** GA4 sessions/landing pages from identifiable assistant referrers. This proves visits after a click, not citation share.
- **Citations/recommendations:** repeated fixed-prompt samples with a predeclared denominator; cited, mentioned-only, absent, source-not-visible, and retrieval-failed are different outcomes.
- **Traffic-drop attribution:** check measurement/consent changes, indexation and robots/canonical drift, deployment dates, query/page collapse, country/device segments, and SERP-feature changes in that order before blaming content quality. Small sites need count-based caution; percentage thresholds alone are noise-prone.

For GEO, keep two separate datasets:
- Brand-supplied readiness: give URL and ask reviewer to fetch and identify missing evidence, factual uncertainty, trust and retrieval barriers. This is not natural recommendation.
- Unprompted visibility: fresh sessions, fixed real questions without brand/domain, record model/platform/date/locale/search setting, exact prompt, whether search ran, brand mention, top-three if a ranked list exists, official and independent citations, factual accuracy. Use repeat samples over time; distinguish no recommendation, failed fetch, and no mention. Define denominators before testing. Do not promise rank, index or citation.

## 6. Copyable reviewer prompts

SEO reviewer: Read-only. Inventory existing source and production, check HTTP, raw HTML, DOM, robots, sitemap, canonical, hreflang, structured data, CWV and real devices; collect actual organic top-ten per prioritized query under fixed settings; analyze intent, page overlap and main-text 1–4 grams. Return evidence, P0–P3 tasks, file locations, before/after and acceptance. Mark missing measurements; do not edit or publish.

GEO reviewer: Read-only. Given the official URL and factual product positioning, independently retrieve public pages and corroborating sources. Evaluate crawlability, entity consistency, direct factual answers, freshness, trust, relevant third-party evidence and safety. Return up to ten evidenced barriers and fixes; do not assume a universal platform recommendation standard. Keep this readiness review separate from unprompted visibility tests.

Developer: Read both reports, reconcile against actual source and live behavior, preserve working features, prioritize verified blockers, propose URL map before new pages, run tests, open PR and provide before/after evidence; do not self-certify independent approval.
