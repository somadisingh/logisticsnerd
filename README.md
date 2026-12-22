# LogisticsNerd

## Semantic pipeline · phase 3.1 research preview

On this branch, `npm run demo:parcels` launches **phase 3.1**. Stock Ministral 3 8B interprets each question, proposes changes to the last approved report and checks disputed conditions. The application validates the proposed fields and builds read-only SQL. No model fine-tuning or additional model is involved.

The five original logistics questions passed in the fixed replay. Phase 3.1 passed 48 of 64 fresh scenarios and 17 of 24 continuous browser checks. It can miss filters or misread follow-ups. Check the scope and numbers before relying on an answer. This research preview leaves the production default unchanged. See the [full evaluation](docs/parcel-phase31-review.md) and [examples and data notes](docs/parcel-demo.md).

### Run on Apple Silicon

Use Node.js 24 and Python 3.12 on an Apple Silicon Mac. The demo starts its own temporary PostgreSQL database and local services on ports 8001, 5187 and 11439. No database credentials are required. Allow space for approximately 5.6 GB of weights plus dependencies and temporary downloads.

```sh
git clone --branch semantic_pipeline https://github.com/somadisingh/logisticsnerd.git
cd logisticsnerd
npm ci
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-purchasing-dev.txt
venv=.local-planning/local-ai/gemma-qlora/venv
python3.12 -m venv "$venv"
"$venv/bin/python" -m pip install mlx==0.32.5 mlx-lm==0.32.2 transformers==5.26.0 llguidance==1.9.1
```

The shared environment has a historical directory name. The demo loads only the [stock MLX Ministral checkpoint](https://huggingface.co/mlx-community/Ministral-3-8B-Instruct-2512-4bit/tree/182f003f01daa75f9de0f2c4d379722fd0bc1c61). Choose one source for the same weights.

* **Automatic download** — Proceed directly to the verification command below. It downloads missing files from the pinned Hugging Face revision.
* **[GitHub release](https://github.com/somadisingh/logisticsnerd/releases/tag/semantic_pipeline)** — For an offline model install, download the 11 archive parts, LICENSE-2.0.txt and SHA256SUMS into an empty folder at `$HOME/Downloads/semantic_pipeline`. Use a fresh checkout and allow another 5.6 GB for the parts. Run these commands before verification.

```sh
parts="$HOME/Downloads/semantic_pipeline"
dest=.local-planning/local-ai/ministral-qlora
(cd "$parts" && shasum -a 256 -c SHA256SUMS) &&
  mkdir -p "$dest" &&
  cat "$parts"/ministral-mlx.tar.part-a[a-k] | tar -xf - -C "$dest"
```

Verify the files and start the demo. Stop if verification fails.

```sh
"$venv/bin/python" scripts/prepare_guide_mlx.py && npm run demo:parcels
```

Open [Ask LogisticsNerd](http://127.0.0.1:5187/), pick an editable parcel question and press Enter. Ctrl+C discards the temporary database. It contains 6,718 historical deliveries adapted from [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) with fictional parties and warehouse activity. The adapted dataset is for noncommercial educational use under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

The following instructions are for the separate general guide. The Windows and Ollama instructions do not reproduce the phase 3.1 MLX evaluation.

## Team testing · local AI

Use the [test branch](https://github.com/somadisingh/logisticsnerd/tree/test) with fictional data. The hosted site only provides built-in help. These instructions use the same stock Ministral 8B model through Ollama on both platforms. The optional Apple Silicon MLX setup is [below](#model-setup).

Install Git, Node.js 24, Python 3.12, [PostgreSQL 17](https://www.postgresql.org/download/) with command-line tools, and [Ollama](https://ollama.com/download). Start PostgreSQL on port 5432 and open the Ollama desktop app. Allow several GB for the model. Use a new terminal and a fresh checkout. Run one command at a time and stop on any error.

### Windows · PowerShell

Use native Windows tools throughout. Include the Python launcher during installation. The PostgreSQL path below assumes the standard installer location. Change 17 if you installed another version. Use the PostgreSQL password chosen during installation when prompted.

```powershell
git clone --branch test https://github.com/somadisingh/logisticsnerd.git logistics-ai-test
Set-Location logistics-ai-test
$env:Path = "C:\Program Files\PostgreSQL\17\bin;$env:Path"
Get-Command git,node,npm.cmd,py,createdb,pg_dump,ollama
node --version
pg_dump --version
npm.cmd ci
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-purchasing.txt
createdb -h 127.0.0.1 -U postgres -W logistics_ai_test
.\.venv\Scripts\python.exe scripts\configure-local-test.py
.\.venv\Scripts\python.exe -m logistics_persistence.migrate
ollama pull ministral-3:8b-instruct-2512-q4_K_M
ollama show ministral-3:8b-instruct-2512-q4_K_M
```

Start the API in that window. On subsequent days, start here from the checkout with PostgreSQL and Ollama running.

```powershell
.\.venv\Scripts\python.exe -m uvicorn logistics_persistence.api:app --host 127.0.0.1 --port 8001 --env-file .env.local
```

In a second PowerShell window in the checkout run `npm.cmd run dev -- --port 5173 --strictPort`. Using npm.cmd and the virtual environment executable avoids PowerShell script execution policy changes. Skip the Mac steps.

### macOS · Terminal

With Homebrew, install and start the prerequisites below if needed. The commands assume Homebrew PostgreSQL with your macOS username as the database owner. Enter that username at the configuration prompt and press Return for an empty password if local access uses trust authentication.

```sh
brew install node@24 python@3.12 postgresql@17
brew services start postgresql@17
export PATH="$(brew --prefix node@24)/bin:$(brew --prefix postgresql@17)/bin:$PATH"
git clone --branch test https://github.com/somadisingh/logisticsnerd.git logistics-ai-test
cd logistics-ai-test
npm ci
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-purchasing.txt
createdb -h 127.0.0.1 -U "$(whoami)" logistics_ai_test
.venv/bin/python scripts/configure-local-test.py
.venv/bin/python -m logistics_persistence.migrate
ollama pull ministral-3:8b-instruct-2512-q4_K_M
ollama show ministral-3:8b-instruct-2512-q4_K_M
```

Start the API here each time PostgreSQL and Ollama are running.

```sh
.venv/bin/python -m uvicorn logistics_persistence.api:app --host 127.0.0.1 --port 8001 --env-file .env.local
```

In a second Terminal window in the checkout run `PATH="$(brew --prefix node@24)/bin:$PATH" npm run dev -- --port 5173 --strictPort`.

### Check local inference and try the guide

1. Open [API health](http://127.0.0.1:8001/api/purchasing/health) and check that `configured` is true. Open [LogisticsNerd](http://127.0.0.1:5173/) and select **Ask LogisticsNerd**.
2. Ask “How do I match an order to the right buyer?” Run `ollama ps` immediately in another terminal. You should see Ministral loaded. For stronger confirmation, inspect the POST to `/internal/local-guide` in browser developer tools under Network. A numeric `generationMs` confirms inference. Built-in explanations and arithmetic can work even with the model offline.
3. Try the examples below. For memory, send “Ana ordered 13 cups.” then “I shipped 5 to Ana.” Reopen the same page in the same browser profile and ask “How many cups do I owe Ana?” Expect 8. Use **More tools → Clear conversation** to erase chat memory. Saved workspace records persist.
4. Report OS, model, exact prompt, expected and actual result, and any sanitized error. Keep credentials and real records private. Stop both terminal processes with Ctrl+C.

If setup fails, confirm `git branch --show-current` prints `test`. Run `pg_dump --version` in the migration terminal and ensure it matches or exceeds the server version. If the database already exists, stop and check its owner and purpose before proceeding. The helper refuses to overwrite .env.local. Keep that file private. If inference fails, check [Ollama models](http://127.0.0.1:11434/api/tags), confirm the exact tag above and restart Vite after changing settings. Use the manual two-terminal flow above for desktop Ollama. The Mac-only launcher below requires a separate model cache.

### Optional Windows test · fine-tuned GGUF

The [Windows GGUF release](https://github.com/somadisingh/logisticsnerd/releases/tag/ministral-3-8b-2512-gguf-lora-v1) bundles the experimental MLX conversation adapter into a stand-alone Q4_K_M model. The installer downloads four parts, checks SHA-256 hashes and imports the model under a separate Ollama tag. No MLX installation or separate base download is needed for this model. Allow 20 GB free in addition to any stock model. Keep the default stock model for routine testing. Stock passed all 25 live checks. The GGUF passed 24 and missed a freight clarification. We tested the import and inference on macOS. Native Windows validation is pending.

Complete the Windows instructions through migration first. Leave Ollama running. In PowerShell at the repository root run the following commands. If a download fails, rerun the installer to reuse verified parts.

```powershell
.\.venv\Scripts\python.exe scripts\install_ministral_gguf.py
ollama show logisticsnerd-ministral:v1
```

Start the API as above. Stop Vite if running. In the second PowerShell window use the following commands to select the experimental model for this session.

```powershell
$env:LOGISTICS_GUIDE_BACKEND = "ollama-lora"
npm.cmd run dev -- --port 5173 --strictPort
```

Repeat the buyer question above and check that `ollama ps` shows `logisticsnerd-ministral:v1`. To switch back, stop Vite, run `$env:LOGISTICS_GUIDE_BACKEND = "ollama"` and restart Vite with the stock model installed. You can also use `ollama run logisticsnerd-ministral:v1` to test raw text outside the app. Raw replies bypass the app’s safety and arithmetic checks. Never use a generated answer as proof that a transaction succeeded.

[Benchmark results and limitations](docs/standalone/results/ministral-gguf-2026-12-16.md)

## Workspace walkthrough

Start at **Business setup & records**. The three workspaces share a PostgreSQL database. Changes made with the forms persist.

1. Create the workspace, then add an item and a customer. The SKU is your own product code.
2. In **Customer orders**, create an order, open its lines and add each item. For USD, enter the unit price in cents. Check quantities and dates before submitting. Submission locks the order.
3. In **Purchasing**, match the order number under **Customer demand**. Add suppliers and stock locations in Business when needed. Record the supplier’s quote, prepare and allocate the purchase, then have an authorized person check and approve it.
4. Record what actually arrives. Use reservation splits to set goods aside for a customer. In **Shipping**, prepare a shipment, dispatch it when the goods leave, and record carrier updates manually.

## Ask LogisticsNerd

Open the chat and try **What next?**, **Explain this screen** or **Which fields are required?**. Click a form field to focus the question. The default beginner guide follows the current task. Ask “Where was I?” to resume. On refresh, the guide checks saved order lines. One delivered shipment does not finish an order that still has outstanding items. Use **Check my work** to find a missing or invalid field. Chat can flag an excessive shipment quantity or reservation split. Compare names, prices and dates with the original documents yourself.

Open **More tools** to switch between **Beginner · step by step** and **Short answers**, browse topics or get help with a particular form. Local mode also offers record checks there.

Use **Browse logistics topics** for short explanations and examples. Try **What is a backorder?**, **Give me an example** or **Compare FIFO and FEFO**. The library covers receiving, stock, purchasing, warehouse work, delivery and returns. Further reading opens an external site only when you select a link.

To check a saved delivery locally, note its receipt number after saving. In **Purchasing → Purchase progress**, enter it in **Receipt number for chat**, select **More tools → Record context → Saved receipt** in chat and ask **Which purchase order is this receipt linked to?** For a delivery still on the form, choose **Selected receipt line**. The guide checks one purchase line at a time.

Ordinary conversation, the open panel and an unsent general question follow you between pages in the same tab. Use **More tools → Clear conversation → Clear chat** to erase the history and draft. Keep passwords and confidential information out of chat. A record check expires when you change the form or leave the page. A confirmed review shows instructions. Only the workspace form saves a change.

In local chat, try “Ana ordered 13 white cups”, “I sent five to Ana”, “Actually six”, then “What is a backorder?” and “How many do I still owe her?” The guide can recall seven remaining and preview “What if I send two more?” without recording a shipment. With local setup configured, encrypted order facts survive closing the browser in the same profile, workspace, actor and page. Anyone using that profile with the same local workspace can recall them. **Clear chat** also erases remembered orders on all three pages for that workspace and actor. Use a separate message for each movement and say “more” for another delivery. Check saved records before acting. [Order memory, supported wording and limits](docs/standalone/local-ai/conversations/order-memory/README.md)

### Check quantities and prices

Enter all figures for one calculation in one message. Use digits and give each quantity a label. **Checked calculation** means the guide checked the arithmetic on your figures. Verify the actual order or stock record separately. These calculations leave orders, forms and saved chat balances unchanged.

| Try asking | Result |
| --- | --- |
| Ordered 55, shipped 12 and shipped 9 more. How many left? | 34 outstanding |
| Received 50, 3 damaged and 8 reserved. How many available? | 47 usable and 39 available |
| 5 mugs cost $12.50. Unit price? | 250 cents each |
| Split USD 10 freight across 3 shipments | One share of USD 3.34 and two of USD 3.33 |
| 12.5% off $19.99 | USD 17.49 payable |

Use USD, EUR or GBP for two-decimal currency amounts. The guide reads $ as USD. For supplier returns, give separate counts, such as “40 received, 3 damaged, 2 returned to supplier”. [Calculation rules and limits](docs/standalone/results/ministral-phase-4-2026-12-15.md)

### Local setup

Use a Node version supported by [package.json](package.json), Python 3.11+ and a dedicated PostgreSQL workspace. Follow [database and owner setup](docs/purchasing/setup.md#local-runtime) for the migration and private settings. Copy [.env.example](.env.example) to `.env.local` only for a new setup. Keep the API token on the server. Verified record checks require PostgreSQL on this computer.

```sh
npm ci
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-purchasing-dev.txt
```

If switching from the desktop Ollama instructions above, remove the two LOGISTICS_GUIDE_ lines from .env.local before using the managed launcher so it can select its own backend and port. On a configured Mac, run `npm run dev:guide`. The launcher prefers stock MLX on Apple Silicon when its environment and weights are present. Otherwise it starts Ollama. The startup log names the backend. Open [LogisticsNerd](http://127.0.0.1:5173/) and stop the local model, API and Vite together with Ctrl+C. The launcher uses your configured database. It does not migrate, seed or download weights.

#### Model setup

For stock MLX, use Python 3.12 on Apple Silicon. The following commands prepare the shared MLX environment and download approximately 5.6 GB from the pinned MLX Community revision. Skip installation if the environment is already provisioned.

```sh
venv=.local-planning/local-ai/gemma-qlora/venv
python3.12 -m venv "$venv"
"$venv/bin/python" -m pip install mlx==0.32.5 mlx-lm==0.32.2 transformers==5.26.0 llguidance==1.9.1
"$venv/bin/python" scripts/prepare_guide_mlx.py
LOGISTICS_GUIDE_BACKEND=mlx npm run dev:guide
```

Use `LOGISTICS_GUIDE_BACKEND=ollama npm run dev:guide` to force the [Ollama fallback](scripts/run-local-guide.sh). The [Ollama release](https://github.com/somadisingh/logisticsnerd/releases/tag/ministral-3-8b-2512-q4-k-m-v1) includes weights and installation instructions. The separate [experimental MLX adapter](https://github.com/somadisingh/logisticsnerd/releases/tag/ministral-3-8b-2512-mlx-lora-v1) is for offline evaluation only. The app never loads it.

Without the model, [start the API and Vite separately](docs/purchasing/setup.md#local-runtime). Built-in help remains available. To use a separately managed local Ollama, set `LOGISTICS_GUIDE_OLLAMA_PORT` to its port before starting Vite. The Ollama selector expects `ministral-3:8b-instruct-2512-q4_K_M`. Vite development and preview support local inference and record checks. Hosted pages run built-in help and the topic library inside the browser. Hosted chat has no access to Ministral, the saved receipt lookup or the record review tools. [Hosted installations](documentation/hosting-standalone.md) require an owner password.

## Verify a change

```sh
npm test
npm run test:knowledge
npm run build:production
npm run test:hosting
.venv/bin/python -m unittest discover -s tests_python
.venv/bin/python -m unittest discover -s tests_api
.venv/bin/python scripts/test-postgres.py
npx playwright install chromium
npm run test:guide
npm run test:guide:hosted
```

The browser test needs free ports 8001 and 5187. The hosted browser test also uses 5188. It creates a disposable database, enters an order in Chromium and follows it through delivery. For the 25 live selector checks, run `npm run test:guide -- --with-model` with port 11439 free. Set `LOGISTICS_GUIDE_BACKEND=mlx` or `LOGISTICS_GUIDE_BACKEND=ollama` to compare the same questions on each runtime.

See [Business records](docs/purchasing/business-workspace.md), [Purchasing](docs/purchasing/setup.md), [Shipping](docs/purchasing/shipping-workspace.md), the [knowledge audit](docs/standalone/results/logistics-library-2026-12-12.md), the [LocalAI review](docs/standalone/results/local-guide-2026-12-12.md) and [experiment reproducibility notes](docs/standalone/local-ai/README.md). Earlier sample workflows, supplier comparisons and parcel experiments are historical fixtures. Their pages and APIs have been retired.
