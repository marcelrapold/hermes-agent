# Operator runbook · candidate 1

## 1. Prepare the isolation boundary

Use a dedicated lab node with [qm](https://pve.proxmox.com/pve-docs/qm.1.html),
pvesh, Python 3.11+ and local administrator access. Use a trusted root-owned
copy of these files on host and guest. Keep the manifest and all approvals
in a separate root-only directory. Never run as root from a writable checkout.
Do not put tokens, keys, passwords or cookie material into any input.

Prepare an offline reviewed, stopped Linux amd64 cloud-init template with
a local disk, cloud-init drive, unique machine identity on first boot, no
network device, no autostart, no live credentials, no host passthrough and no
custom hooks. Include systemd, Python 3.11+, Docker Engine >=28 and a preapproved
local console provisioning path. Reserve UID/GID 10001 exclusively. Use at
least 32 GiB of disk. Check free space and 4 cores / 8 GiB capacity first.
Use a separate private DHCP bridge with upstream firewall enforcement.
Deny inbound by default. Permit console management, necessary DNS/NTP and the
exact HTTPS IdP destination only. Deny hypervisor, metadata, lateral traffic,
SMTP, model and tool egress, including IPv6 and Docker forwarding. Enforce
at the network boundary outside the guest. The NIC firewall flag alone cannot
establish these rules. Confirm no automatic backup notifications leave the lab.

Copy pilot.example.json outside the tree. Set template and an unused VM ID,
bridge, VM and backup stores, private HTTPS issuer and origin without a trailing
slash, client ID and exact operator username. Use simple lower-case names.
Set template_sha256 to the hex SHA-256 of the exact local output of
`LC_ALL=C qm config TEMPLATE_ID | sha256sum`. This pins metadata only.
Separately verify the immutable template disk against its trusted build record.
A changed manifest denotes a different deployment. Never reuse an occupied ID.

Pin a reviewed Linux amd64 image with a full registry path and @sha256 digest.
Use the [official Dockerfile](https://github.com/NousResearch/hermes-agent/blob/d8778557d325ba4ad5c7da02ec9717c7e7b72e66/Dockerfile)
and [installation guide](https://github.com/NousResearch/hermes-agent/blob/d8778557d325ba4ad5c7da02ec9717c7e7b72e66/apps/docs/content/en/getting-started/installation.md).
Obtain a signed artifact through the local release process and verify signature,
source revision, build inputs, SBOM and digest **before** running it. Stage in
the guest's local Docker store with RepoDigests intact. No pull occurs in apply.
The probe checks /etc/hermes/image-provenance.json and Python SQLite >=3.51.3
(conservative [WAL fix](https://sqlite.org/wal.html#the_wal_reset_bug) floor).
An upstream build with a fallback null revision is rejected. No concrete image
digest or verified build is distributed here.

## 2. Provision on the host

For each action review the JSON and pass its own confirm value. The value
binds a plan to its inputs. It confers no authority. Require independent
local approval for the actual target. Examples below show placeholders.

```sh
python3 -IB pilot.py plan /root/pilot.json clone
python3 -IB pilot.py apply /root/pilot.json clone --confirm CLONE_HASH
python3 -IB pilot.py plan /root/pilot.json start
python3 -IB pilot.py apply /root/pilot.json start --confirm START_HASH
```

The full clone stays stopped until start. Verify its node, disk, DHCP network,
effective ACLs, cloud-init and name before starting. Serialize all admin work.
The lock is node-local. Repeating clone on the matching VM checks selected
identity, resource and NIC fields only. Repeating start on a running match
does nothing. No automatic repair or deletion. On timeout, partial clone,
conflicting ID or partial install inspect actual state before doing anything
else. Never retry a write based solely on a missing reply.

## 3. Set up Authelia and install inside the VM

```sh
python3 -IB pilot.py idp /root/pilot.json
python3 -IB pilot.py verify-idp /root/pilot.json --evidence /root/approved-subset.json
python3 -IB pilot.py plan /root/pilot.json install
python3 -IB pilot.py apply /root/pilot.json install --confirm INSTALL_HASH --evidence /root/approved-subset.json
python3 -IB pilot.py plan /root/pilot.json activate
python3 -IB pilot.py apply /root/pilot.json activate --confirm ACTIVATE_HASH --evidence /root/approved-subset.json
```

The idp command emits JSON compatible with YAML. Have the IdP administrator
review and merge only the named policy and client into the existing OIDC
section, never replace the provider. Validate against the installed Authelia
version and confirm the policy name and client ID are unique. Require a
dedicated operator identity with MFA. Independently transcribe the effective
non-secret subset in exactly the emitted structure into approved-subset.json.
Do not use a copy of the proposal as evidence. Do not supply the whole IdP
configuration. Any extra field or widened rule in this subset fails comparison.

Confirm discovery issuer and HTTPS keys, callback and exact host, TLS trust,
clock and absence of alternate authentication before activation. Installation
writes /etc/hermes-pilot/config.yaml, an owner marker, the data directory and
hermes-pilot.service. Repeating install checks for drift. Activation enables
startup at guest boot. Inspect the effective unit, environment, image defaults
and Docker network first. Keep the proxy disabled. Inspect systemctl status,
local journal and actual listeners after launch. A successful process start
alone proves no readiness or authentication property.

## 4. Acceptance before opening private ingress

Use a same-VM TLS proxy reachable only on the private operator network.
Forward HTTPS and WebSocket upgrades to 127.0.0.1:9120. Restrict Host and Origin
to the declared origin, strip client forwarding and identity headers and set
trusted Host and X-Forwarded-Proto=https yourself. Disable callback query-string
logging and caching. No direct port or public tunnel. Test with isolated lab
identities before allowing any real use.

- Anonymous HTTP and WebSocket clients cannot access protected state. No
  password, bearer shortcut, alternate provider or unprotected dashboard.
- One approved subject succeeds only after MFA. An unrelated valid account
  and a single-factor session fail. Validate callback mismatch, wrong issuer
  and audience, expired token, invalid state, PKCE mismatch and IdP outage.
  Confirm failed logins create no owner session.
- Confirm native assets and WebSocket reconnect, logout, cookie security,
  revocation and restart behaviour. A removed user must lose existing access.
  If this cannot be demonstrated, close ingress and stop the unit.
- Verify no traffic reaches a provider. Check read-only config, mounts, file
  ownership, actual effective image and clean shutdown. Record measured
  recovery times. These are pending lab gates, not results of the offline tests.

## 5. Backup, recovery and rollback

Close ingress, drain work, stop the guest service and shut down the VM
cleanly. Verify the stopped state. Use an encrypted, access-controlled,
file-backed backup store separate from the VM disk. Review and apply backup
as above. [vzdump](https://pve.proxmox.com/pve-docs/vzdump.1.html) produces
a full zstd archive. Record an independently authenticated SHA-256 and the
manifest, image and policy versions separately. Repeated backup makes another
recovery point. Keep archives private even in a synthetic lab.

Stage a trusted local copy under /var/lib/vz/dump with its original name.
Perform recovery on a quarantined node with no autostart orchestration.
Use a fresh ID and a separately verified archive checksum.

```sh
python3 -IB pilot.py plan /root/pilot.json restore --restore-id 9600 --archive /var/lib/vz/dump/vzdump-qemu-9501-2026_01_02-10_00_00.vma.zst --sha256 ARCHIVE_HASH
```

Repeat with apply and --confirm RESTORE_HASH after inspection.
[qmrestore](https://pve.proxmox.com/pve-docs/qmrestore.1.html) uses a fresh
identity. The following step removes net0 and disables autostart. A failure
between these steps can leave the original network definition. Do not boot
until independently verifying no NIC or passthrough, no autostart and full
isolation. Boot only offline. Check state, SQLite integrity including WAL,
session invalidation and outstanding effects before any promotion. For
rollback, approve a compatible previous release and restore point, fence the
old VM and reconcile side effects first. Never reconnect a restored owner
session automatically. No in-place downgrade or automatic promotion.
