# Public deployment

| Part | Where | How |
|---|---|---|
| API | Render free web service `meditation-api`, Virginia, next to Neon: https://meditation-api-e2m6.onrender.com | `render.yaml` Blueprint |
| Site | Cloudflare Pages project `meditation-assistant`: https://meditation-assistant.pages.dev | `deploy/pages.sh` |
| Reader | Cloudflare Worker `meditation-reader` (static assets only), a snapshot that needs no API: https://meditation-reader.himanshubhardwaj2398.workers.dev | `deploy/reader.sh` |

Oracle Always Free was tried first. Hyderabad returned "Out of host capacity" twice on
2026-12-18, so the stack below has its network but no VM. The Oracle files stay for a retry.

## Render (live)

The Blueprint was created from the public repository URL, so Render has no GitHub access:
pushes don't redeploy. Use **Manual Deploy** on the service, and **Manual sync** on the
Blueprint after changing `render.yaml`. `DB_URL`, `VOYAGE_API_KEY` and `GROQ_API_KEY` were
entered once in the dashboard (`sync: false`).

- **Cold start.** The free service sleeps after 15 minutes without traffic. The first request
  after that took 72 s (measured 2026-12-18), then the first search about 10 s. The site's
  banner waits up to 150 s and says why. A cold visit through the site, measured the same
  day, showed the workspace after 77 s, with no error.
- **Client IP.** Requests pass Cloudflare, a Render load balancer (10.x) and a local proxy
  (127.0.0.1). `FORWARDED_ALLOW_IPS` trusts all three, so rate limits see the visitor. Never
  set it to `*`: uvicorn then takes the leftmost `X-Forwarded-For` entry, which the client
  writes. If Cloudflare's ranges change, update the list from https://www.cloudflare.com/ips/.
- **Daily cap.** The model-call counter is in memory, so it resets each time the service wakes.

## Site and reader (Cloudflare)

Run from the repository root with Node and a Wrangler sign-in (`npx wrangler login`). The
sign-in needs the `pages (write)` and `workers_scripts (write)` scopes, on the account that
owns the `meditation-assistant` project (`npx wrangler whoami` shows both):

```sh
API_URL=https://meditation-api-e2m6.onrender.com deploy/pages.sh
deploy/reader.sh   # after `poetry run python scripts/export_reader.py`
```

**Automatic site deploys.** `.github/workflows/deploy-frontend.yml` runs `pages.sh` on every
push to `main` that touches `console/`, `deploy/pages.sh` or the workflow itself, and can be run
by hand from the Actions tab (**Run workflow**). It needs two repository secrets:
`CLOUDFLARE_API_TOKEN`, a token with only **Account · Cloudflare Pages · Edit**, and
`CLOUDFLARE_ACCOUNT_ID`. An optional repository variable `API_URL` overrides the Render
origin. Deploys run one at a time in the `production` environment. A failed API check stops
the deploy, so a sleeping or broken API never ships a site that can't reach it. The reader
Worker and the Render API are still deployed by hand.

`pages.sh` checks HTTPS, CORS, statistics and a library read against the live API before it
builds. The API allows only `https://meditation-assistant.pages.dev` (`API_WEB_ORIGIN`), so
preview hostnames get no CORS permission by design. Check `/reader`, `/statistics`, `/ask`,
`/retrieval` and `/chat` by direct navigation on the production hostname. Never expose a
secret as a `VITE_` variable: everything in the build is public.

The reader is a Worker with only static assets (`deploy/reader/wrangler.jsonc`), not a
second Pages project. Wrangler 4.151 turns `pages project create` into a Workers setup that
rewrites `console/`, and a Worker that serves only assets costs nothing per request. Its
config lives outside `console/` so Wrangler never finds it while building the site.

## Ask rollout and tracing

Deploy Render before Pages. Check that `/v1/strategies` advertises `ask_methods`
and `ask_stream`. Try a named lookup in Auto and rerun with SuttaMap on `/ask`.
Verify the selected method, evidence counts, fallback labels and citation links.
An older API keeps the new client in Auto with a single JSON response.

The reader timeline works with tracing off. Keep the production tracing flag off
until retention, access, sampling and cost have been reviewed. Test first with a
private Langfuse project and synthetic questions. Set `LANGFUSE_BASE_URL`,
`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_TRACING_ENABLED=true`
only on the API. Look up the displayed request ID in the `ask.request` metadata.
Check nested retrieval, per-model attempts and generation usage. Inspect exports
for prompt, question, source and exception text before enabling public collection.
Ask and public API observations use metadata-only capture. Local evaluation runs
outside that scope can still include content. Disable the flag to stop export.

# Oracle (not running)

The Oracle host would run the read-only FastAPI entry point behind Caddy. Streamlit,
ingestion, notebooks and the local workspace are excluded from the public image.

## Provisioning

1. Check the tenancy's home region, free plan and actual usage in the Oracle
   console. Use India South (Hyderabad, `ap-hyderabad-1`). The stack needs one free
   A1 OCPU, 6 GB RAM and 50 GB of balanced boot volume. Include other instances
   and unattached disks in the totals. Stop if any resource would be billable or
   would depend on temporary trial credits. The region guard does not check
   remaining quotas. See [Oracle Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm).
2. From `deploy/oracle`, package only the stack files with
   `zip -j /tmp/meditation-oracle.zip main.tf cloud-init.yaml .terraform.lock.hcl`.
   Create a Resource Manager stack from that ZIP. Use Terraform 1.5 or later.
   Set the compartment and tenancy IDs, region, an OpenSSH **public** key and the
   administrator's public IPv4 address with a /32 suffix. An API key, private
   SSH key and application credentials never belong in this ZIP.
3. Review the Terraform plan before applying. Expect a new private VCN, gateway,
   route table, security list, subnet and one Ubuntu ARM VM with a public IP.
   Only TCP 80 and 443 are public. SSH is restricted to the supplied address.
   [Hyderabad has one availability domain](https://docs.oracle.com/en-us/iaas/Content/General/Concepts/regions.htm).
   If A1 capacity is unavailable, retry the same stack later. Check for partial
   resources before retrying. Keep the same free shape and account tier.
4. Verify the SSH host fingerprint using the instance console before trusting
   the host locally. Wait for cloud-init. Use the stack's `api_ip` output.
   The deployment scripts require a verified known-hosts entry and SSH access
   for `ubuntu`. When the administrator's IP changes, update `ssh_source`.

## Release

Run from the repository root with Docker and Poetry. The example IP below is reserved for documentation and the scripts
reject it. Replace it with the verified instance address.

```sh
export API_IP=192.0.2.10
deploy/release.sh
```

The release script sends the built Linux ARM image directly over SSH. Docker
Compose mounts only DB_URL, VOYAGE_API_KEY and GROQ_API_KEY from the protected
host directory. Never copy the local .env or expose any secret as a Vite variable.
Check that the accounts have no paid overages enabled. Groq-only mode disables
the agent's OpenAI fallback. Tracing is off. Visitor queries go to Voyage and
Groq as needed. Public cache entries store a hash and vector without plaintext.
The cache stops accepting entries at roughly 1,000 rows and never evicts prior rows.

Caddy requests a [short-lived IP certificate](https://letsencrypt.org/docs/profiles/)
and renews it automatically. Verify TLS from a second network. If the API moves here,
set `API_WEB_ORIGIN` as on Render, rerun `deploy/pages.sh` with the new `API_URL`, and
measure a repeated search from Hyderabad: Neon stays in Virginia, and one hybrid search
makes about 26 database round trips.

## Limits and recovery (both hosts)

- Use one Uvicorn worker. Per-IP token buckets refill at 120 reads, 10 searches
  or answer requests, and 3 chat turns each minute. The shared Voyage bucket
  refills at 30 per minute. A cache hit costs no token. Hybrid search falls back
  to keyword matches, including when those matches are empty.
- The default daily ceiling is 100 generation requests across answer, chat and
  playground. It includes failed requests. A chat turn can make several model
  calls. Counters reset at UTC midnight or on process restart. These are usage
  controls, not a guarantee of a provider's pricing or account limits.
- On Render, read the service's Logs and Events pages. On Oracle, check `sudo docker compose ps` and `sudo docker compose logs --tail 80` inside
  the active release directory on the VM. The liveness probe never wakes Neon.
- To roll back the API, enter the previous `~/meditation/<release>` directory and
  run `sudo docker compose up -d --wait`. The Compose project name and TLS volume
  persist between releases. The secret files are shared and need separate
  rotation if changed. On Render, roll back from the service's Events page. Roll back the
  site in Pages by selecting its prior production deployment. If the VM is reclaimed or the IP changes, take down
  stale API links and redeploy the site with the new verified address.
