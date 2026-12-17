# Public deployment

The Cloudflare Pages project is `meditation-assistant` with production branch `main`.
Its production origin is `https://meditation-assistant.pages.dev`. Creating a Pages
project reserves a name. Only a successful deployment publishes a site.

The Oracle host runs the read-only FastAPI entry point behind Caddy. Streamlit,
ingestion, notebooks and the local workspace are excluded from the public image.
Vite builds the separate Pages site into `console/dist-pages`. The local build
still uses `console/dist` and `/workbench/`.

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

Run from the repository root with Docker, Poetry, Node and a Cloudflare Pages
sign-in. The example IP below is reserved for documentation and the scripts
reject it. Replace it with the verified instance address.

```sh
export API_IP=192.0.2.10
deploy/release.sh
deploy/pages.sh
```

The release script sends the built Linux ARM image directly over SSH. Docker
Compose mounts only DB_URL, VOYAGE_API_KEY and GROQ_API_KEY from the protected
host directory. Never copy the local .env or expose any secret as a Vite variable.
Check that the accounts have no paid overages enabled. Groq-only mode disables
the agent's OpenAI fallback. Tracing is off. Visitor queries go to Voyage and
Groq as needed. Public cache entries store a hash and vector without plaintext.
The cache stops accepting entries at roughly 1,000 rows and never evicts prior rows.

Caddy requests a [short-lived IP certificate](https://letsencrypt.org/docs/profiles/)
and renews it automatically. Verify TLS from a second network. The Pages script
checks HTTPS, CORS, statistics and a real library read before building and
uploading. Check `/reader`, `/statistics`, `/ask`, `/retrieval` and `/chat` by
direct navigation on the production hostname. Test a cited answer and streaming
chat. A preview hostname has no CORS permission by design. Measure the first
search and a repeated search from Hyderabad and record both timings.
Neon remains in US East (Virginia). Measure database round trips separately
before deciding whether to move any data. No database migration is part of this release.

## Limits and recovery

- Use one Uvicorn worker. Per-IP token buckets refill at 120 reads, 10 searches
  or answer requests, and 3 chat turns each minute. The shared Voyage bucket
  refills at 30 per minute. A cache hit costs no token. Hybrid search falls back
  to keyword matches, including when those matches are empty.
- The default daily ceiling is 100 generation requests across answer, chat and
  playground. It includes failed requests. A chat turn can make several model
  calls. Counters reset at UTC midnight or on process restart. These are usage
  controls, not a guarantee of a provider's pricing or account limits.
- Check `sudo docker compose ps` and `sudo docker compose logs --tail 80` inside
  the active release directory on the VM. The liveness probe never wakes Neon.
- To roll back the API, enter the previous `~/meditation/<release>` directory and
  run `sudo docker compose up -d --wait`. The Compose project name and TLS volume
  persist between releases. The secret files are shared and need separate
  rotation if changed. Roll back the site in Pages by selecting its prior
  production deployment. If the VM is reclaimed or the IP changes, take down
  stale API links and redeploy the site with the new verified address.
