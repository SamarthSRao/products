# The product bar

Distilled 1 Dec 2026 from pages that were actually fetched this session. Use this when writing product ideas for a drop. Samarth writes all the code; a product idea is a spec that could sit on a landing page like these.

Samarth wrote "jelllykite.site". `https://jellykite.site` failed TLS from this machine (unexpected EOF). `https://jellykite.com` loaded and is an unrelated Hong Kong consultancy ("customized system service startup"). The product that matches his request is **[Jellykit](https://jellykit.site/)** (`jellykit.site`): 540+ free in-browser tools, no upload. The bar below uses Jellykit, not jellykite.com.

## Jellykit — jellykit.site

Fetched: `https://jellykit.site/` (HTTP 200) and `https://jellykit.site/privacy/` (HTTP 200).

What it is: 546 free browser tools in 12 categories (images, PDFs, data, developer, text, design, files, utilities, business, social, security, media). Who it's for: anyone who would otherwise upload a file to a random website to compress a PDF, convert an image, or format JSON.

What makes it good:

- One sharp promise, repeated everywhere: "Everything you need. Right in your browser." / "No Upload." The landing counters are "546 tools, 12 categories, 0 uploads."
- The demo is the product. You drop a file; the tool runs. No account, no sign-up, no waiting list.
- A trust claim with a mechanism, not a slogan. The privacy page says files are read as an `ArrayBuffer` or `Blob` and processed with JavaScript, WebAssembly, Canvas and Web Workers on the device. There are no API routes and no server functions for processing. Heavy work goes to Web Workers so the tab stays responsive. After the first load, the app is cached and works offline.
- Honesty about limits (tab memory, HEIC, encrypted PDFs, no offline OCR).
- Pricing is simple: free, no ads, no third-party trackers. Optional "buy me a coffee." Visit counts use self-hosted Umami without cookies or IP storage.
- The page is polished and immediate. "Most used" tools are hand-picked; it says it does not track usage.

## Fanout — fanout.sh

Fetched: `https://fanout.sh/` (HTTP 200; the rendered page was also read).

What it is: a maintained learning product that maps "everything a Google L7 knows" into sequenced courses in AI research, system design, and ML math. Who it's for: developers and AI researchers who want staff-level judgment, not another link dump.

What makes it good:

- One sharp promise: "Everything a Google L7 knows. Mapped."
- You can start for free and feel the product: the rendered page listed 18 modules / 200 lessons / 27 free on AI research, and 32 modules / 226 lessons / 26 free on system design, plus public labs and a daily brief.
- Pricing is on the page, not hidden: billed monthly at $39; a yearly option quoted as $136.20 today then $227/year; a plan that includes current tracks and future courses.
- An FAQ answers buying objections (where to start, whether it is only interview prep, whether you can try before paying, how often it is updated).
- Technical depth is the product: landmark papers in sequence, from-scratch implementations, case studies, math drills, inference budgets (latency, KV cache, batching, quantization).
- It is positioned as a living archive maintained weekly, not a recorded course that goes stale.

## Mentors (only what was fetched)

**Kailash Nadh — listmonk and dictpress.** [listmonk.app](https://listmonk.app/) (HTTP 200): a self-hosted newsletter and mailing-list manager, "performance and features packed into a single binary," free and open source. Install is three commands (`--new-config`, `--install`, run) or a Docker Compose file, then visit `localhost:9000`. The page gives a concrete number: a production instance sending a campaign of 7+ million emails, a fraction of a core, peak RAM 57 MB. [dict.press](https://dict.press/) (HTTP 200): a single-binary web server for publishing searchable dictionaries, data in SQLite, no language-semantics dependency, live examples (Alar, Olam). [nadh.in](https://nadh.in/) is a plain personal site.

**Mitchell Hashimoto — Ghostty, Vagrant, Terraform.** [mitchellh.com](https://mitchellh.com/) (HTTP 200): he started Ghostty and libghostty, and was in the initial engineering team for Vagrant, Packer, Consul, Terraform, Vault, Nomad, Waypoint and more. [ghostty.org](https://ghostty.org/) (HTTP 200) meta description: "Ghostty is a fast, feature-rich, and cross-platform terminal emulator that uses platform-native UI and GPU acceleration." [Vagrant](https://developer.hashicorp.com/vagrant) (HTTP 200): "Development Environments Made Easy" — isolate dependencies in a disposable environment, one important command (`vagrant up`), a Vagrantfile, boxes. [Terraform](https://developer.hashicorp.com/terraform) (HTTP 200): "Automate Infrastructure on Any Cloud" — infrastructure as code, with a clear install and tutorial path.

**Arpit Bhayani.** [arpitbhayani.me](https://arpitbhayani.me/) (HTTP 200): first-principles writing plus products he is actually shipping — DiceDB (a Valkey fork with multi-tiering and query subscriptions), px0.ai (an open-source review workbench and speed-first IDE for AI-generated code; "zero-latency console," native Git, instant search), deckrun, and courses (System Design, Applied AI) at [courses.arpitbhayani.me](https://courses.arpitbhayani.me/) (HTTP 200). The pattern is: a real tool with a sharp job, plus writing that teaches the internals.

**Mrinal (@Hi_Mrinal / mrinalxdev).** GitHub profile and repos were fetched (HTTP 200). Public work is from-scratch and paper-driven: `shadowstream` (CDC with Postgres WAL, Redis Streams and gRPC), `semantic-code-search` (local-first search with local models), `tiny-llamacpp`, `tiny-pointers`, `adkil`, `go-grafana`, `time-cache`, `my-reads`. The bar here is "build the mechanism yourself, then productise it," not a wrapper around an API.

**Andy Pavlo.** [cs.cmu.edu/~pavlo](https://www.cs.cmu.edu/~pavlo/) (HTTP 200): research in self-driving databases, transaction processing and analytics; projects listed include NoisePage, OtterTune, Peloton, H-Store, BenchBase, Database of Databases, plus CMU 15-445/15-721. The [NoisePage README](https://github.com/cmu-db/noisepage) (HTTP 200) states a research goal (autonomous operation as a first-class design), then lists concrete internals (Postgres-compatible wire protocol, Arrow columnar storage, lock-free MVCC, LLVM JIT, relaxed-operator fusion) and a real quickstart (`psql` to localhost:15721). `https://noise.page` itself failed TLS from this machine.

**Devanshu Sharma.** No personal product landing comparable to listmonk or Ghostty was fetched. [mastra.ai](https://mastra.ai/) (HTTP 200) is a TypeScript framework for AI agents ("memory, tools, MCP, and observability to go from prototype to production"). Treat that as a workplace-associated product, not a solo shipping page, and do not copy it.

## The bar, in one checklist

A product idea is ready for the catalogue only if it could sit next to Jellykit or Fanout without looking thin:

1. **One sharp problem.** One sentence a stranger understands. Not a platform, not a bundle of features.
2. **A landing pitch.** Headline + who it is for + the promise, in plain language. Counts or a proof point on the first screen help (Jellykit's "0 uploads"; listmonk's 7M emails at 57 MB).
3. **A demo or install you can do immediately.** Drop a file, `vagrant up`, `./listmonk --install`, a free lesson, a 30–45s video. No account required to feel the product.
4. **Pricing that is on the page.** Free/open source, a one-time price, or a clear subscription with a free way in. No "pricing coming soon."
5. **Technical depth with a number someone can check.** The mechanism (Web Workers and WASM; a CRDT merge; EXPLAIN diffs; GPU-accelerated text). A benchmark or verification: latency, size, accuracy, "zero lost entries in N runs," RAM under load. A generic API wrapper fails this line.
6. **Trust, limits, and honesty.** Say what happens to the user's files or data. Say what the tool cannot do. Jellykit's limitations section is part of the polish.
7. **A specific launch path.** A named channel (Show HN, a subreddit, a 40-second X demo), not "social media."

Type A ideas (dev tools, in the Mrinal / Arpit / Kailash / Hashimoto sense) should be something an engineer would install or read the code of, usually free or open source, with a systems core. Type B ideas (consumer web apps, in the Jellykit / Photsy sense) should feel like a real product: a polished web app, one everyday problem, a demo, a pricing idea, a launch plan.

Never copy a mentor's product. Use the same *standard of sharpness and finish*.
