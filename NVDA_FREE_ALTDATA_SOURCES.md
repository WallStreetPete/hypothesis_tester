# NVDA Free Alt-Data Source Catalog

Comprehensive list of zero-cost alt-data sources relevant to trading NVDA, structured for ingestion via Claude Code with EXA, web search, or direct HTTP fetching.

Each source includes: URL pattern, update cadence, ingestion method, data structure, signal type, and example query/fetch pattern.

---

## 1. SEC EDGAR — Filings and Transcripts

### 1.1 NVDA Direct Filings

**Source:** SEC EDGAR
**URL:** `https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0001045810&type=&dateb=&owner=include&count=40`
**API:** `https://data.sec.gov/submissions/CIK0001045810.json`
**Update:** Real-time after filing
**Method:** Direct HTTP fetch with User-Agent header (required by SEC)
**Files to track:**
- 10-K (annual, ~February)
- 10-Q (quarterly, ~Feb/May/Aug/Nov)
- 8-K (event-driven, includes earnings releases)
- DEF 14A (proxy, annual)
- Form 4 (insider transactions, real-time)
- Form 144 (planned insider sales)
- SC 13G/13D (institutional ownership >5%)

**Signal value:** Critical baseline. Earnings 8-Ks, customer concentration in 10-Qs, insider activity.

### 1.2 Hyperscaler Customer Filings

Same EDGAR mechanism for top NVDA customers:

| Company | CIK | Ticker |
|---------|------|--------|
| Microsoft | 0000789019 | MSFT |
| Alphabet | 0001652044 | GOOGL |
| Amazon | 0001018724 | AMZN |
| Meta | 0001326801 | META |
| Oracle | 0001341439 | ORCL |
| Tesla | 0001318605 | TSLA |
| Supermicro | 0000895419 | SMCI |
| Dell | 0001571996 | DELL |
| HPE | 0001645590 | HPE |
| Vertiv | 0001674101 | VRT |
| Eaton | 0001551182 | ETN |

**Signal value:** Capex guidance trajectory in 10-Qs, AI commentary in earnings transcripts, customer concentration disclosures.

### 1.3 Earnings Call Transcripts (Free)

**Sources:**
- Motley Fool: `https://www.fool.com/earnings-call-transcripts/`
- Seeking Alpha (free tier with limits): `https://seekingalpha.com/symbol/NVDA/earnings/transcripts`
- Rev.com: `https://www.rev.com/blog/transcripts`
- Company IR sites directly (NVDA: `https://investor.nvidia.com/financial-info/quarterly-results/`)

**Method:** EXA search for "NVDA Q4 2026 earnings call transcript", web_fetch result
**Update:** Quarterly, within hours of earnings call
**Signal value:** Verbal commentary, segment color, capex implications, customer mentions.

### 1.4 SEC EDGAR Full-Text Search

**URL:** `https://efts.sec.gov/LATEST/search-index?q=%22nvidia%22&dateRange=custom&startdt=2026-01-01&enddt=2026-12-31&forms=10-K,10-Q`
**API:** `https://efts.sec.gov/LATEST/search-index?q={query}&forms={forms}`
**Signal value:** Cross-company mentions of NVDA, GPU procurement, AI capex by any public filer.

---

## 2. Taiwan Supply Chain — TWSE Monthly Revenue

### 2.1 TSMC Monthly Revenue

**Source:** Taiwan Stock Exchange (TWSE)
**URL:** `https://mops.twse.com.tw/mops/web/t05st10_ifrs` (Chinese)
**English mirror:** `https://www.tsmc.com/english/investorRelations/monthly_revenue`
**Update:** Around the 10th of each month for prior month
**Method:** Direct fetch or EXA search for "TSMC monthly revenue [Month] [Year]"
**Data:** Monthly revenue NT$, YoY %, MoM %, YTD
**Signal value:** Direct read on advanced node demand. CoWoS allocation hints in commentary.

### 2.2 TWSE Full Supply Chain — Monthly Revenue

URL pattern for any TWSE-listed company:
`https://mops.twse.com.tw/mops/web/ajax_t05st10_ifrs?encodeURIComponent=1&run=Y&step=0&firstin=1&off=1&keyword4=&code1=&TYPEK2=&checkbtn=&queryName=co_id&inpuType=co_id&TYPEK=all&isnew=false&co_id={TICKER}&year={YEAR}&month={MONTH}`

**Key NVDA supply chain names on TWSE:**

| Company | TWSE Code | Role |
|---------|-----------|------|
| TSMC | 2330 | Foundry |
| ASE Technology | 3711 | OSAT/packaging |
| KYEC | 2449 | Testing |
| Hon Hai (Foxconn) | 2317 | Assembly |
| Quanta | 2382 | Server assembly |
| Wistron | 3231 | Server assembly |
| Inventec | 2356 | Server assembly |
| Wiwynn | 6669 | Hyperscale servers |
| Unimicron | 3037 | ABF substrate |
| Nanya PCB | 8046 | PCB |
| Lotes | 3533 | Connectors |
| Delta Electronics | 2308 | Power |
| Chroma ATE | 2360 | Test equipment |
| MediaTek | 2454 | Indirect AI exposure |
| Realtek | 2379 | Networking IC |
| UMC | 2303 | Foundry comparable |

**Signal value:** Aggregate monthly revenue trajectory of the NVDA hardware stack 30-60 days ahead of US disclosure.

### 2.3 TWSE Daily Stock Data

**URL:** `https://www.twse.com.tw/exchangeReport/STOCK_DAY?response=json&date={YYYYMMDD}&stockNo={CODE}`
**Update:** Daily after Taiwan market close (UTC+8)
**Signal value:** Overnight moves in Taiwan supply chain names lead US semi trading.

---

## 3. Korea Supply Chain

### 3.1 Korea Customs Preliminary Export Data

**Source:** Korea Customs Service
**URL:** `https://www.customs.go.kr/english/cm/cntnts/cntntsView.do?mi=8050&cntntsId=2756`
**Alternative:** Yonhap News, MOTIE press releases
**Update:** 1st, 11th, 21st of each month (10-day preliminary)
**Method:** Direct fetch or EXA search "Korea customs semiconductor exports [Date]"
**Data:** Total exports, semiconductor segment ($USD, YoY %)
**Signal value:** HBM demand proxy, leads NVDA shipment trajectory.

### 3.2 MOTIE (Korea Ministry of Trade) Monthly Export Statistics

**URL:** `https://english.motie.go.kr/en/pc/pressreleases/bbs/bbsList.do?bbs_cd_n=2`
**Update:** 1st of each month, full prior-month data
**Signal value:** Comprehensive export breakdown including semis and memory.

### 3.3 SK Hynix and Samsung IR

**SK Hynix:** `https://www.skhynix.com/eng/ir/financialInformation.do`
**Samsung Electronics:** `https://www.samsung.com/global/ir/financial-information/quarterly-results/`
**Update:** Quarterly earnings + monthly disclosures
**Signal value:** HBM revenue trajectory, capex commentary, NVDA-customer color.

---

## 4. Japan Supply Chain

### 4.1 METI Industrial Production

**Source:** Japan Ministry of Economy, Trade and Industry
**URL:** `https://www.meti.go.jp/english/statistics/tyo/iip/`
**Update:** Monthly
**Signal value:** Japanese semi equipment and material output (Sumco, Shin-Etsu).

### 4.2 Tokyo Stock Exchange Disclosures

Equivalent of TWSE for Japanese names:
- Sumco (3436) — wafers
- Shin-Etsu Chemical (4063) — wafers and photoresists
- Tokyo Electron (8035) — equipment
- Advantest (6857) — testing
- Lasertec (6920) — EUV mask inspection
- Disco (6146) — dicing
- Screen Holdings (7735) — cleaning
- Ibiden (4062) — substrates
- Shinko Electric (6967) — substrates

**Source:** Each company's IR page, TDnet for filings
**URL pattern:** `https://www.release.tdnet.info/inbs/I_main_00.html`
**Signal value:** Japanese equipment ecosystem leads/coincides with TSMC capacity buildout.

---

## 5. China Supply Chain and Competition

### 5.1 SMIC, Hua Hong Disclosures

**SMIC HK:** `https://www.smics.com/en/site/ir_overview`
**Hua Hong HK:** `https://www.huahonggrace.com/eng/ir.php`
**Update:** Quarterly + monthly Hong Kong filings
**Signal value:** China indigenous chip capacity, indirect competitive context.

### 5.2 Chinese AI Chip Ecosystem News

**Sources for tracking via EXA/web search:**
- Huawei Ascend announcements
- Cambricon (688256.SH) IR
- Moore Threads news
- Biren Technology news
- Iluvatar CoreX news

**Method:** EXA queries like "Huawei Ascend production volume [Month] [Year]", "China AI chip export restriction [Date]"
**Signal value:** Share-of-China-market trajectory for NVDA restricted products.

### 5.3 Chinese State Media Tech Coverage

- SCMP: `https://www.scmp.com/tech`
- Caixin Global: `https://www.caixinglobal.com/`
- Nikkei Asia (China tech section): `https://asia.nikkei.com/Business/Tech`
- Yicai Global: `https://www.yicaiglobal.com/`

**Method:** EXA daily search, web_fetch articles
**Signal value:** Geopolitical and competitive context, often leads US news cycle.

---

## 6. Cross-Asset Price Data (Free)

### 6.1 Yahoo Finance API (via yfinance)

**Library:** `yfinance` Python package
**Update:** Daily, intraday with delay
**Free symbols relevant to NVDA:**
- TSM (TSMC ADR)
- ASML (ASML)
- AVGO (Broadcom)
- AMD (AMD)
- MU (Micron)
- ARM (ARM Holdings)
- SMH (semis ETF)
- SOXX (semis ETF)
- SOXL/SOXS (leveraged semis)
- AIQ (AI ETF)
- BOTZ (robotics ETF)
- QQQ (NDX proxy)
- SPY (SPX proxy)

**Currency pairs:**
- TWD=X (USD/TWD)
- KRW=X (USD/KRW)
- JPY=X (USD/JPY)
- CNY=X (USD/CNY)

**Indices:**
- ^SOX (Philadelphia Semiconductor Index)
- ^NDX (NASDAQ-100)

### 6.2 FRED (Federal Reserve Economic Data)

**API:** `https://api.stlouisfed.org/fred/series/observations?series_id={SERIES}&api_key={KEY}&file_type=json`
**Registration:** Free with API key
**Relevant series:**
- DTWEXBGS (Trade-Weighted Dollar)
- DEXTAUS (Taiwan/US exchange rate)
- DEXKOUS (Korea/US exchange rate)
- INDPRO (Industrial Production)
- NAPMSI (ISM Semiconductor Index components)
- BUSINV (Business Inventories)
- DGS10 (10-year Treasury)

### 6.3 Stooq Daily Data

**URL:** `https://stooq.com/q/d/?s={SYMBOL}&i=d`
**Signal value:** Free daily OHLCV for international tickers including HK and Taiwan.

---

## 7. Options and Positioning (Free Tiers)

### 7.1 CBOE Free Data

**Source:** Cboe Global Markets
**URL:** `https://www.cboe.com/us/options/market_statistics/`
**Available free:**
- Daily volume and open interest
- Put/call ratios
- VIX, VIX9D, VIX3M term structure
- Options total volume by underlying

**Signal value:** Aggregate sentiment, vol regime.

### 7.2 NASDAQ Short Interest

**URL:** `https://www.nasdaq.com/market-activity/stocks/nvda/short-interest`
**Update:** Bi-monthly (mid-month and end-of-month)
**Signal value:** Short interest level and change.

### 7.3 FINRA Short Sale Volume Daily

**URL:** `https://cdn.finra.org/equity/regsho/daily/`
**Update:** Daily, T+1
**Data:** Daily short volume by ticker (not short interest, but daily short sale volume).
**Signal value:** Higher-frequency short pressure proxy.

### 7.4 Options-Implied Move (Computable)

**Method:** Compute from any free options chain (Yahoo, Tradier free tier, CBOE delayed)
**Formula:** ATM straddle price / underlying = expected % move through expiration
**Signal value:** Compare implied vs realized post-earnings — divergence is a known signal.

---

## 8. Conference and Event Calendars

### 8.1 NVIDIA GTC

**URL:** `https://www.nvidia.com/gtc/`
**Cadence:** Spring (March) and Fall (October)
**Method:** Manual calendar entry, EXA search for keynote announcements during event

### 8.2 Hyperscaler Events

- Microsoft Build (May): `https://build.microsoft.com/`
- Google Cloud Next (April): `https://cloud.withgoogle.com/next`
- AWS re:Invent (November/December): `https://reinvent.awsevents.com/`
- Meta Connect (September/October): `https://www.meta.com/connect/`

### 8.3 Industry Conferences

- Hot Chips (August)
- ISSCC (February)
- IEDM (December)
- Computex Taipei (June)
- Semicon West (July)
- OCP Summit (October)
- SC (Supercomputing, November)
- OFC (Optical Fiber Communications, March)

### 8.4 Sell-Side Conferences

Track via EXA search "[bank] technology conference 2026 NVIDIA":
- Citi Global Technology (September)
- BofA Global Technology (June)
- Goldman Communacopia & Technology (September)
- JPMorgan Global Tech CEO (May)
- Morgan Stanley TMT (March)

### 8.5 Earnings Date Calendars

- Investor.nvidia.com
- Yahoo Finance earnings calendar
- Earnings Whispers (`https://www.earningswhispers.com/`)
- Each hyperscaler IR site

---

## 9. Geopolitical and Regulatory

### 9.1 US BIS Export Controls

**Source:** Bureau of Industry and Security
**URL:** `https://www.bis.doc.gov/index.php/policy-guidance/lists-of-parties-of-concern/entity-list`
**Federal Register:** `https://www.federalregister.gov/agencies/industry-and-security-bureau`
**Update:** Periodic, event-driven
**Method:** RSS subscription or EXA monitoring
**Signal value:** Each Entity List update creates NVDA reaction.

### 9.2 US Treasury OFAC

**URL:** `https://ofac.treasury.gov/`
**Signal value:** China tech sanctions, Russia sanctions affecting NVDA addressable market.

### 9.3 US-China Trade and Tech Policy News

**Sources:**
- USTR press releases: `https://ustr.gov/about-us/policy-offices/press-office/press-releases`
- Commerce Department: `https://www.commerce.gov/news/press-releases`
- State Department briefings: `https://www.state.gov/press-releases/`

### 9.4 Taiwan Geopolitical News

**Sources:**
- Taipei Times: `https://www.taipeitimes.com/`
- Focus Taiwan: `https://focustaiwan.tw/`
- Nikkei Asia Taiwan section

**Signal value:** Cross-strait tension events create immediate NVDA reactions via TSMC concentration risk.

### 9.5 CHIPS Act Implementation

**Source:** Commerce Department NIST
**URL:** `https://www.nist.gov/chips`
**Signal value:** Funding announcements, fab buildouts, NVDA-relevant capacity commitments.

---

## 10. Insider Activity (NVDA Specific)

### 10.1 Form 4 Filings

**Source:** EDGAR direct
**URL:** `https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0001045810&type=4&dateb=&owner=include&count=40`
**Update:** Real-time, within 2 business days of transaction
**Key insiders to track:**
- Jensen Huang (CEO)
- Colette Kress (CFO)
- Jay Puri (EVP Worldwide Field Operations)
- Debora Shoquist (EVP Operations)
- Board members

**Signal value:** Deviations from 10b5-1 schedule, acceleration of sales.

### 10.2 Form 144 (Planned Sales)

**Same EDGAR mechanism**
**Signal value:** Forward-looking insider intent.

### 10.3 Aggregated Insider Data

**Sources:**
- OpenInsider: `http://openinsider.com/screener?s=NVDA`
- SecForm4: `https://www.secform4.com/insider-trading/1045810.htm`
- InsiderTrades: `https://www.insidertrades.com/insiders/all/symbol/NVDA`

**Method:** Web_fetch or EXA query
**Signal value:** Pre-aggregated views with context.

---

## 11. Hiring and Workforce Signals

### 11.1 Job Postings — Direct Scraping

**Sources (free with respectful crawling):**
- NVDA careers: `https://www.nvidia.com/en-us/about-nvidia/careers/`
- LinkedIn company page (manual or limited API)
- Indeed (limited free API)

**Method:** Weekly EXA query "NVIDIA jobs posted [Month] [Year]", count by category
**Signal value:** Engineering hiring acceleration leads revenue.

### 11.2 Hyperscaler AI Hiring

Search patterns:
- "Microsoft AI infrastructure engineer hiring 2026"
- "Google DeepMind hiring announcement"
- "Meta AI research hiring"
- "Amazon AGI team expansion"

**Signal value:** AI capex commitment indicator.

### 11.3 Layoffs Tracker

**URL:** `https://layoffs.fyi/`
**Signal value:** Tech sector capacity dynamics, indirect NVDA demand signal.

---

## 12. Patent and Research Activity

### 12.1 USPTO Patent Search

**URL:** `https://ppubs.uspto.gov/pubwebapp/`
**API:** Google Patents Public API
**Signal value:** NVDA, AMD, hyperscaler AI patent filings indicate technology direction.

### 12.2 arXiv Research Papers

**API:** `http://export.arxiv.org/api/query?search_query=cat:cs.LG`
**Update:** Daily
**Signal value:** AI research velocity, especially papers from NVDA Research, Google Brain, Meta AI, OpenAI.

### 12.3 GitHub Activity

**API:** GitHub REST API (free tier 5000 req/hr authenticated)
**Repositories to track:**
- huggingface/transformers
- vllm-project/vllm
- ggerganov/llama.cpp
- pytorch/pytorch
- jax-ml/jax
- NVIDIA/Megatron-LM
- NVIDIA/TensorRT-LLM
- NVIDIA/cuda-samples
- triton-lang/triton

**Metrics:** Star velocity, commit frequency, contributor count, fork rate
**Signal value:** AI engineering activity proxy.

### 12.4 Hugging Face Activity

**API:** `https://huggingface.co/api/models`
**Signal value:** Model upload velocity, daily new models, AI development breadth.

---

## 13. Data Center and Infrastructure

### 13.1 Data Center Knowledge / DCD

**Sources:**
- Data Center Dynamics: `https://www.datacenterdynamics.com/`
- Data Center Frontier: `https://www.datacenterfrontier.com/`
- Bisnow data centers: `https://www.bisnow.com/national/data-center`

**Method:** EXA daily monitoring
**Signal value:** Buildout announcements, capacity additions, customer wins.

### 13.2 Construction Permit Data

**Sources (free where available):**
- Loudoun County VA building permits: `https://www.loudoun.gov/permits`
- Phoenix data center filings
- Dallas-Fort Worth permits
- City of Hillsboro OR permits (Intel ecosystem)
- Council Bluffs IA (Google)

**Method:** Manual or scripted permit search
**Signal value:** 18-24 month leading indicator for GPU absorption capacity.

### 13.3 FERC Interconnection Queues

**URL:** `https://www.ferc.gov/electric-transmission`
**Regional ISOs:**
- ERCOT: `https://www.ercot.com/gridinfo/resource`
- PJM: `https://www.pjm.com/planning/services-requests/interconnection-queues`
- MISO: `https://www.misoenergy.org/`

**Signal value:** Data center power demand pipeline.

### 13.4 EIA Electricity Data

**API:** `https://api.eia.gov/v2/electricity/`
**Free with registration**
**Signal value:** Power demand in data center markets, electricity prices.

---

## 14. Shipping and Logistics

### 14.1 Freight Rates

**Sources:**
- Freightos Baltic Index: `https://fbx.freightos.com/`
- Drewry Container Rates: `https://www.drewry.co.uk/supply-chain-advisors/supply-chain-expertise/world-container-index-assessed-by-drewry`

**Free indices available, detailed routes require subscription**
**Signal value:** Asia-US air freight rates correlate with high-value-density tech shipments.

### 14.2 AIS Ship Tracking — Free Tier

**Sources:**
- MarineTraffic free tier: `https://www.marinetraffic.com/`
- VesselFinder free: `https://www.vesselfinder.com/`

**Method:** Manual queries for Kaohsiung, Yangshan, Tokyo, Long Beach port activity
**Signal value:** Container flow proxies for tech shipments.

### 14.3 Port Activity Data

**Sources:**
- Port of Los Angeles statistics: `https://www.portoflosangeles.org/business/statistics/container-statistics`
- Port of Long Beach: `https://polb.com/business/port-statistics/`
- Port of Oakland: `https://www.oaklandseaport.com/performance/facts-figures/`

**Free monthly TEU data**
**Signal value:** Tech goods import flow.

### 14.4 BTS Air Cargo Statistics

**URL:** `https://www.bts.gov/topics/airlines-and-airports-0`
**Signal value:** Air cargo from Asia leads US tech shipment recognition.

---

## 15. Macroeconomic and Trade Data

### 15.1 US Census Bureau Trade Data

**URL:** `https://www.census.gov/foreign-trade/index.html`
**API:** Census API (free key)
**HS Codes relevant:**
- 8542 (Electronic integrated circuits)
- 8542.31 (Processors/controllers)
- 8542.32 (Memory)
- 8471 (Computing machines)

**Signal value:** US imports of semiconductors and computing equipment by country.

### 15.2 Taiwan MOEA Trade Statistics

**URL:** `https://www.moea.gov.tw/MNS/english/Default.aspx`
**Signal value:** Taiwan-side trade flows.

### 15.3 China General Administration of Customs

**URL:** `http://english.customs.gov.cn/`
**Signal value:** China import/export of semis, indicates demand and restriction effectiveness.

### 15.4 OECD Trade Data

**URL:** `https://stats.oecd.org/`
**Signal value:** Cross-country tech goods flows.

---

## 16. AI Industry Specific

### 16.1 AI Compute Provider Pricing

**Sources (free public pricing pages):**
- AWS EC2 pricing: `https://aws.amazon.com/ec2/pricing/`
- Azure ML pricing: `https://azure.microsoft.com/en-us/pricing/details/machine-learning/`
- GCP pricing: `https://cloud.google.com/pricing`
- Lambda Labs: `https://lambdalabs.com/service/gpu-cloud`
- CoreWeave pricing
- RunPod pricing

**Method:** Periodic snapshot via web_fetch, archive in Wayback Machine
**Signal value:** GPU pricing trends, capacity availability indicators.

### 16.2 OpenAI/Anthropic Public Communications

**Sources:**
- OpenAI blog: `https://openai.com/blog/`
- Anthropic news: `https://www.anthropic.com/news`
- xAI announcements: `https://x.ai/`

**Method:** RSS feeds, EXA monitoring
**Signal value:** Compute commitments, infrastructure announcements.

### 16.3 Sovereign AI Tracker

**Search patterns via EXA:**
- "Saudi Humain NVIDIA"
- "UAE G42 NVIDIA"
- "India IndiaAI compute"
- "Japan METI AI infrastructure"
- "France Bpifrance AI"
- "UK AI Safety Institute compute"
- "Germany sovereign AI"

**Signal value:** Non-hyperscaler 50% revenue base catalysts.

---

## 17. News and Sentiment (Free Sources)

### 17.1 Financial News Aggregators

**Free tier sources:**
- Reuters: `https://www.reuters.com/technology/`
- Bloomberg article previews (paywalled, headlines free)
- WSJ tech section headlines
- FT tech headlines
- CNBC: `https://www.cnbc.com/technology/`
- The Information (paywalled, headlines free)
- Stratechery (some free posts)

**Method:** EXA daily monitoring with NVDA-specific queries

### 17.2 SemiAnalysis (Free Posts)

**URL:** `https://www.semianalysis.com/`
**Note:** Mix of free and paid; free posts are still substantial
**Signal value:** Best independent semi research, free tier worth tracking.

### 17.3 Google Trends

**URL:** `https://trends.google.com/trends/`
**API:** Unofficial `pytrends` library
**Search terms to track:**
- "NVDA"
- "Nvidia stock"
- "Jensen Huang"
- "Blackwell"
- "Rubin"
- "GPU shortage"
- "AI bubble"

**Signal value:** Retail attention proxy.

### 17.4 Reddit Activity

**Sources:**
- r/wallstreetbets posts mentioning NVDA
- r/NVDA_Stock
- r/stocks NVDA discussions

**API:** Reddit JSON API free with auth, `https://www.reddit.com/r/wallstreetbets/search.json?q=NVDA`
**Signal value:** Retail sentiment, contrarian indicator at extremes.

### 17.5 Hacker News

**API:** `https://hacker-news.firebaseio.com/v0/`
**Signal value:** Tech/dev community sentiment toward AI, NVDA, competitors.

---

## 18. Bond and Credit Market Signals

### 18.1 NVDA Bond Yields

**Source:** FINRA TRACE via finra-markets.morningstar.com
**URL:** `https://finra-markets.morningstar.com/BondCenter/`
**Signal value:** NVDA credit spread movement indicates institutional risk perception.

### 18.2 CDS Spreads

**Source:** Limited free access; check Markit data via news mentions
**Signal value:** Default risk perception, generally minimal for NVDA but useful at extremes.

### 18.3 Treasury Yields and Yield Curve

**Source:** FRED, Treasury Direct
**Signal value:** Discount rate for high-multiple stocks like NVDA; inversions affect tech multiples.

---

## 19. Alternative Public Datasets

### 19.1 Wikipedia Pageview Statistics

**API:** `https://wikimedia.org/api/rest_v1/metrics/pageviews/`
**Signal value:** Public attention to NVDA, Jensen Huang, related topics.

### 19.2 SEC EDGAR XBRL Financial Statements

**URL:** `https://www.sec.gov/dera/data/financial-statement-data-sets`
**Signal value:** Structured financial data for NVDA and all customers, free download.

### 19.3 Federal Reserve Industrial Production by Industry

**FRED Series:** IPG3344S (Semiconductor & Other Electronic Component Manufacturing)
**Signal value:** Industry-wide production trend.

### 19.4 BEA GDP by Industry

**URL:** `https://www.bea.gov/data/gdp/gdp-industry`
**Signal value:** Macro context for semiconductor industry size.

---

## 20. NVDA-Specific Company Disclosures

### 20.1 NVDA Investor Relations Direct

**URL:** `https://investor.nvidia.com/`
**Resources:**
- Quarterly CFO commentary
- Earnings press releases
- Annual reports
- Investor presentation decks
- 10-K, 10-Q archives
- Investor day materials

### 20.2 NVDA Blog and Newsroom

**URL:** `https://blogs.nvidia.com/`
**URL:** `https://nvidianews.nvidia.com/`
**Signal value:** Product announcements, customer wins, partnership disclosures.

### 20.3 NVDA Developer Programs

**Sources:**
- NVDA Developer site activity
- CUDA toolkit release cadence
- NIM, NeMo, AI Enterprise updates
- GTC session catalog

---

## Ingestion Strategy Recommendation

For Claude Code build, organize ingestion in this priority order:

**Tier 1 (build first, daily/event-driven):**
1. EDGAR pipeline (NVDA + 11 hyperscaler/customer CIKs)
2. TWSE monthly revenue scraper (15 supply chain tickers)
3. Korea customs 10-day exports
4. NVDA Form 4 insider monitor
5. Yahoo/Stooq daily price data for cross-asset basket
6. NVDA earnings transcript pipeline
7. Hyperscaler earnings transcript pipeline

**Tier 2 (weekly cadence):**
8. FINRA short sale daily volume
9. CBOE options statistics
10. Conference/event calendar
11. SemiAnalysis free post monitor
12. Reddit and Google Trends sentiment
13. arXiv AI paper monitor
14. GitHub AI repo activity

**Tier 3 (monthly or event-driven):**
15. BIS Entity List monitor
16. US Census trade data
17. Permit and FERC interconnection data
18. AIS port activity
19. Data center industry news
20. Sovereign AI announcement search

**Tier 4 (research/manual for now):**
21. Patent filings
22. Wikipedia pageviews
23. Bond market signals
24. Hiring data

---

## Technical Notes for Claude Code Ingestion

**Required:**
- User-Agent headers for SEC EDGAR (mandatory): `User-Agent: BlackOrcaCapital research@blackorca.capital`
- Respect robots.txt and rate limits (SEC: 10 req/sec max, most sites: 1-2 req/sec)
- All timestamps in UTC, with original timezone preserved as a separate field
- Every data point tagged with `observed_at` (when ingested) and `as_of` (when data is actually available for trading)
- Source URL preserved with every record for auditability
- Versioning for any source that changes structure

**Storage pattern:**
Each source writes to `data/raw/alt/{source_name}/{date}.parquet` with a consistent schema per source. Aggregation happens in a separate pipeline step.

**Failure handling:**
Each source must have circuit breakers — if scraping fails 3 consecutive runs, alert and continue with other sources. Never let one broken scraper take down the ingestion.

**Initial backfill:**
For each source, attempt backfill to 2018-01-01 minimum where data is available. This gives 7 years of history for backtest validation.
