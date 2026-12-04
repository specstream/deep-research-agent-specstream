# Deep research agent on SpecStream

A research agent in two Python files, standard library only, on [SpecStream](https://specstream.ai/?src=gh-deep-research-agent), the live web data engine. It answers a question with a brief where every claim carries its page, writes cited reports, and builds tables from the live web whose values it checks against their pages.

| Mode | What it does | SpecStream calls | Cost |
|---|---|---|---|
| `ask` | Searches, reads the best page on each site for the passages that answer, searches again by title for pages that would not open, and confirms the answer when two or more sites state it | `GET /v1/web-search`, `POST /v1/extract` | about $0.01 a question |
| `report` | A written report with a citation on each sentence | `POST /v1/research` | $0.10 quick, $0.30 standard, $1.00 deep |
| `table` | Deep Search: every match on the live web as rows, with a source URL on each value. `--verify` reads the pages again and marks the values each page still states | `/v1/parse`, `/v1/capacity/quotes`, `/v1/capacity/executions`, `/v1/finds/{id}/rows` | 5¢, 15¢ or $1 a row, never above `--max-usd` |

The Search API under it is first on WideSearch (57.32% Avg@4 item F1 over all 200 tasks), scores 99 on SimpleQA Verified and 90.78% on FRAMES, with a 937 ms median on the fast tier. Scores and method: [specstream.ai/benchmarks](https://specstream.ai/benchmarks).

## Run

Get a key under Agents & API at [specstream.ai/workspace](https://specstream.ai/workspace). New accounts get $2 of free credit, which is 2,000 fast searches, with no card.

```bash
git clone https://github.com/specstream/deep-research-agent-specstream
cd deep-research-agent-specstream
export SPECSTREAM_API_KEY=your_key

python agent.py ask "Which EU countries have adopted the AI Act's GPAI code of practice?"
python agent.py report "How are US hospitals using ambient AI scribes in 2026?" --depth standard
python agent.py table "Series A fintech startups in Germany that raised in 2026" --max-results 25 --max-usd 5 --verify
```

`ask` prints Markdown: the answer with the number of sites that state it, a numbered passage from each page read, and the sources. Paste it into any model as grounded context, or read it as is.

`table` prices the request before anything runs. When the price is above `--max-usd`, nothing runs and nothing is charged. The CSV holds each value, the page it came from (`<column>_source`), the row's `source_url` and `checked_at`, and with `--verify` a `verified_fields` count such as `5/6`.

## In your own code

```python
from specstream import web_search, extract, research, find_table

hits = web_search("FDA guidance on AI enabled device software functions 2026", fast=True)
pages = extract([s["url"] for s in hits["sources"][:5]], query="what changed")
report = research("Who leads the EU market for heat pumps in 2026, and why?", depth="quick")
table = find_table("Hospitals in Texas with more than 500 beds", max_results=50, max_cents=500)
```

## With an agent over MCP

The same tools run in Claude, Cursor, Windsurf and any MCP client from `https://api.specstream.ai/mcp`: `search_web`, `read_pages`, `start_research` and the Deep Search tools. Configs in [`mcp/`](mcp): [`claude_desktop_config.json`](mcp/claude_desktop_config.json) and [`cursor-mcp.json`](mcp/cursor-mcp.json). Guide: [specstream.ai/docs/mcp](https://specstream.ai/docs/mcp).

## Prices

| | Price |
|---|---|
| Free credit when you sign up | $2, which is 2,000 fast searches, no card |
| Search API | $5 per 1,000, or $1 per 1,000 on the fast tier |
| Extract API, page text as Markdown | $0.80 per 1,000 pages |
| Research report | $0.10 quick, $0.30 standard, $1.00 deep |
| Deep Search | 5¢, 15¢ or $1 a row; duplicates and rows a page contradicts are free |
| [Monthly Pro Pass](https://specstream.ai/v1/billing/credit-plans/checkout?plan=starter) | $49 a month: 5,000 ready list rows a month and $49 of API credit |

## Links

* Docs: [specstream.ai/docs](https://specstream.ai/docs)
* SpecStream vs Exa: [specstream.ai/vs/exa](https://specstream.ai/vs/exa)
* SpecStream vs Tavily: [specstream.ai/vs/tavily](https://specstream.ai/vs/tavily)
* Deep Search: [specstream.ai/deep-search](https://specstream.ai/deep-search)
* Prices: [specstream.ai/pricing](https://specstream.ai/pricing)

## Compare and switch

* Side by side: [SerpApi alternative](https://specstream.ai/alternatives/serpapi), [Exa alternative](https://specstream.ai/alternatives/exa), [Tavily alternative](https://specstream.ai/alternatives/tavily), [Firecrawl alternative](https://specstream.ai/alternatives/firecrawl)
* Every request ready to run in Postman: [SpecStream API collection](https://www.postman.com/specstream-9463290/specstream/collection/b1o0cmn/specstream-api)
* EU compliance data on the same key: [DORA Register of Information template](https://specstream.ai/dora-register-of-information-template), [NIS2 vendor monitoring](https://specstream.ai/nis2-vendor-monitoring), [EU AI Act vendor inventory](https://specstream.ai/eu-ai-act-vendor-inventory) and [due diligence answers](https://specstream.ai/compliance-ddq)
* Ready datasets searched in plain words: [dataset finder](https://specstream.ai/tools/dataset-finder), and open samples with DOIs: [SpecStream tools](https://zenodo.org/records/23904369) and [Open Web Authority 100K](https://zenodo.org/records/24798026)
* Current offers: [specstream.ai/deals](https://specstream.ai/deals)
* Monthly plans: Starter $49, Growth $199 and Scale $499, each fee paid back as API credit; Enterprise from $2,500 a month. Every new account starts with $2 of credit, no card: [specstream.ai/pricing](https://specstream.ai/pricing)

## License

MIT
