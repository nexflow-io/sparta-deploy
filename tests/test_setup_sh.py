"""
L42 -- setup.sh says only what it checked (B6 + R6 of Sparta 0.1.14;
ruled 2026-11-21 02:10 CST).

    python3 tests/test_setup_sh.py [path/to/setup.sh]

With no argument it tests this repository's setup.sh. release.sh (in the
sparta repo) runs it on the PACKAGED setup.sh -- the exact file a customer
gets, after the version is substituted -- and refuses to package on a
failure. Standard library only; no Docker, no network.

What went wrong: the closing banner branched on "an .env exists" alone.
Every such run was told the console was upgraded, that the version line
was set, and that the relay was STILL RUNNING THE OLD VERSION -- a rerun
with nothing changed, a rerun before the wizard ("There is NO wizard to
complete"), and a rollback alike. Only the first prerequisite said it
passed (R6). And a rerun before the wizard made .env mode 600 while the
running console needed group write for the wizard's port range; nothing
restarted the console to give it back, and the wizard swallowed the
error (B6 (b)).

How: each case runs the real setup.sh in a temporary directory with a
PATH of its own -- the few system tools it uses, plus a fake `docker` and
`openssl` that answer as the case says and log every call. A call the
fake does not know fails the case. So the banner, .env's content and
mode, the exit status and the order of the calls are all the script's own.

Cases:
  F1 first install: "ready", the wizard steps, .env 600 with the version
  F2 first install, but the console's volumes say setup is complete (an
     .env deleted, or a new directory): STOP, exit 1, no backup advice
  F3 first install, the console cannot be asked: the first-install text
  E1 rerun before the wizard: the wizard steps, not "NO wizard"; .env's
     660 left alone (b); nothing claimed about a version change
  E1b the same with a relay already running: says it was started early
  E2 a version change with setup done: "Now on B (was A)", only the
     version line changed in .env, the relay on A named with the
     command, the agents paragraph; never "upgraded"
  E3 a rerun with nothing changed: "already", the relay is running B;
     no warning, no agents paragraph, no mode line, no claim of a change
  E4 relay absent / E5 stopped / E6 restarting / E7 the same tag pulled
     again since it started
  E8 the version line added
  E9 .env 644 and setup done: made 600, and the banner says it was 644
  E10 the console cannot be asked: says so, both paths, mode left alone
  R1 R6: Compose and openssl each say they passed; R1b Compose without
     --short falls back to the full line
  N1-N5 the refusals unchanged: no docker, no Compose, no openssl, a
     half-written .env, an unset version
  P1-P8 the console's port, 19443 (K4/K5 of the console-port change,
     ruled 2026-12-06 01:10, K4 as changed 02:58 CST): a tunnel port range
     in .env that covers 19443, goes outside 1024-65535 (443 and 80 are
     below it), or ends before it starts, is refused, exit 1, before any
     pull, .env as it was; a range up to 19442 or from 19444 passes; the
     console's address and the closing note say 19443, and nothing says
     8443
  S1 one REPLACE_ME after the version substitution; S2 bash -n
  X  in every case: no call the fake does not know; setup.sh never
     starts, stops or restarts the relay
  L  the pull pass (0.1.15; setup.sh's part ruled 2026-12-06 14:52 CST),
     each check named L<case>: O1-O5 options (the old --licence FILE and =FILE, --license both ways, a
     relative path read from where it was typed, --help, nothing after
     --license, an unknown option); C1 no curl; D1 the daemon refused;
     I1-I4 this release's images present (nothing sent, with or without
     --license) or missing (a license needed); L1-L2 an unreadable or
     oversized file; A1-A3 a pass: one request as ruled, login and three
     pulls under the run's own config with the user's endpoint, the
     user's own Docker checked after, the password in no argument, no
     file and no output, the folder gone; R1-R6 every refusal with our
     header, "changed nothing" after all but R6; W1-W3 answers without
     it (the ruled fallback); U1 unreachable; G1 login refused; P1 a pull
     failed; Q1 the images not seen afterwards; K1 TERM mid-download
     leaves no folder; every stop before the download leaves .env as it
     was (or absent); M1-M3 the three image names = docker-compose.yml's,
     the two addresses written once, no compose pull, no DOCKER_CONFIG

Run against sparta-deploy 4695594's setup.sh: see the commit message.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "..", "setup.sh")
TEST_VERSION = "9.9.9"
OLD = "0.0.1"
TOOLS = ("bash", "sh", "dirname", "grep", "head", "cut", "sed", "chmod", "cat", "tr",
         "wc", "mktemp", "tail", "mkdir",
         "rm", "seq", "sleep", "stat")

PASSED = FAILED = 0


def check(label, cond, detail=""):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"  PASS  {label}")
    else:
        FAILED += 1
        print(f"  FAIL  {label}" + (f"  -- {detail}" if detail else ""))


FAKE_DOCKER = r'''#!PYTHON
import json, os, re, signal, stat, sys
sc = json.load(open(os.environ["L42_SCENARIO"]))
a = sys.argv[1:]
with open(os.environ["L42_CALLS"], "a") as f:
    f.write(json.dumps(a) + "\n")
REPO = "592461764167.dkr.ecr.us-east-1.amazonaws.com/sparta"
STATE = os.environ["L42_STATE"]
def note(**k):
    with open(os.environ["L42_NOTES"], "a") as f:
        f.write(json.dumps(k) + "\n")
def images():
    return set(json.load(open(STATE)))
cfg = None
if a[:1] == ["--config"]:
    cfg = a[1]; a = a[2:]
    note(cfg=cfg, mode=oct(stat.S_IMODE(os.stat(cfg).st_mode)) if os.path.isdir(cfg) else None,
         docker_host=os.environ.get("DOCKER_HOST"), call=a[0] if a else "")
def out(t, rc=0):
    if t: print(t)
    sys.exit(rc)
def err(t, rc=1):
    print(t, file=sys.stderr); sys.exit(rc)
if a == ["--version"]:
    out("Docker version 29.1.3, build l42")
if a == ["compose", "version", "--short"]:
    if sc.get("compose") is False: err("docker: 'compose' is not a docker command.")
    if sc.get("no_short"): err("unknown flag: --short")
    out("2.40.3")
if a == ["compose", "version"]:
    if sc.get("compose") is False: err("docker: 'compose' is not a docker command.")
    out("Docker Compose version v2.40.3")
if a == ["compose", "--profile", "relay", "pull"]:
    out("", sc.get("pull_rc", 0))
if a == ["compose", "up", "-d", "console", "nginx"]:
    out("")
if cfg is None and a == ["version", "--format", "{{.Server.Version}}"]:
    if sc.get("daemon") == "denied":
        err("permission denied while trying to connect to the docker API at unix:///var/run/docker.sock")
    out("29.1.3")
if cfg is None and a[:2] == ["image", "inspect"] and len(a) == 5:
    names = a[2:]
    m = [re.fullmatch(re.escape(REPO) + ":(nginx|relay|console)-(.+)", n) for n in names]
    if all(m) and [x.group(1) for x in m] == ["nginx", "relay", "console"] and len({x.group(2) for x in m}) == 1:
        missing = [n for n in names if n not in images()]
        if missing: err("Error: No such image: " + missing[0])
        out("[]")
if cfg is None and a == ["context", "inspect", "--format", "{{.Endpoints.docker.Host}}"]:
    out(sc.get("context_host", "unix:///var/run/docker.sock"))
if cfg is not None and a[:4] == ["login", "--username", "AWS", "--password-stdin"] and \
        a[4:] == ["592461764167.dkr.ecr.us-east-1.amazonaws.com"]:
    pw = sys.stdin.read()
    note(login_pw_ok=(pw == sc.get("password")))
    if sc.get("login_fails"):
        err("Error response from daemon: login attempt to https://592461764167.dkr.ecr.us-east-1.amazonaws.com/v2/ failed with status: 400 Bad Request")
    open(os.path.join(cfg, "config.json"), "w").write("{}")
    print("WARNING! Your credentials are stored unencrypted in '" + cfg + "/config.json'.", file=sys.stderr)
    out("Login Succeeded")
if cfg is not None and a[:1] == ["pull"] and len(a) == 2:
    if not os.path.exists(os.path.join(cfg, "config.json")): err("no basic auth credentials")
    n = sorted(images())
    if sc.get("term_on_pull"):
        os.kill(os.getppid(), signal.SIGTERM)
        out("", 1)
    if a[1] == sc.get("pull_fails"):
        err("Error response from daemon: Get \"https://592461764167.dkr.ecr.us-east-1.amazonaws.com/v2/\": dial tcp: i/o timeout")
    if sc.get("pull_lands", True):
        json.dump(sorted(images() | {a[1]}), open(STATE, "w"))
    out("Status: Downloaded newer image for " + a[1])
if a == ["inspect", "--format", "{{.State.Health.Status}}", "sparta-console"]:
    out("healthy")
if a[:2] == ["exec", "sparta-console"] and a[2:4] == ["sh", "-c"] and \
        a[4] == "grep -qx SETUP_COMPLETE=true /var/sparta/env/.env && echo complete || echo not-complete":
    s = sc["setup"]
    if s == "fail": err("Error response from daemon: container is restarting")
    out(s)
if a == ["inspect", "--format", "{{.State.Status}} {{.Image}} {{.Config.Image}}", "sparta-relay"]:
    r = sc.get("relay")
    if r is None: err("Error: No such object: sparta-relay")
    out(" ".join(r))
if a[:3] == ["image", "inspect", "--format"] and a[3] == "{{.Id}}" and len(a) == 5:
    i = sc.get("tag_ids", {}).get(a[4])
    if i is None: err(f"Error: No such image: {a[4]}")
    out(i)
with open(os.environ["L42_CALLS"], "a") as f:
    f.write("UNEXPECTED\n")
err("l42 fake docker: unexpected call " + " ".join(a), 99)
'''

FAKE_CURL = r'''#!PYTHON
import json, os, sys
sc = json.load(open(os.environ["L42_SCENARIO"]))
a = sys.argv[1:]
with open(os.environ["L42_CALLS"], "a") as f:
    f.write(json.dumps(["curl"] + a) + "\n")
if a == ["--version"]:
    print("curl 8.5.0 (x86_64-pc-linux-gnu) libcurl/8.5.0 l42"); sys.exit(0)
c = sc.get("curl", {})
opts, url, i = {}, None, 0
while i < len(a):
    if a[i] in ("--silent", "--show-error"):
        opts[a[i]] = True; i += 1
    elif a[i] in ("--max-time", "--data-binary", "--dump-header", "--write-out"):
        opts[a[i]] = a[i + 1]; i += 2
    elif a[i] == "--header":
        opts.setdefault("--header", []).append(a[i + 1]); i += 2
    elif not a[i].startswith("-") and url is None:
        url = a[i]; i += 1
    else:
        print("l42 fake curl: unexpected argument " + a[i], file=sys.stderr); sys.exit(99)
data = opts.get("--data-binary", "")
body = open(data[1:]).read() if data.startswith("@") and os.path.exists(data[1:]) else None
with open(os.environ["L42_NOTES"], "a") as f:
    f.write(json.dumps({"curl": opts, "url": url, "sent": body, "path": data[1:]}) + "\n")
if c.get("rc"):
    print(c.get("err", "curl: (7) Failed to connect"), file=sys.stderr); sys.exit(c["rc"])
code = c.get("code", 200)
hdr = "HTTP/2 %d\r\ncontent-type: text/plain; charset=utf-8\r\n" % code
answer = c.get("answer", None if "code" in c else "pass")
if answer:
    hdr += "x-sparta-answer: %s\r\n" % answer
open(opts["--dump-header"], "w").write(hdr + "\r\n")
text = c.get("body", sc.get("password", ""))
sys.stdout.write((text + "\n" if text else "") +
                 opts["--write-out"].replace("\\n", "\n").replace("%{http_code}", str(code)))
sys.exit(0)
'''

FAKE_OPENSSL = r'''#!PYTHON
import sys
a = sys.argv[1:]
if a == ["version"]:
    print("OpenSSL 3.5.5 27 Jan 2026 (l42)"); sys.exit(0)
if a == ["rand", "-base64", "32"]:
    print("bDQyLWEtcmFuZG9tLWtleS10aGF0LWlzLTMyLWJ5dGVz"); sys.exit(0)
if a == ["rand", "-hex", "32"]:
    print("6c3432" * 10 + "6c34"); sys.exit(0)
print("l42 fake openssl: unexpected call " + " ".join(a), file=sys.stderr); sys.exit(99)
'''


def prepared(path):
    """The file under test with a real version in it, as release.sh does."""
    s = open(path, encoding="utf-8").read()
    m = re.search(r'^SPARTA_VERSION_DEFAULT="([^"]*)"$', s, re.M)
    assert m, "no SPARTA_VERSION_DEFAULT line"
    if m.group(1) == "REPLACE_ME":
        s = s.replace('SPARTA_VERSION_DEFAULT="REPLACE_ME"', f'SPARTA_VERSION_DEFAULT="{TEST_VERSION}"', 1)
        version = TEST_VERSION
    else:
        version = m.group(1)
    return s, version


SRC, V = prepared(SCRIPT)


def env_text(version=None, extra="", key="bDQyLWV4aXN0aW5nLWtleS10aGF0LWlzLTMyLWJ5dGVzIQ"):
    lines = ["# Sparta host environment", "# Generated by setup.sh"]
    if version is not None:
        lines.append(f"SPARTA_VERSION={version}")
    lines += ["PORT_RANGE_START=15000", "PORT_RANGE_END=15200",
              f"DB_ENCRYPTION_KEY={key}", "CONSOLE_SECRET_KEY=" + "ab" * 32]
    return "\n".join(lines) + "\n" + extra


REPO = "592461764167.dkr.ecr.us-east-1.amazonaws.com/sparta"
PW = "l42-registry-password-" + "Zq9" * 20
LICENSE = "# Sparta license\n{\"serial\": \"SP-L42\"}\nSIGNATURE:bDQyc2ln\n"


def names(version):
    return [f"{REPO}:{n}-{version}" for n in ("nginx", "relay", "console")]


def run(name, scenario, env=None, mode=None, docker=True, openssl=True, src=None,
        args=(), outer=False, license=None, curl=True, env_extra=None):
    d = tempfile.mkdtemp(prefix=f"l42-{name}-")
    try:
        bindir = os.path.join(d, "bin")
        work = os.path.join(d, "install")
        tmp = os.path.join(d, "tmp")
        os.makedirs(bindir)
        os.makedirs(work)
        os.makedirs(tmp)
        scenario = dict(scenario)
        scenario.setdefault("password", PW)
        imgs = scenario.get("images", "present")
        have = names(scenario.get("version", V)) if imgs == "present" else \
            names(V)[:2] if imgs == "partial" else []
        state = os.path.join(d, "images.json")
        json.dump(have, open(state, "w"))
        if license is not None:
            open(os.path.join(d, "lic.sparlic"), "w").write(license)
        notes = os.path.join(d, "notes.log")
        open(notes, "w").close()
        for t in TOOLS:
            p = shutil.which(t)
            assert p, f"{t} not found on this host"
            os.symlink(p, os.path.join(bindir, t))
        for fname, body, want in (("docker", FAKE_DOCKER, docker), ("openssl", FAKE_OPENSSL, openssl),
                                  ("curl", FAKE_CURL, curl)):
            if want:
                p = os.path.join(bindir, fname)
                open(p, "w").write(body.replace("#!PYTHON", "#!" + sys.executable, 1))
                os.chmod(p, 0o755)
        sc = os.path.join(d, "scenario.json")
        json.dump(scenario, open(sc, "w"))
        calls = os.path.join(d, "calls.log")
        open(calls, "w").close()
        script = os.path.join(work, "setup.sh")
        open(script, "w", encoding="utf-8").write(src if src is not None else SRC)
        os.chmod(script, 0o755)
        envp = os.path.join(work, ".env")
        if env is not None:
            open(envp, "w").write(env)
            os.chmod(envp, mode)
        envv = {"PATH": bindir, "L42_SCENARIO": sc, "L42_CALLS": calls, "L42_STATE": state,
                "L42_NOTES": notes, "HOME": d, "LANG": "C.UTF-8", "TMPDIR": tmp}
        envv.update(env_extra or {})
        cmd = ["install/setup.sh" if outer else "./setup.sh"] + list(args)
        r = subprocess.run(cmd, cwd=d if outer else work, capture_output=True, text=True, timeout=120,
                           env=envv)
        res = {
            "dir": d,
            "notes": [json.loads(l) for l in open(notes) if l.strip()],
            "tmp_left": os.listdir(tmp),
            "images": json.load(open(state)),
            "callslog": open(calls).read(),
            "rc": r.returncode,
            "out": r.stdout + r.stderr,
            "env": open(envp).read() if os.path.exists(envp) else None,
            "mode": stat.S_IMODE(os.stat(envp).st_mode) if os.path.exists(envp) else None,
            "calls": [l.rstrip("\n") for l in open(calls)],
        }
        return res
    finally:
        shutil.rmtree(d, ignore_errors=True)


def calls_ok(name, res):
    unexpected = [c for c in res["calls"] if c == "UNEXPECTED"]
    relay_moved = [c for c in res["calls"] if c.startswith("[") and "relay" in json.loads(c)
                   and any(w in json.loads(c) for w in ("up", "restart", "stop", "start", "down"))]
    check(f"{name} X no unknown docker call; the relay never started, stopped or restarted",
          not unexpected and not relay_moved, f"unexpected={len(unexpected)} relay={relay_moved}")


def has(res, *texts):
    return all(t in res["out"] for t in texts)


def hasnt(res, *texts):
    return not any(t in res["out"] for t in texts)


CLAIMS = ("upgraded", "STILL RUNNING THE OLD VERSION", "set the version line")
RELAY_CUR = ["running", "sha256:aaa", f"spartahq/sparta:relay-{V}"]
TAGS_CUR = {f"spartahq/sparta:relay-{V}": "sha256:aaa"}


def main():
    print(f"\nL42 -- setup.sh says only what it checked ({SCRIPT}, version {V})")

    print("\nS -- the file")
    check("S1 exactly one REPLACE_ME once the version is substituted (the .env guard)",
          SRC.count("REPLACE_ME") == 1, f"{SRC.count('REPLACE_ME')}")
    n = subprocess.run(["bash", "-n", SCRIPT], capture_output=True, text=True)
    check("S2 bash -n", n.returncode == 0, n.stderr[:200])

    print("\nF -- first install (no .env)")
    r = run("F1", {"setup": "not-complete", "relay": None})
    check("F1 exit 0, 'ready', the wizard steps, no 'NO wizard'",
          r["rc"] == 0 and has(r, "Sparta Console is ready!", "complete the setup wizard",
                               "docker compose --profile relay up -d relay",
                               "docker compose restart console")
          and hasnt(r, "NO wizard", *CLAIMS), r["out"][-600:])
    check("F1 .env created 600 with this version and generated secrets",
          r["mode"] == 0o600 and f"SPARTA_VERSION={V}\n" in (r["env"] or "")
          and "__DBKEY__" not in (r["env"] or "") and "__SECRETKEY__" not in (r["env"] or ""),
          f"mode={r['mode'] and oct(r['mode'])}")
    check("F1 the backup advice is given", has(r, "BACK UP .env NOW"))
    calls_ok("F1", r)

    r = run("F2", {"setup": "complete", "relay": RELAY_CUR, "tag_ids": TAGS_CUR})
    check("F2 the volumes say set up before: STOP, exit 1",
          r["rc"] == 1 and has(r, "STOP — this console was set up before", "NEW encryption key",
                               "run ./setup.sh again", "docker compose logs console")
          and hasnt(r, "Sparta Console is ready!", "complete the setup wizard"), r["out"][-600:])
    check("F2 no backup advice (it would copy the useless key over the good backup)",
          hasnt(r, "BACK UP .env NOW", "cp ") and has(r, "Do NOT back up this .env"))
    calls_ok("F2", r)

    r = run("F3", {"setup": "fail", "relay": None})
    check("F3 first install, the console cannot be asked: the first-install text",
          r["rc"] == 0 and has(r, "Sparta Console is ready!", "complete the setup wizard")
          and hasnt(r, "STOP", *CLAIMS), r["out"][-400:])
    calls_ok("F3", r)

    print("\nE -- an .env was there")
    r = run("E1", {"setup": "not-complete", "relay": None}, env=env_text(V), mode=0o660)
    check("E1 rerun before the wizard: the wizard steps, not 'NO wizard'",
          r["rc"] == 0 and has(r, "setup not done", "complete the setup wizard",
                               "docker compose --profile relay up -d relay")
          and hasnt(r, "NO wizard", "Sparta Console is ready!", *CLAIMS), r["out"][-600:])
    check("E1 .env's 660 left alone (b) -- the console's group still writes it",
          r["mode"] == 0o660, f"mode={r['mode'] and oct(r['mode'])}")
    check("E1 no version change claimed; no early-relay note",
          has(r, f"The version in .env was already") and hasnt(r, "Now on", "already running: it was started"))
    calls_ok("E1", r)

    r = run("E1b", {"setup": "not-complete", "relay": ["running", "sha256:bbb", f"spartahq/sparta:relay-{V}"],
                    "tag_ids": {f"spartahq/sparta:relay-{V}": "sha256:bbb"}}, env=env_text(V), mode=0o660)
    check("E1b a relay started before the wizard: said, with what to run after it",
          r["rc"] == 0 and has(r, "The relay is already running: it was started before",
                               "recreates it with the ports you choose"), r["out"][-500:])
    calls_ok("E1b", r)

    before = env_text(OLD)
    r = run("E2", {"setup": "complete", "relay": ["running", "sha256:old", f"spartahq/sparta:relay-{OLD}"],
                   "tag_ids": {f"spartahq/sparta:relay-{OLD}": "sha256:old"}}, env=before, mode=0o600)
    check("E2 a version change: 'Now on B (was A)', 'NO wizard', never 'upgraded'",
          r["rc"] == 0 and has(r, "Sparta Console is running", f"Now on {V} (was {OLD})", "NO wizard")
          and hasnt(r, *CLAIMS), r["out"][-800:])
    check("E2 only the version line changed in .env",
          r["env"] == before.replace(f"SPARTA_VERSION={OLD}", f"SPARTA_VERSION={V}"), "")
    check("E2 the relay on the old release named, with the command",
          has(r, f"The relay is still running relay-{OLD}.", "Bring it up on",
              "docker compose --profile relay up -d relay"), r["out"][-600:])
    check("E2 the agents paragraph", has(r, "Agent hosts are not changed by this script", "--upgrade"))
    check("E2 no mode line (already 600)", hasnt(r, "Made .env mode 600"))
    calls_ok("E2", r)

    r = run("E3", {"setup": "complete", "relay": RELAY_CUR, "tag_ids": TAGS_CUR}, env=env_text(V), mode=0o600)
    check("E3 nothing changed: 'already', the relay running B",
          r["rc"] == 0 and has(r, f"On {V}. The version in .env was already",
                               f"✓ The relay is running {V}.", "If you extracted a new release before this run",
                               "is still the old setup.sh", "Check the extraction actually happened")
          and hasnt(r, *CLAIMS), r["out"][-800:])
    check("E3 no warning, no agents paragraph, no mode line, no 'Now on'",
          hasnt(r, "⚠  The relay", "Agent hosts are not changed", "Made .env mode", "Now on"),
          r["out"][-800:])
    check("E3 .env byte for byte, 600", r["env"] == env_text(V) and r["mode"] == 0o600)
    calls_ok("E3", r)

    for name, relay, want in (
            ("E4", None, "The relay is not running. Start it:"),
            ("E5", ["exited", "sha256:aaa", f"spartahq/sparta:relay-{V}"], "The relay is not running. Start it:"),
            ("E6", ["restarting", "sha256:aaa", f"spartahq/sparta:relay-{V}"], "restarting over and over"),
            ("E7", ["running", "sha256:old", f"spartahq/sparta:relay-{V}"],
             f"The relay is still running an earlier pull of relay-{V}.")):
        r = run(name, {"setup": "complete", "relay": relay, "tag_ids": TAGS_CUR}, env=env_text(V), mode=0o600)
        check(f"{name} relay {relay[0] if relay else 'absent'}{' (tag pulled again)' if name == 'E7' else ''}: says so",
              r["rc"] == 0 and has(r, want) and hasnt(r, "✓ The relay is running", *CLAIMS), r["out"][-500:])
        calls_ok(name, r)

    r = run("E8", {"setup": "complete", "relay": RELAY_CUR, "tag_ids": TAGS_CUR}, env=env_text(None), mode=0o600)
    check("E8 the version line added: said, in .env, the agents paragraph",
          r["rc"] == 0 and has(r, f"Now on {V}: this run added the version line",
                               "Agent hosts are not changed by this script")
          and f"SPARTA_VERSION={V}\n" in (r["env"] or ""), r["out"][-600:])
    calls_ok("E8", r)

    r = run("E9", {"setup": "complete", "relay": RELAY_CUR, "tag_ids": TAGS_CUR}, env=env_text(V), mode=0o644)
    check("E9 .env 644 and setup done: made 600, and the banner says it was 644",
          r["mode"] == 0o600 and has(r, "Made .env mode 600 (owner only); it was 644."),
          f"mode={r['mode'] and oct(r['mode'])} {r['out'][-400:]}")
    calls_ok("E9", r)

    r = run("E10", {"setup": "fail", "relay": None}, env=env_text(V), mode=0o660)
    check("E10 the console cannot be asked: said; both paths given; mode left alone",
          r["rc"] == 0 and has(r, "Could not ask the console whether its setup",
                               "If you have NOT completed the setup wizard", "If you HAVE completed it",
                               "The relay is not running")
          and hasnt(r, "NO wizard to complete", *CLAIMS) and r["mode"] == 0o660,
          f"mode={r['mode'] and oct(r['mode'])} {r['out'][-500:]}")
    calls_ok("E10", r)

    print("\nR -- every prerequisite says it passed (R6)")
    r = run("R1", {"setup": "not-complete", "relay": None})
    check("R1 Docker, Compose, openssl, curl and the daemon each say so",
          has(r, "✓ Docker detected: Docker version 29.1.3", "✓ Docker Compose detected: 2.40.3",
              "✓ openssl detected: OpenSSL 3.5.5", "✓ curl detected: curl 8.5.0",
              "✓ Docker daemon reachable: 29.1.3"), r["out"][:700])
    r = run("R1b", {"setup": "not-complete", "relay": None, "no_short": True})
    check("R1b Compose without --short: the full line",
          r["rc"] == 0 and has(r, "✓ Docker Compose detected: Docker Compose version v2.40.3"), r["out"][:500])

    print("\nN -- the refusals are unchanged")
    r = run("N1", {"setup": "not-complete"}, docker=False)
    check("N1 no docker: refused, exit 1", r["rc"] == 1 and has(r, "ERROR: Docker is not installed."), r["out"][-300:])
    r = run("N2", {"setup": "not-complete", "compose": False})
    check("N2 no Compose v2: refused, exit 1",
          r["rc"] == 1 and has(r, "ERROR: Docker Compose v2 is not installed."), r["out"][-300:])
    r = run("N3", {"setup": "not-complete"}, openssl=False)
    check("N3 no openssl: refused, exit 1", r["rc"] == 1 and has(r, "ERROR: openssl is not installed."),
          r["out"][-300:])
    r = run("N4", {"setup": "complete"}, env=env_text(V, key=""), mode=0o600)
    check("N4 a half-written .env: refused, exit 1, before any pull",
          r["rc"] == 1 and has(r, "ERROR: .env exists but is incomplete.")
          and not any("pull" in c for c in r["calls"]), r["out"][-300:])
    unset = SRC.replace(f'SPARTA_VERSION_DEFAULT="{V}"', 'SPARTA_VERSION_DEFAULT="REPLACE_ME"', 1)
    r = run("N5", {"setup": "not-complete", "version": "REPLACE_ME"}, src=unset)
    check("N5 an unset version: refused, exit 1, before any pull",
          r["rc"] == 1 and has(r, "SPARTA_VERSION is not set to a real release tag")
          and not any("pull" in c for c in r["calls"]), r["out"][-300:])

    print("\nP -- the console's port, and the tunnel port range around it")

    def ranged(start, end):
        return env_text(V).replace("PORT_RANGE_START=15000\nPORT_RANGE_END=15200\n",
                                   f"PORT_RANGE_START={start}\nPORT_RANGE_END={end}\n")
    after = "Change PORT_RANGE_START and PORT_RANGE_END in .env"
    for name, (a, b), said in (
            ("P1", (19000, 20000), "ERROR: The tunnel port range 19000–20000 includes port 19443, "
                                   "the console's own port. Choose a range that leaves it out."),
            ("P2", (400, 500), "ERROR: The tunnel port range 400–500 goes outside 1024–65535, "
                               "the ports a tunnel can use."),
            ("P7", (1023, 2000), "ERROR: The tunnel port range 1023–2000 goes outside 1024–65535, "
                                 "the ports a tunnel can use."),
            ("P8", (65000, 65536), "ERROR: The tunnel port range 65000–65536 goes outside 1024–65535, "
                                   "the ports a tunnel can use."),
            ("P3", (15200, 15000), "ERROR: The tunnel port range 15200–15000 ends before it starts: "
                                   "the first port must be no higher than the last.")):
        env = ranged(a, b)
        r = run(name, {"setup": "complete", "relay": RELAY_CUR, "tag_ids": TAGS_CUR}, env=env, mode=0o600)
        check(f"{name} the range {a}–{b}: refused, exit 1, before any pull, .env as it was",
              r["rc"] == 1 and has(r, said, after) and r["env"] == env
              and not any("pull" in c for c in r["calls"]), r["out"][-400:])
    for name, (a, b) in (("P4", (19000, 19442)), ("P5", (19444, 19600))):
        r = run(name, {"setup": "complete", "relay": RELAY_CUR, "tag_ids": TAGS_CUR}, env=ranged(a, b), mode=0o600)
        check(f"{name} the range {a}–{b}, next to 19443: passes", r["rc"] == 0 and hasnt(r, "ERROR:"),
              r["out"][-400:])
    r = run("P6", {"setup": "not-complete", "relay": None})
    check("P6 the console's address and the closing note say 19443, and nothing says 8443",
          r["rc"] == 0 and has(r, "→ https://<your-server-address>:19443",
                               "NOTE: Port 19443 is the admin console — never open it")
          and "8443" not in r["out"], r["out"][-400:])

    pull_pass()

    print(f"\nL42: {PASSED} passed, {FAILED} failed")
    return FAILED


# ── L: the pull pass ──────────────────────────────────────
CHANGED_NOTHING = "This run has changed nothing."
R = {
    "R1": (400, "This is not a Sparta license file. Use the .sparlic file from your license email, unchanged."),
    "R2": (403, "We do not recognise this license. Use the .sparlic file from your license email, unchanged, "
                "or write to hello@sparta.systems."),
    "R3": (403, "This license has been revoked. Write to hello@sparta.systems."),
    "R4": (403, "This license stopped on 4 January 2027, so it no longer downloads Sparta. If you have a newer "
                "license, run this again with that file; otherwise see https://sparta.systems or write to "
                "hello@sparta.systems."),
    "R5": (429, "Too many download requests today (UTC). Try again after 00:00 UTC, or write to hello@sparta.systems."),
    "R6": (500, "Something went wrong on our side, and nothing was changed. Try again in a few minutes, or write "
                "to hello@sparta.systems."),
}
FALLBACK = ("ERROR: The download service did not answer as expected (HTTP {}). Nothing was changed. "
            "Try again in a few minutes, or write to hello@sparta.systems.")
NEW = {"setup": "not-complete", "relay": None}


def run_l(name, scenario, args=("--license", "LIC"), license=LICENSE, **k):
    """run() with "LIC" in args replaced by the license's absolute path."""
    # The license lives at <run dir>/lic.sparlic; run() makes the run dir,
    # so the path is given relative to the install directory (../lic.sparlic)
    # unless the case says otherwise.
    args = ["../lic.sparlic" if x == "LIC" else x for x in args]
    return run(name, scenario, args=args, license=license, **k)


def unchanged(res, env):
    return res["env"] == env


def no_curl(res):
    return not any(n.get("curl") is not None for n in res["notes"]) and '"curl", "--silent"' not in res["callslog"]


def no_login(res):
    return not any(n.get("call") == "login" for n in res["notes"])


def lcheck(label, cond, detail=""):
    """The L section's checks, named L<case> so none shares a name with an earlier one."""
    check("L" + label, cond, detail)


def pull_pass():
    print("\nL -- the pull pass: options, the license, the download")
    w7 = f"ERROR: this run must download Sparta {V}'s images, and that needs your license."
    # The prerequisites end with one blank line; these refusals follow it
    # with none of their own (follow-up F2 and review item 4, ruled 2026-12-07 22:29).
    after = "✓ Docker daemon reachable: 29.1.3\n\nERROR: "

    # Options
    for nm, args in (("O1", ["--licence", "LIC"]), ("O1b", ["--licence=LIC"]),
                     ("O1c", ["--license", "LIC"]), ("O1d", ["--license=LIC"])):
        a = [x.replace("LIC", "../lic.sparlic") for x in args]
        r = run(nm, dict(NEW, images="missing"), args=a, license=LICENSE)
        sent = [n for n in r["notes"] if n.get("curl") is not None]
        lcheck(f"{nm} {' '.join(args)}: accepted, the file sent, exit 0",
              r["rc"] == 0 and len(sent) == 1 and sent[0]["sent"] == LICENSE, r["out"][-400:])
    r = run("O2", dict(NEW, images="missing"), args=["--license", "lic.sparlic"], license=LICENSE, outer=True)
    sent = [n for n in r["notes"] if n.get("curl") is not None]
    lcheck("O2 a relative path is read from where it was typed (before the cd), made absolute",
          r["rc"] == 0 and len(sent) == 1 and sent[0]["path"] == os.path.join(r["dir"], "lic.sparlic")
          and sent[0]["sent"] == LICENSE, f"{sent} {r['out'][-300:]}")
    r = run("O3", NEW, args=["--help"])
    lcheck("O3 --help: the usage line, exit 0, nothing created",
          r["rc"] == 0 and r["out"].strip() == "Usage: ./setup.sh [--license /path/to/your-license.sparlic]"
          and r["env"] is None, r["out"][-300:])
    for nm, args in (("O4", ["--licence"]), ("O4b", ["--licence="]), ("O4c", ["--license", ""])):
        r = run(nm, NEW, args=args)
        lcheck(f"O4 {' '.join(args) or repr(args)}: W2, exit 1, nothing created",
              r["rc"] == 1 and has(r, "ERROR: --license needs the path of your license file.",
                                   "Usage: ./setup.sh [--license /path/to/your-license.sparlic]")
              and r["env"] is None and not r["calls"], r["out"][-300:])
    r = run("O5", NEW, args=["--licnce", "x"])
    lcheck("O5 an unknown option: W1 with it named, exit 1, nothing created, no docker call",
          r["rc"] == 1 and has(r, "ERROR: unknown option: --licnce",
                               "Usage: ./setup.sh [--license /path/to/your-license.sparlic]")
          and r["env"] is None and not r["calls"], r["out"][-300:])

    # Prerequisites
    r = run("C1", dict(NEW, images="missing"), curl=False, args=["--license", "../lic.sparlic"], license=LICENSE)
    lcheck("C1 no curl: W3, exit 1, nothing created",
          r["rc"] == 1 and has(r, "ERROR: curl is not installed.",
                               "It is needed to download Sparta's images with your license.",
                               "On Ubuntu/Debian:  sudo apt install curl", "On RHEL/Rocky:     sudo dnf install curl")
          and r["env"] is None, r["out"][-300:])
    r = run_l("D1", dict(NEW, images="missing", daemon="denied"))
    lcheck("D1 the daemon refuses: W19 with Docker's line, exit 1, nothing created, no request",
          r["rc"] == 1 and has(r, "ERROR: cannot reach the Docker daemon.",
                               "  Docker said: permission denied while trying to connect to the docker API",
                               'If it says "permission denied", add your user to the docker group',
                               "(sudo usermod -aG docker $USER), log out and in again, and run this",
                               "again. This run has changed nothing.")
          and hasnt(r, "needs your license") and r["env"] is None and no_curl(r), r["out"][-400:])

    # This release's images
    r = run("I1", NEW)
    lcheck("I1 images present, no --license: W5, no request, exit 0",
          r["rc"] == 0 and has(r, f"✓ Sparta {V} images are already on this host — nothing to download\n")
          and no_curl(r) and no_login(r), r["out"][-300:])
    r = run("I2", NEW, args=["--license", "/nonexistent/x.sparlic"])
    lcheck("I2 images present with --license: W6 (one line), the file not even read, exit 0",
          r["rc"] == 0 and has(r, f"✓ Sparta {V} images are already on this host — nothing to download, "
                                  "so --license was not used") and no_curl(r), r["out"][-300:])
    for nm, imgs, env in (("I3", "missing", None), ("I3b", "missing", env_text(OLD)), ("I4", "partial", env_text(OLD))):
        r = run(nm, dict(NEW, images=imgs), env=env, mode=0o600 if env else None)
        lcheck(f"{nm} images {imgs}{', an earlier .env' if env else ''}, no --license: W7 after one blank line, exit 1, "
              f"{'.env as it was' if env else 'no .env'}, no request",
              r["rc"] == 1 and has(r, after + w7[len("ERROR: "):], "Run it again with the .sparlic file from your license email:",
                                   "./setup.sh --license /path/to/your-license.sparlic",
                                   "No license yet? Request a 30-day trial at https://sparta.systems/trial.",
                                   CHANGED_NOTHING)
              and r["env"] == env and no_curl(r), r["out"][-400:])

    # The file
    r = run("L1", dict(NEW, images="missing"), args=["--license", "/nonexistent/x.sparlic"])
    lcheck("L1 an unreadable file: W8 naming it after one blank line, exit 1, no .env, no request",
          r["rc"] == 1 and has(r, after + "cannot read the license file /nonexistent/x.sparlic.", CHANGED_NOTHING)
          and r["env"] is None and no_curl(r), r["out"][-300:])
    r = run_l("L2", dict(NEW, images="missing"), license="x" * 8193)
    lcheck("L2 a file over 8 KiB: R1's words after one blank line, exit 1, no .env, no request",
          r["rc"] == 1 and has(r, after + R["R1"][1], CHANGED_NOTHING) and r["env"] is None
          and no_curl(r), r["out"][-300:])
    r = run_l("L2b", dict(NEW, images="missing"), license="x" * 8192)
    lcheck("L2b exactly 8 KiB is sent", r["rc"] == 0 and not no_curl(r), r["out"][-300:])

    # A pass
    r = run_l("A1", dict(NEW, images="missing", context_host="unix:///run/user/1000/docker.sock"))
    sent = [n for n in r["notes"] if n.get("curl") is not None]
    cfgs = [n for n in r["notes"] if "cfg" in n]
    o = sent[0]["curl"] if sent else {}
    lcheck("A1 exit 0, 'ready', W10, W11, W15, 'Images downloaded'",
          r["rc"] == 0 and has(r, "Checking your license with Sparta's download service...",
                               "✓ License accepted for download", f"Downloading Sparta {V} images...",
                               "✓ Images downloaded", "Sparta Console is ready!"), r["out"][-500:])
    lcheck("A1 one request, as ruled: POST of the file to the fixed address, the two headers, 30 s, no -L",
          len(sent) == 1 and sent[0]["url"] == "https://pull.sparta.systems/v1/pass"
          and sent[0]["sent"] == LICENSE and o.get("--max-time") == "30"
          and sorted(o.get("--header", [])) == ["Content-Type: text/plain", f"X-Sparta-Version: {V}"]
          and o.get("--write-out") == "\\n%{http_code}" and o.get("--silent") and o.get("--show-error"),
          f"{sent}")
    lcheck("A1 login, then the three images by name, all under one run-owned config (700), with the "
          "user's context endpoint as DOCKER_HOST",
          [n["call"] for n in cfgs] == ["login", "pull", "pull", "pull"]
          and len({n["cfg"] for n in cfgs}) == 1 and all(n["mode"] == "0o700" for n in cfgs)
          and all(n["docker_host"] == "unix:///run/user/1000/docker.sock" for n in cfgs)
          and [json.loads(c)[-1] for c in r["calls"] if c.startswith('["--config"') and '"pull"' in c] == names(V)
          and any(n.get("login_pw_ok") for n in r["notes"]), f"{cfgs}")
    lcheck("A1 the password in no argument, no output, and the run's folder gone afterwards",
          PW not in r["callslog"] and PW not in r["out"] and r["tmp_left"] == []
          and all(n["cfg"].startswith(os.path.join(r["dir"], "tmp") + os.sep) for n in cfgs),
          f"tmp_left={r['tmp_left']}")
    lcheck("A1 afterwards the user's own Docker sees the three (no --config), no compose pull",
          r["calls"].count(json.dumps(["image", "inspect"] + names(V))) == 2
          and not any('"compose", "--profile", "relay", "pull"' in c for c in r["calls"]), "")
    lcheck("A1 .env created 600", r["mode"] == 0o600 and f"SPARTA_VERSION={V}\n" in (r["env"] or ""))
    calls_ok("LA1", r)
    r = run_l("A2", dict(NEW, images="missing"), env_extra={"DOCKER_HOST": "unix:///srv/docker.sock"})
    cfgs = [n for n in r["notes"] if "cfg" in n]
    lcheck("A2 DOCKER_HOST already set: kept, the context not asked",
          r["rc"] == 0 and cfgs and all(n["docker_host"] == "unix:///srv/docker.sock" for n in cfgs)
          and not any('"context"' in c for c in r["calls"]), f"{cfgs}")
    r = run_l("A3", dict(NEW, images="partial"), env=env_text(OLD), mode=0o600)
    lcheck("A3 an upgrade with one image missing: all three downloaded, the version updated",
          r["rc"] == 0 and sum(1 for c in r["calls"] if c.startswith('["--config"') and '"pull"' in c) == 3
          and has(r, f"Now on {V} (was {OLD})"), r["out"][-400:])

    # Refusals with our header
    for nm, (code, text) in R.items():
        r = run_l(nm, dict(NEW, images="missing", curl={"code": code, "answer": "refused", "body": text}),
                  env=env_text(OLD), mode=0o600)
        tail = r["out"].rstrip().splitlines()[-1] if r["out"].strip() else ""
        if nm == "R6":
            ok = has(r, "ERROR: " + text) and hasnt(r, CHANGED_NOTHING)
        else:
            ok = has(r, "ERROR: " + text + "\n\n  " + CHANGED_NOTHING)
        lcheck(f"{nm} {code} refused: printed as it is{'' if nm == 'R6' else ', then changed nothing'}; "
              ".env as it was; no login",
              r["rc"] == 1 and ok and unchanged(r, env_text(OLD)) and no_login(r) and r["tmp_left"] == [],
              r["out"][-400:])
    r = run_l("R7", dict(NEW, images="missing", curl={"code": 403, "answer": "refused",
                                                      "body": "first line only\nsecond line"}))
    lcheck("R7 only the first line of an answer is printed (D8)",
          r["rc"] == 1 and has(r, "ERROR: first line only") and hasnt(r, "second line"), r["out"][-300:])

    # Answers without our header
    for nm, code, body in (("W1", 429, '{"message":"Too Many Requests"}'),
                           ("W2", 503, '{"message":"Service Unavailable"}'),
                           ("W3", 200, "a page that is not ours")):
        r = run_l(nm, dict(NEW, images="missing", curl={"code": code, "body": body}))
        lcheck(f"{nm} HTTP {code} without our header: the ruled fallback, exit 1, no .env, no login",
              r["rc"] == 1 and has(r, FALLBACK.format(code)) and hasnt(r, body) and r["env"] is None
              and no_login(r), r["out"][-300:])
    r = run_l("W4", dict(NEW, images="missing", curl={"code": 200, "answer": "pass", "body": ""}))
    lcheck("W4 a 'pass' with no password: the fallback", r["rc"] == 1 and has(r, FALLBACK.format(200)),
          r["out"][-300:])

    # Unreachable
    r = run_l("U1", dict(NEW, images="missing",
                         curl={"rc": 6, "err": "curl: (6) Could not resolve host: pull.sparta.systems"}))
    lcheck("U1 curl fails: W14 with curl's line, exit 1, no .env",
          r["rc"] == 1 and has(r, "ERROR: could not reach Sparta's download service at https://pull.sparta.systems.",
                               "  curl: (6) Could not resolve host: pull.sparta.systems",
                               "Check this host's outbound HTTPS access. Behind a proxy, set",
                               "HTTPS_PROXY and run this again. This run has changed nothing.")
          and r["env"] is None and r["tmp_left"] == [], r["out"][-400:])

    # After the answer
    r = run_l("G1", dict(NEW, images="missing", login_fails=True))
    lcheck("G1 login refused: W16 with Docker's error line, exit 1, no pull, folder gone, no password shown",
          r["rc"] == 1 and has(r, "ERROR: could not log in to Sparta's registry with this run's download pass.",
                               "  Docker said: Error response from daemon: login attempt",
                               "Run this again in a few minutes. If it happens again, write to")
          and not any('"pull"' in c for c in r["calls"]) and r["tmp_left"] == [] and PW not in r["out"],
          r["out"][-400:])
    r = run_l("P1", dict(NEW, images="missing", pull_fails=names(V)[1]))
    lcheck("P1 a pull fails: W17, exit 1, folder gone",
          r["rc"] == 1 and has(r, "ERROR: could not download the Sparta images.",
                               "(592461764167.dkr.ecr.us-east-1.amazonaws.com) or Amazon S3 in\n"
                               "    us-east-1, where the registry keeps image layers\n"
                               "    (prod-us-east-1-starport-layer-bucket.s3.us-east-1.amazonaws.com),\n"
                               "    on port 443\n",
                               "HTTPS_PROXY (https://docs.docker.com/engine/daemon/proxy/)",
                               "Run this again with the same --license file; running it twice is safe.")
          and hasnt(r, CHANGED_NOTHING, "not logged in", "docker login") and r["tmp_left"] == [],
          r["out"][-500:])
    r = run_l("Q1", dict(NEW, images="missing", pull_lands=False))
    lcheck("Q1 downloaded but not seen by the user's Docker: W20, exit 1",
          r["rc"] == 1 and has(r, "ERROR: the images were downloaded, but this host's Docker does not see them.",
                               "Write to hello@sparta.systems with this output.")
          and hasnt(r, "✓ Images downloaded") and r["tmp_left"] == [], r["out"][-300:])
    r = run_l("K1", dict(NEW, images="missing", term_on_pull=True))
    lcheck("K1 TERM during the download: exit 143, the run's folder gone",
          r["rc"] == 143 and r["tmp_left"] == [], f"rc={r['rc']} tmp_left={r['tmp_left']}")

    # The files
    compose = os.path.join(os.path.dirname(SCRIPT), "docker-compose.yml")
    ctext = open(compose, encoding="utf-8").read() if os.path.exists(compose) else ""
    lines = re.findall(r"^    image: (\S+)$", ctext, re.M)
    lcheck("M1 setup.sh's three image names = docker-compose.yml's three image: lines",
          [l.replace("${SPARTA_VERSION:-REPLACE_ME}", V) for l in lines] == names(V), f"{lines}")
    lcheck("M2 the registry and the pull address written once each, fixed (no override knob)",
          SRC.count("592461764167.dkr.ecr.us-east-1.amazonaws.com") == 1
          and SRC.count('IMAGE_REPO="592461764167.dkr.ecr.us-east-1.amazonaws.com/sparta"') == 1
          and SRC.count('PULL_URL="https://pull.sparta.systems/v1/pass"') == 1
          and SRC.count("pull.sparta.systems") == 1
          and not re.search(r"SPARTA_IMAGES|SPARTA_PULL_URL|\$\{IMAGE_REPO:-|\$\{PULL_URL:-", SRC), "")
    code = "\n".join(l for l in SRC.splitlines() if not l.lstrip().startswith("#"))
    lcheck("M3 in the code (comments aside): no compose pull, no DOCKER_CONFIG=, no -L / --location",
          "compose --profile relay pull" not in code and "DOCKER_CONFIG" not in code
          and not re.search(r"\s(-L|--location)\b", code), "")
    # The README beside setup.sh: in the repository, and in release.sh's
    # package, which copies it there before running this suite.
    readme_p = os.path.join(os.path.dirname(SCRIPT), "README.md")
    readme = open(readme_p, encoding="utf-8").read() if os.path.exists(readme_p) else ""
    host = "prod-us-east-1-starport-layer-bucket.s3.us-east-1.amazonaws.com"
    bare = re.compile(r"prod-us-east-1-starport-layer-bucket(?!\.s3\.us-east-1\.amazonaws\.com)")
    lcheck("M4 the layer host in full, once in setup.sh and once in the README beside it; the bucket name never alone",
          bool(readme) and SRC.count(host) == 1 and readme.count(host) == 1
          and not bare.search(SRC) and not bare.search(readme),
          f"README {'found' if readme else 'MISSING at ' + readme_p}; setup.sh {SRC.count(host)}, README {readme.count(host)}")
    fw = re.search(r"^## Firewall\n(.*?)^## ", readme, re.M | re.S)
    lcheck("M5 the README's Firewall section points to the outbound addresses under Requirements",
          bool(fw) and "The server also needs outbound HTTPS to download Sparta's images; the three addresses are under "
          "*Requirements*." in " ".join(fw.group(1).split()), "")


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
