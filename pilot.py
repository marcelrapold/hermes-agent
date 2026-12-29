"""Offline by default. Only explicit apply may change the local machine."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import re
import subprocess
import sys

REV = "d8778557d325ba4ad5c7da02ec9717c7e7b72e66"  # NousResearch v1.1.2
ROOT = Path("/etc/hermes-pilot")
DATA = Path("/var/lib/hermes-pilot")
UNIT = Path("/etc/systemd/system/hermes-pilot.service")
NAME = "hermes-pilot"
HEX = r"[0-9a-f]{64}"
LABEL = r"[a-z][a-z0-9-]{0,61}[a-z0-9]"
DNS = rf"(?:{LABEL}\.)+[a-z]{{2,24}}"
ACTIONS = ("clone", "start", "backup", "restore", "install", "activate")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def unique(pairs):
    require(len(pairs) == len(dict(pairs)), "duplicate field")
    return dict(pairs)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"), object_pairs_hook=unique)


def dump(obj):
    return json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def vmid(v):
    return type(v) is int and 100 <= v <= 999999999


def validate(c, live=False):
    fields = dict(template_sha256=HEX, bridge=r"vmbr[1-9][0-9]{0,3}",
                  storage=LABEL, backup_storage=LABEL, client=LABEL, operator=LABEL,
                  origin="https://" + DNS, issuer="https://" + DNS,
                  image=DNS + r"/[a-z0-9]+(?:[/-][a-z0-9]+)*@sha256:" + HEX)
    require(type(c) is dict and set(c) == set(fields) | {"vmid", "template", "version"},
            "unknown or missing field")
    require(type(c["version"]) is int and c["version"] == 1, "schema")
    require(vmid(c["vmid"]) and vmid(c["template"]) and c["vmid"] != c["template"], "VM IDs")
    for k, pattern in fields.items():
        require(type(c[k]) is str and re.fullmatch(pattern, c[k]), "invalid " + k)
    require(c["origin"] != c["issuer"] and c["storage"] != c["backup_storage"], "separation")
    if live:
        for k in ("template_sha256", "image", "origin", "issuer"):
            require("example." not in c[k] and "0" * 64 not in c[k], "replace example " + k)


def auth(c):
    # Public authorization-code client. A single owner is entrusted with the VM.
    policy = "owner_" + c["client"].replace("-", "_")
    client = dict(client_id=c["client"], public=True, authorization_policy=policy,
                  require_pkce=True, pkce_challenge_method="S256",
                  redirect_uris=[c["origin"] + "/auth/callback"],
                  scopes=["openid", "profile", "email"], grant_types=["authorization_code"],
                  response_types=["code"], token_endpoint_auth_method="none")
    rule = dict(policy="two_factor", subject=[["user:" + c["operator"]]])
    policies = {policy: dict(default_policy="deny", rules=[rule])}
    return {"identity_providers": {"oidc": dict(authorization_policies=policies, clients=[client])}}


def config(c):
    return dict(webapp=dict(enabled=True, host="0.0.0.0", port=9120, public_url=c["origin"]),
                dashboard=dict(oauth=dict(provider="self-hosted", self_hosted=dict(
                    issuer=c["issuer"], client_id=c["client"], scopes="openid profile email"))))


def check_auth(c, evidence):
    require(dump(evidence) == dump(auth(c)), "missing or mismatched approved IdP subset")


def service(c):
    args = ["/usr/bin/docker", "run", "--rm", "--pull=never", "--name", NAME,
            "--user=10001:10001", "--read-only", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--pids-limit=512", "--memory=4g",
            "--tmpfs=/tmp:rw,nosuid,nodev,size=512m,mode=1777",
            "--env=HOME=/opt/data", "--env=HERMES_HOME=/opt/data",
            "--publish=127.0.0.1:9120:9120",
            f"--mount=type=bind,src={DATA},dst=/opt/data",
            f"--mount=type=bind,src={ROOT}/config.yaml,dst=/opt/data/config.yaml,readonly",
            "--entrypoint=/opt/hermes/.venv/bin/hermes", c["image"],
            "gateway", "run", "--no-supervise"]
    return f"""[Unit]
Description=Hermes private operator pilot
Requires=docker.service
After=docker.service network-online.target
StartLimitBurst=3
StartLimitIntervalSec=120
[Service]
Type=simple
ExecStart={' '.join(args)}
KillSignal=SIGTERM
TimeoutStopSec=60
Restart=on-failure
RestartSec=10
UMask=0077
[Install]
WantedBy=multi-user.target
"""


def identity(c):
    return "pilot-" + digest(dump(c).encode())[:24]


def plan(c, op, restore_id=None, archive=None, checksum=None):
    validate(c)
    require(op in ACTIONS, "action")
    v, t, tag = str(c["vmid"]), str(c["template"]), identity(c)
    if op == "restore":
        require(vmid(restore_id) and restore_id not in (c["vmid"], c["template"]), "fresh restore ID")
        require(re.fullmatch(r"/var/lib/vz/dump/vzdump-qemu-" + v + r"-[0-9_-]+\.vma\.zst",
                             archive or "") and re.fullmatch(HEX, checksum or ""), "archive and sha256")
        return [["qmrestore", archive, str(restore_id), "--unique", "1", "--storage", c["storage"]],
                ["qm", "set", str(restore_id), "--onboot", "0", "--delete", "net0",
                 "--description", "quarantine-" + tag]]
    require(restore_id is None and archive is None and checksum is None, "restore options")
    if op == "clone":
        return [["qm", "clone", t, v, "--full", "1", "--storage", c["storage"], "--name", tag],
                ["qm", "set", v, "--onboot", "0", "--cores", "4", "--memory", "8192",
                 "--net0", "virtio,bridge=" + c["bridge"] + ",firewall=1",
                 "--ipconfig0", "ip=dhcp", "--description", tag]]
    if op == "start":
        return [["qm", "start", v]]
    if op == "backup":
        return [["vzdump", v, "--storage", c["backup_storage"], "--mode", "stop", "--compress", "zstd"]]
    if op == "install":
        return {"config.yaml": config(c), "hermes-pilot.service": service(c)}
    return [["systemctl", "daemon-reload"], ["systemctl", "enable", "--now", UNIT.name]]


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=7200,
                          env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}).stdout


def settings(raw):
    return dict(line.split(": ", 1) for line in raw.splitlines() if ": " in line)


def check_vm(c, raw):
    s = settings(raw)
    net = s.get("net0", "").split(",")
    require(s.get("name") == s.get("description") == identity(c) and s.get("onboot", "0") == "0"
            and s.get("cores") == "4" and s.get("memory") == "8192"
            and "bridge=" + c["bridge"] in net and "firewall=1" in net
            and not any(re.fullmatch(r"net\d+", k) and k != "net0" for k in s)
            and not any(k.startswith(("args", "hookscript", "hostpci", "usb", "virtiofs")) for k in s),
            "foreign or changed VM")


def host(c, op, steps, checksum, call=run):
    v = str(c["vmid"])
    occupied = {str(x["vmid"]) for x in json.loads(call("pvesh", "get", "/cluster/resources",
                                                     "--type", "vm", "--output-format", "json"))}
    if op == "restore":
        require(steps[0][2] not in occupied, "restore target occupied")
        with open(steps[0][1], "rb") as src:
            require(hashlib.file_digest(src, "sha256").hexdigest() == checksum, "backup checksum")
    elif v in occupied:
        check_vm(c, call("qm", "config", v))
        if op == "clone":
            return "already provisioned"
        status = call("qm", "status", v).strip()
        if op == "start" and status == "status: running":
            return "already running"
        require(status == "status: stopped", "stop and drain first")
    else:
        require(op == "clone", "pilot missing")
        raw = call("qm", "config", str(c["template"]))
        s = settings(raw)
        require(digest(raw.encode()) == c["template_sha256"] and s.get("template") == "1"
                and s.get("onboot", "0") == "0" and "cloudinit" in raw
                and not any(k.startswith(("net", "args", "hookscript", "hostpci", "usb", "virtiofs",
                                          "cicustom", "cipassword")) for k in s), "template drift")
    for step in steps:
        call(*step)
    if op == "clone":
        check_vm(c, call("qm", "config", v))
    if op == "restore":
        target = steps[0][2]
        restored = settings(call("qm", "config", target))
        require(not any(k.startswith("net") for k in restored)
                and call("qm", "status", target).strip() == "status: stopped", "quarantine failed")
    return "completed"


def image_check(c, call=run):
    version = call("/usr/bin/docker", "version", "--format", "{{.Server.Version}}")
    require(int(version.split(".")[0]) >= 28, "Docker 28+ required for localhost publishing")
    image = c["image"]
    meta = json.loads(call("/usr/bin/docker", "image", "inspect", image))[0]
    require(image in meta["RepoDigests"] and meta["Os"] == "linux"
            and meta["Architecture"] == "amd64", "unexpected artifact")
    for item in meta["Config"]["Env"]:
        require(not item.split("=")[0].startswith(("HERMES_DASHBOARD_", "HERMES_WEBAPP_",
                                                   "NOUS_", "HERMES_GATEWAY_TOKEN")), "auth override")
    probe = ("import json,pathlib,sqlite3;"
             "p=json.loads(pathlib.Path('/etc/hermes/image-provenance.json').read_text());"
             "print(json.dumps([p['revision'],sqlite3.sqlite_version]))")
    report = call("/usr/bin/docker", "run", "--pull=never", "--rm", "--network=none",
                  "--read-only", "--user=10001:10001", "--cap-drop=ALL",
                  "--security-opt=no-new-privileges", "--entrypoint=/opt/hermes/.venv/bin/python",
                  image, "-IBc", probe)
    rev, sqlite = json.loads(report)
    require(rev == REV and tuple(map(int, sqlite.split("."))) >= (3, 51, 3), "revision or SQLite")


def safe(path, uid, directory):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    require(kind(info.st_mode) and info.st_uid == uid and not info.st_mode & 0o022, "unsafe " + path.name)


def guest(c, op, evidence, call=run):
    check_auth(c, evidence)
    image_check(c, call)
    files = {ROOT / "config.yaml": dump(config(c)), UNIT: service(c), ROOT / "owner": identity(c)}
    if op == "install" and not ROOT.exists():
        require(not UNIT.exists() and not DATA.exists(), "existing installation")
        ROOT.mkdir(mode=0o755)
        DATA.mkdir(mode=0o700)
        os.chown(DATA, 10001, 10001)
        for path, value in files.items():
            with path.open("x", encoding="utf8") as out:
                out.write(value)
            path.chmod(0o644)
    safe(ROOT, 0, True)
    safe(DATA, 10001, True)
    for path, value in files.items():
        safe(path, 0, False)
        require(path.read_text(encoding="utf8") == value, "installed file drift")
    for item in (".env", "auth.json", "webapp/sign-in-registration.json"):
        require(not os.path.lexists(DATA / item), "unexpected credential source")
    if op == "activate":
        require(not os.path.lexists(str(UNIT) + ".d"), "service overrides")
        for step in plan(c, op):
            call(*step)
        call("systemctl", "is-active", "--quiet", UNIT.name)
        return "start requested; keep ingress closed until browser acceptance"
    return "installed; no service started"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["plan", "apply", "idp", "verify-idp"])
    parser.add_argument("manifest")
    parser.add_argument("action", nargs="?", choices=ACTIONS)
    parser.add_argument("--evidence")
    parser.add_argument("--confirm")
    parser.add_argument("--restore-id", type=int)
    parser.add_argument("--archive")
    parser.add_argument("--sha256")
    a = parser.parse_args(argv)
    c = read(a.manifest)
    validate(c, a.mode == "apply")
    if a.mode in ("idp", "verify-idp"):
        require(not a.action and not a.confirm, "unexpected action")
        if a.mode == "idp":
            print(dump(auth(c)), end="")
        else:
            require(a.evidence, "provide approved IdP subset")
            check_auth(c, read(a.evidence))
            print("policy subset matches; live assignment unverified")
        return
    steps = plan(c, a.action, a.restore_id, a.archive, a.sha256)
    review = dict(action=a.action, instance=identity(c), upstream=REV, steps=steps,
                  checksum=a.sha256, idp=auth(c))
    token = digest(dump(review).encode())
    if a.mode == "plan":
        print(dump(dict(review, confirm=token)), end="")
        return
    require(a.confirm == token, "review the matching plan first")
    require(sys.platform == "linux" and os.geteuid() == 0, "Linux root required")
    require(sys.flags.isolated, "invoke Python with -I")
    import fcntl
    with open("/run/hermes-pilot.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if a.action in ("install", "activate"):
            require(a.evidence, "approved Authelia subset required")
            print(guest(c, a.action, read(a.evidence)))
        else:
            require(Path("/etc/pve").is_dir(), "Proxmox host required")
            print(host(c, a.action, steps, a.sha256))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, IndexError, subprocess.SubprocessError) as exc:
        sys.exit("refused: " + (str(exc) if type(exc) is ValueError else type(exc).__name__))
