# Private Hermes operator pilot

An independent deployment blueprint for one isolated Linux VM on Proxmox VE.
This repository retains earlier fork history and the [original RFC](docs/rfc/agent-harness-blueprint.md).
The runtime comes from [Nous Research Hermes Agent v1.1.2](https://github.com/NousResearch/hermes-agent/tree/d8778557d325ba4ad5c7da02ec9717c7e7b72e66).
No upstream source modifications, embedded company configuration or shared control plane.

**Candidate for a synthetic lab only.** Every authenticated native Webapp user
is the owner. The pilot admits one trusted operator through Authelia. There is
no staff access, tenant isolation within the VM, provider setup or live deployment.

## Try it without privileges

Use Python 3.11+ from this directory. No dependency installation is needed.

```sh
python3 -IB pilot.py plan pilot.example.json clone
python3 -IB pilot.py plan pilot.example.json install
python3 -IB pilot.py idp pilot.example.json
python3 -B -m unittest -v test_pilot
```

Plan and idp operate entirely on local input. The example cannot be applied.
The CLI runs on the target machine, never over a remote management API.
Keep all real inputs outside this repository. Read the
[operator runbook](docs/operations.md) before using apply.
The [architecture decision](docs/adr-0001.md) defines the trust boundary and open gates.

The test suite exercises CLI plans, approval binding, synthetic Proxmox
transcripts, restore checks, digest and revision checks, guest drift and
strict IdP configuration comparison. It cannot establish that Authelia
enforces the policy, that a real image boots, or that a VM can be recovered.
No hosted workflows are included.

## Portable agent behaviour

The [standard contract candidate](contracts/standard/README.md) adds an
opt-in [SOUL.md](contracts/standard/SOUL.md), a synthetic policy fixture,
offline rendering checks and a [paired evaluation plan](contracts/standard/evaluation.md).
It does not change VM provisioning or activate a profile. Run
`python3 -IB contracts/standard/test_contract.py -v` from the repository root.
