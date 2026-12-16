# Sparta — Self-Hosted Secure Database Tunnel

Sparta lets an application reach a database that lives somewhere it
cannot normally get to — behind a firewall, on a private network, in
another cloud — without opening that database to the internet and
without a VPN.

This package installs the **relay side**: the console you administer it
from, the relay itself, and the TLS front end. Agents are installed
separately, on the networks where your databases and applications live —
see *Agents* below.

---

## What is in this package

| File | Purpose |
|---|---|
| `setup.sh` | Installer. Generates secrets, downloads the images with your license, starts the console. |
| `docker-compose.yml` | Service definitions. Images pinned via `SPARTA_VERSION`. |
| `README.md` | This file. |

Nothing else is needed. There is no source tree to build.

---

## Requirements

- A Linux host with **Docker** and the **Docker Compose v2 plugin**,
  at least **2 vCPUs, 2 GiB of memory and 10 GB of free disk**.
  Tested: **Ubuntu 26.04 LTS** on x86_64.
  - `apt install docker.io` does **not** include Compose v2. On
    Ubuntu/Debian you also need `apt install docker-compose-v2`.
- **openssl** and **curl** (present on most server distributions)
- A **license** — a file ending in `.sparlic`. Sparta runs only with one:
  without it no tunnel is served and none can be created. It is also
  what downloads Sparta's images. A 30-day trial license can be
  requested at https://sparta.systems/trial.
- Inbound network access to the host on ports **443** and **19443**
  (see *Firewall* below)
- Outbound HTTPS (port 443) from the host to `pull.sparta.systems`, to
  Sparta's registry `592461764167.dkr.ecr.us-east-1.amazonaws.com`,
  and to Amazon S3 in us-east-1, where the registry keeps image layers
  (`prod-us-east-1-starport-layer-bucket.s3.us-east-1.amazonaws.com`).
  Behind a proxy: the installer's own request uses `HTTPS_PROXY`;
  Docker's downloads use
  [Docker's proxy settings](https://docs.docker.com/engine/daemon/proxy/).

Every byte of every tunnel passes through this host, so its network
bounds all your tunnels together. Burstable cloud instances fall to
their baseline bandwidth when their credits run out (an AWS
t3.small carried about 85 MB/s on credits, and its baseline is about
16 MB/s); use a fixed-bandwidth instance for sustained traffic. The
relay keeps itself within half of the host's memory.

The installer checks Docker, Compose v2, openssl and curl, and that it
can reach Docker. When it must download images, it checks your license
with Sparta's download service before it changes anything. It cannot
check your firewall.

---

## Quick install

Follow these steps in order. Each one says what to do and how to tell
it worked. Everything after them is reference.

### 1. Before you start

Have these ready. The installer cannot check most of them for you.

- **A host that meets the *Requirements* above**, with Docker and the
  Compose v2 plugin installed.
- **A user that can run Docker.** `setup.sh` runs without `sudo`, so your
  user must be in the `docker` group:

  ```bash
  sudo usermod -aG docker "$USER"   # then log out and back in
  docker version                    # shows a Server section when it works
  ```

  Membership of the `docker` group is as powerful as root on this host;
  give it only to the people who administer Sparta.
- **Your license file** (`.sparlic`), copied to the host, for example
  with `scp`.
- **Your firewall rules.** Inbound **443** from the networks your agents
  connect out from, and inbound **19443** from your own address only (or
  use the SSH tunnel under *Firewall*). On a cloud server this is its
  security group. Without 19443 open to you, the console's address will
  simply time out in step 5.
- **For domain mode (recommended):** a DNS name that already points at
  this host, and its TLS certificate as two PEM files — the certificate
  with its chain (for example `fullchain.pem`) and the private key (for
  example `privkey.pem`). The wizard asks you to choose both files. For
  an evaluation you can use IP mode instead, with no certificate; see
  step 5.

### 2. Download Sparta and check the download

Choose a permanent location. **This directory is your install root, not
a temporary download** — see *Back up your `.env`* below.

```bash
curl -fsSLO https://<download-url>/sparta-<version>.tar.gz
curl -fsSLO https://<download-url>/sparta-<version>.tar.gz.sha256
sha256sum -c sparta-<version>.tar.gz.sha256
sudo mkdir -p /opt/sparta
sudo tar xzf sparta-<version>.tar.gz -C /opt/sparta
sudo chown -R "$(id -un):$(id -gn)" /opt/sparta
cd /opt/sparta
```

`sha256sum -c` must print `OK`. If it does not, do not unpack the file;
download it again.

### 3. Run the installer

```bash
./setup.sh --license /path/to/your-license.sparlic
```

`setup.sh` will:

1. Check Docker, Compose v2, openssl and curl
2. If this release's images are not on the host yet, check your license
   with Sparta's download service
3. Generate this install's encryption keys into `.env`
4. Download the Sparta images, if they are not on the host yet
5. Start the console and wait until it is genuinely healthy

It prints the console URL when it finishes. If it stops, it says why,
and a run that stops before step 3 has changed nothing.

Your license file is sent to `pull.sparta.systems` and nowhere else. It
is not copied, kept or activated — you activate it in the console
(below). The answer is a registry login that can only download Sparta's
images and lasts 12 hours; `setup.sh` uses it for this download only
and removes it from the host when it finishes. Each request is logged
with the license's serial, the time, the requesting address, the Sparta
version asked for and the answer, and the log is kept for about 90 days.

### 4. Back up your `.env` — now

`.env` in `/opt/sparta` holds the key that decrypts every credential
Sparta issues to your agents. Copy it somewhere other than this server
before you go on:

```bash
cp /opt/sparta/.env ~/sparta-env-backup      # then move it OFF this server
```

Why this matters, and what else to keep: *Back up your `.env`*, below.

### 5. Complete the setup wizard

Open the URL it printed — `https://<your-server>:19443`.

Your browser will warn about the certificate. That is expected: the TLS
front end serves a temporary self-signed certificate until the wizard
installs the real one. Accept it and continue.

The wizard asks for your deployment mode (domain name or IP address),
your TLS certificate, the port range for tunnels, and an admin
username and password.

> **Domain mode is strongly preferred.** With a real certificate,
> agents verify the relay's TLS identity. In IP mode a self-signed
> certificate is generated for you and agents cannot verify it — usable
> for evaluation, not recommended for production. An install that
> starts in IP mode can move to domain mode later, under
> **Settings → Deployment mode**, without reinstalling.

### 6. Activate your license

Sign in, open **Settings**, and in the license card choose **Activate
License Key**. Choose your `.sparlic` file and click **Activate
License**.

Until a license is active, a notice above every page says so, and
nothing can be created. Once it is active, the same place shows the
license's last day whenever there is something to act on. A trial covers
one tunnel for 30 days. A paid license runs to the end of its paid
period and then for a 14-day grace period. When a license ends without a
new one activated, **every tunnel stops** — nothing is deleted, and
everything comes back when a valid license is activated, with no Apply
Config and nothing to do on any agent's host. The console manual
(**Documentation → Licensing**) has the details.

### 7. Start the relay

The relay is **not** started by `setup.sh`, and nothing starts it for
you. From `/opt/sparta`:

```bash
docker compose --profile relay up -d relay
docker compose restart console
```

The restart closes `.env` again: until the wizard has run, the console
needs to write to it, and from its next start it no longer can (see
*Back up your `.env`*, below).

The `--profile relay` flag is required. Without it the relay is
silently skipped and no agent can connect.

This is deliberate. The relay publishes the tunnel port range you chose
in the wizard, and a published port range cannot be changed on a
running container. Starting it before the wizard would publish the
wrong range.

Within a minute, `docker compose ps` should list the relay, the console
and nginx, each `Up` and `healthy`.

Later, from the install directory (`/opt/sparta`), the relay is run
with the same commands the console's Settings page shows:

```bash
docker compose --profile relay up -d relay   # start it
docker compose stop relay                    # stop it
docker compose restart relay                 # restart it
docker compose logs relay -f                 # follow its log
```

A changed tunnel port range needs every container made again, because a
published range cannot change on a running one:

```bash
docker compose --profile relay down && docker compose --profile relay up -d
```

### 8. Your first tunnel

In the console, open **Documentation → A. Direct connection** (under
*02 · Implementation*). It walks through the first tunnel end to end:
create the tunnel, add a data source, install its Data Agent from the
tunnel's panel, see it come online, and point your application at the
relay. *Agents*, below, says what an agent host needs.

### Optional: set a support address

The console's manual can show an address of your own as the one to
write to for help with the product. It ships empty, and shows nothing
at all until you set one. The license notices do not use it: they
always name hello@sparta.systems. To set it, add this to `.env` in
your install directory:

    SPARTA_SUPPORT_EMAIL=support@yourcompany.example

Then restart the console:

    docker compose up -d console

Changing it later needs only that edit and a restart, never a
reinstall.

---

## Firewall

| Port | Open to | Why |
|---|---|---|
| **443** | The addresses your agents connect out from. `0.0.0.0/0` only if those addresses are unknown or change. | The one path agents use to reach the relay. |
| **19443** | **Your admin IP only, or not at all (SSH tunnel, below) — never `0.0.0.0/0`.** | The admin console. |
| Your tunnel range | Whatever connects to your databases through Sparta. | Chosen in the wizard; defaults to 15000–15200. |

Agents dial *out* to the relay, so 443 only needs to accept connections
from the networks your agents run on. Many sites egress through a small,
fixed set of addresses — if yours does, scope the rule to them. Open it
to the world only when you cannot enumerate them.

The server also needs outbound HTTPS to download Sparta's images; the
three addresses are under *Requirements*.

**Port 443 serves exactly one path.** The relay's WebSocket endpoint,
and nothing else. Requests to any other path are refused, and the admin
console is **not** reachable on 443 — it exists only on 19443, as a
separate listener. Every agent connection is authenticated before it is
accepted.

Port **80 is not published.** There is no HTTP-to-HTTPS redirect;
`http://your-server` will simply refuse the connection. Use `https://`.

If you would rather not expose 19443 at all — the most secure choice —
reach the console over an SSH tunnel instead:

```bash
ssh -L 19443:localhost:19443 user@your-server -N
```

then browse to `https://localhost:19443`.

**The console sets its own security headers.** Every response carries a
Content-Security-Policy that lets its pages load and connect only to the
console itself, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`
and `X-Content-Type-Options: nosniff`. Its pages load nothing from any
other site — fonts included. If you put a proxy of your own in front of
the console, do not add these headers there as well: a browser handles
two of them badly. The console sends no `Strict-Transport-Security`;
that commits your whole host name to HTTPS, and is yours to add if you
want it.

---

## Agents

Agents are **not** part of this package, and do not run here. They run
on the networks where your databases and applications live — that is
the point of the product.

Every tunnel has a **Data Agent**, and a tunnel in Bridged mode also has
an **App Agent**. They are not interchangeable:

| Agent | Runs where | Inbound firewall |
|---|---|---|
| **Data Agent** | A machine that can reach your database | **None.** It only connects out. |
| **App Agent** | A machine your application can reach | **Yes** — a local port you choose for each data source. |

The traffic path is: your application → App Agent → relay → Data Agent
→ your database. In Direct mode there is no App Agent: your application
connects to the relay's port for the data source. The relay leaves the
receive buffer of those connections to the kernel, because its clients
are usually far away and a fixed buffer would slow what they send; so on
a small server, many clients sending large uploads that the database
takes in slowly can reach the kernel's TCP memory limit (see
*Memory for connections held unread* under *Agent hosts*).

An agent is one program, run as a systemd service on a Linux host. It is
installed from one file, the **agent installer**, which your console
carries and gives to an administrator; the agent inside it is the
version your console was built with.

### Agent hosts

An agent host needs:

- **x86_64**, running **systemd**, with **glibc 2.34 or newer**.
  Tested: **RHEL 9, Ubuntu 22.04 and Debian 12.** The installer checks the
  machine, glibc and systemd, and refuses — saying why — on a host that
  does not meet them.
- **`sudo`**, to install the agent as a system service.
- **Outbound** access to the relay on 443. Nothing inbound, except an App
  Agent's local ports, one for each data source.
- **To be near what it serves.** A Data Agent belongs on or near its
  database's machine, and an App Agent on or near its application's. An
  agent gives each connection to its database, or from its application, a
  fixed receive buffer: twice 256 KiB, or twice the host's
  `net.core.rmem_max` if that is less — 416 KiB on RHEL 9 as installed — so
  an answer a client holds unread waits in the database rather than in the
  agent's buffers. That buffer allows roughly 3 Gbit/s per connection when
  the database is 1 ms away, about 330 Mbit/s at 10 ms and about 110 Mbit/s
  at 30 ms.
- **Memory for connections held unread.** Linux limits the memory all of a
  host's TCP connections may use together (`net.ipv4.tcp_mem`, sized at boot
  from the host's memory). Past that limit the kernel drops data arriving on
  some connections, and those connections can pause for up to two minutes
  before they continue. Each connection whose client holds a large answer
  unread costs a Data Agent's host about 2 MiB (the agent's buffer and, when
  the database runs on the same host, the database's own). On a 2 GiB host
  the limit is near 80 MiB: plan for no more than about 35 such connections
  at once, and give the host more memory for more.
- These commands, from these packages. Most are on any server install;
  **`openssl` is missing from minimal Ubuntu and Debian images**, and the
  installer will not run without it — it is what checks the agent's
  signature, and the installer never skips that check and never installs
  a package itself.

  | Commands | RHEL 9 | Ubuntu 22.04, Debian 12 |
  |---|---|---|
  | `sh` | `bash` | `dash` |
  | `head` `tail` `od` `wc` `tr` `sha256sum` `mktemp` `install` `env` `readlink` `ln` `mv` `cat` `rm` `chmod` `rmdir` `id` `uname` `sleep` `cut` | `coreutils` (or `coreutils-single`) | `coreutils` |
  | `getconf` `getent` | `glibc-common` | `libc-bin` |
  | `groupadd` `useradd` (and `userdel` `groupdel` for `--purge`) | `shadow-utils` | `passwd` |
  | `flock` | `util-linux-core` | `util-linux` |
  | `sed` `tar` `gzip` `openssl` | the same names | the same names |
  | `systemctl` `journalctl` | `systemd` | `systemd` |
  | `sudo` | `sudo` | `sudo` |
  | the certificate authorities the host trusts | `ca-certificates` | `ca-certificates` |

  An agent that verifies the relay's certificate (domain mode) trusts the
  certificate authorities its host trusts (the `ca-certificates` bundle),
  plus any CA given in the console. A host with neither is refused when
  the agent starts, with the reason.

  On an SELinux host the installer also uses `restorecon` and
  `selinuxenabled` (`policycoreutils`, `libselinux-utils`) when they are
  present, to give its files their default labels.

> **Ubuntu 25.10 and later.** From 25.10 Ubuntu replaces the core
> commands above and `sudo` with Rust rewrites (`rust-coreutils`,
> `sudo-rs`). On **Ubuntu 26.04** the installer has installed an agent,
> replaced its config, upgraded it, rolled it back, and removed it with
> `--uninstall --purge`.

### Installing an agent

The steps, with the exact command for that agent, are on the tunnel in
the console: open its **Details**, then the **Data Agent** or **App
Agent** panel, and follow **Installing the agent**. In outline:

1. Download the agent installer (`sparta-agent-install.sh`) from the
   panel. Only an administrator can download the installer or a config:
   a config holds the agent's secret.
2. Download that agent's config from the same panel — `agent_config.yaml`
   for a Data Agent, `agent_config_listen.yaml` for an App Agent.
3. Copy both files to the agent's host, into one directory.
4. Run the one command the panel shows. It checks the host and the
   config before changing anything, installs the agent, puts the config
   where only the agent's own service account can read it, and starts
   the agent as a service that also starts at boot.
5. Check that it is running, with the status command the panel shows.

**Use the command the panel gives you** rather than writing your own.
Each agent's service is named after its tunnel and role
(`sparta-agent@<name>`), and the console works that name out. One host
can run the agents of several tunnels, each under its own name; the same
installer file installs any agent of your console.

The installer leaves a control command on the host,
**`/usr/local/sbin/sparta-agent`**, which takes the same options without
needing the installer file again. Always give it with its full path:
`sudo` on the RHEL family does not search `/usr/local/sbin`.

### Checking the installer before you run it

The installer verifies its own signature before it installs anything,
with the host's `openssl`, and has no option to skip that. If your
security team wants to check it by hand first, the file's own header —
plain text, readable with `head -n 60 sparta-agent-install.sh` — gives
the commands: how to cut out the script, the signature and the agent,
check the signature with `openssl`, and print the signing key's
fingerprint. Compare that fingerprint with the one published at
`https://<download-url>/codesign-fingerprint.txt`.

### What an agent can do on its host

- It runs as one system user, `sparta-agent`, shared by every agent on
  the host — so one agent's config is readable by another agent on the
  same host. Each config sits in `/etc/sparta/<name>.yaml`, mode 600.
- It is contained by systemd's sandbox: `NoNewPrivileges`,
  `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`, `PrivateDevices`,
  `ProtectKernelTunables`, `ProtectKernelModules`, `ProtectKernelLogs`,
  `ProtectControlGroups`, an empty capability set, network families
  limited to IPv4, IPv6 and Unix sockets, `@system-service` system calls
  only, and nothing executable outside its own directory and the
  system's library directories.
- Under SELinux it runs **unconfined** (`unconfined_service_t`); the
  systemd sandbox is what contains it.
- Its memory is limited. Every agent on a host runs in one systemd
  slice, and together they may use at most **a quarter of the host's
  memory**, with no swap (`MemoryMax=25%`, `MemorySwapMax=0`). An agent
  that would go past that is ended by the kernel and started again by
  systemd within seconds: its connections end, and nothing else on the
  host is touched. A client that stops reading a large answer holds about
  11 MiB in an App Agent, and up to 4 MiB in a Data Agent, until it reads
  again or its connection ends.

  The installer keeps the limit in a file of its own and writes it again
  at every install and upgrade. To change it, run

  ```bash
  sudo systemctl edit 'system-sparta\x2dagent.slice'
  ```

  and put, for example,

  ```ini
  [Slice]
  MemoryMax=40%
  ```

  in it. Your file is applied after the installer's, takes effect at
  once, and is never changed by the installer; it stays on the host when
  the last agent is removed.
- The installer makes no network call and installs no package. It
  creates the `sparta-agent` user and group, installs and enables the
  agent's systemd unit, and otherwise touches only its own files.
- An agent reports its version to the relay, and the console shows it on
  the tunnel list. That version is the agent's own word, for
  information; nothing is allowed or refused on it.

### The App Agent's local ports

The App Agent listens on a port of its own for each of the tunnel's data
sources, on the machine it runs on. An application reaches a data source
by connecting to that data source's port, and every application that
uses the same data source connects to the same port. Choose the ports in
the agent's panel, under **Ports this App Agent listens on**, and click
**Save ports** *before* downloading its config: each from 1024 to 65535,
free on its host, no two the same. They don't have to match the
databases' own ports. The config holds the ports, and the console keeps
them, so a config downloaded again has the same ones.

It listens on **every network interface** of its host, so any machine
that can reach the host on one of those ports can use the tunnel. Point
your application at that host and the port of the data source it wants,
and open the ports in the host's firewall to your application and to
nothing wider.

If the application runs on the agent's host itself, you can keep the
ports to that host: in the config, under `listen_data_sources`, set
`host: 127.0.0.1` for each data source, and point the application at
`localhost`. The console does not keep that change, so set it again in
any config you download later.

### Changing an agent's config

An agent reads its config when it starts, and nothing sends it a new
one. Whenever something the config holds changes in the console — the
agent's secret, the relay's address, its proxy or CA, the tunnel's data
sources, an App Agent's ports — the agent goes on using what it has until
you give it the new file.

The steps are in the agent's panel, under **Updating a running agent**:
download the config again, copy it to the host, and run the replace
command shown. **Replacing a config restarts the agent**, which
interrupts the connections going through it. The new config is checked
first, and if the agent does not start on it the previous config is put
back. Then the command waits up to 30 seconds for the relay's answer and
says what it was: the agent reached its relay, the relay turned it away
(with the relay's reason), or the agent did not reach the relay. An
agent that was connected before and is not connected on the new config
is given its previous config back — at once if the relay turned the new
one away — and the command says why.

To move an agent to a relay it cannot reach yet — a new address whose
name or certificate is not live yet — stop the agent first, then replace
the config:

```bash
sudo systemctl stop sparta-agent@<name>
sudo /usr/local/sbin/sparta-agent --config <file> --name <name>
```

An agent that was not connected keeps its new config whatever the
relay's answer, and connects once the relay can be reached; the command
says what the relay answered and what to do, and ends without an error.
"Unknown tunnel_id" or "Auth failed" from a config made since the last
**Apply Config** means the relay has not been told of it yet: apply, then
restart the agent.

A **Data Agent** has a second way, for a change to its data sources
only: put the file in place and reload, as the panel shows. That
interrupts nothing. A reload applies data source changes and nothing
else; if anything else in the file changed, it refuses, says so, and
applies nothing.

### Seeing what your agents are doing

```bash
sudo /usr/local/sbin/sparta-agent --list
```

lists the agents on the host and what each is doing. For one agent, use
the status and log commands its panel shows:
`systemctl status sparta-agent@<name>` gives one status line — the
relay's state and the last reload's outcome — and
`sudo journalctl -u sparta-agent@<name>` gives its log. Reading the log
needs root, or membership of a group that may read the journal (on
RHEL 9: `adm`, `systemd-journal` or `wheel`).

The agent files its warnings and errors in the journal at their own
priority. `sudo journalctl -u 'sparta-agent@*' -p err` shows only the
errors of every agent on the host — the level to alert on — and
`-p warning` adds the warnings, such as each failed attempt to reach the
relay.

### Taking an agent out

```bash
sudo /usr/local/sbin/sparta-agent --uninstall --name <name>
```

stops the agent and keeps it from starting at boot. **Its config is
kept** — and that config holds the tunnel's secret; add `--purge` to
remove it as well. When the last config on a host is purged, the agent
leaves the host entirely: every version, the systemd unit, the control
command and the `sparta-agent` user. The journal stays. The `<name>` is
the one `--list` shows. If the agent's config is gone for good, revoke
or rotate its credential in the console.

---

## Back up your `.env`

**Do this now, not later.**

`.env` in your install directory holds `DB_ENCRYPTION_KEY`. That key is
the only thing that can decrypt the credentials Sparta issued to your
agents. Keep a copy somewhere other than this server.

If you lose it, your tunnels and data sources survive, but every agent
identity becomes unreadable, and every agent will need a newly issued
credential and config. **If that happens, write to hello@sparta.systems
before changing anything.**

Your actual data lives in Docker volumes and would survive deleting the
install directory. `.env` would not — leaving you with data that
nothing can read. Back up both:

```bash
# the key
cp /opt/sparta/.env ~/sparta-env-backup      # then move it OFF this server

# the database
docker volume ls | grep sparta               # confirm the volume names
```

`setup.sh` creates `.env` as `600`. Until the setup wizard has run, the
console regroups it to `660` so that its unprivileged process can write the
wizard's output; you keep ownership. From the console's first start after
the wizard (the restart above, or any later one) it is `600` again. The
group it was given stays on the file but has no access. An upgrade that
changes the version line gives `.env` your own group. Keep your own
backup copy at `600`.

---

## Replacing the server certificate

Sparta presents a TLS certificate to browsers and to agents, and every
certificate expires — lifetimes vary by issuer, commonly from a few
months to a year. Nothing renews it for you.

**The ordinary way to replace it is in the console**, under
**Settings → TLS Certificate**. That panel shows the certificate nginx
is configured to serve and its expiry, warns inside 30 days, validates
the new pair before writing anything, and reloads nginx for you. Use it
if you can reach it. In IP address mode there is no certificate of your
own to replace: a certificate of your own comes with a change to domain
mode, under **Settings → Deployment mode**.

This section is for when you cannot — an expired certificate makes
browsers warn before they let you through, and some refuse outright.
The procedure below needs shell access to the machine running Sparta.

### First, find the paths your install actually uses

The certificate paths are written into the nginx config when Sparta is
installed, and they differ between installs — a self-signed install
points somewhere else entirely. **Read your own config rather than
assuming**, or you will replace a file nginx is not reading and nothing
will change:

```bash
docker exec sparta-nginx sh -c \
  "grep -h 'ssl_certificate' /etc/sparta/nginx/*.conf | sort -u"
```

A typical install prints:

```
ssl_certificate     /etc/sparta/certs/cert.pem;
ssl_certificate_key /etc/sparta/certs/key.pem;
```

Those are paths **inside the container**. The directory is a Docker
volume, and this is where it lives on the host:

```bash
docker volume inspect sparta_sparta_certs --format '{{.Mountpoint}}'
```

If your `ssl_certificate` line names a different directory, find its
volume with `docker volume ls | grep sparta` and inspect that one
instead.

Sparta reads certificates from this volume and nowhere else. It does not
read `/etc/letsencrypt`: if certbot manages your certificate, copy its
`fullchain.pem` and `privkey.pem` here as below, or upload them in the
console. (Until 0.1.14 the compose file mounted `/etc/letsencrypt` into
three containers, read by nothing; on a host without that directory,
Docker had created an empty one. 0.1.14 mounts it nowhere, and leaves the
directory on your host alone.)

### Replace the two files

Copy your new certificate and key over the existing files, keeping the
same names:

```bash
CERTS=$(docker volume inspect sparta_sparta_certs --format '{{.Mountpoint}}')

sudo cp fullchain.pem "$CERTS/cert.pem"
sudo cp privkey.pem   "$CERTS/key.pem"
sudo chown 999:999    "$CERTS/cert.pem" "$CERTS/key.pem"
sudo chmod 644        "$CERTS/cert.pem"
sudo chmod 600        "$CERTS/key.pem"
```

**Use the full chain, not the server certificate alone.** Agents verify
the whole chain, and a leaf-only file is the most common replacement
that looks correct and still fails at connection time.

The ownership matters: nginx reads these as uid 999, and a file it
cannot read fails the same way a missing one does.

### What happens next

Nothing to restart. nginx watches these files and picks up the change on
its own, normally within about ten seconds:

- it hashes both files every 5 seconds
- it acts only when the hash is **stable across two polls**, so it never
  reloads between your two `cp` commands
- it then runs `nginx -t`, which reads and validates the certificate
  pair, not just the config syntax
- only if that passes does it run `nginx -s reload`

**If the pair is bad, nothing happens to your running server.** The
`nginx -t` fails, the reload is skipped, the previous certificate keeps
being served, and the watcher retries on the next change. A mismatched
key or a truncated file cannot take the listener down.

Confirm it took:

```bash
docker logs sparta-nginx --tail 20 | grep -i certificate
```

`Certificate changed - reloading nginx...` means it reloaded. Then check
what is actually being served:

```bash
echo | openssl s_client -connect localhost:443 -servername YOUR_DOMAIN 2>/dev/null \
  | openssl x509 -noout -subject -issuer -enddate
```

### Connected agents are not interrupted

`nginx -s reload` starts new workers and lets existing connections
drain, so agents hold their WebSocket through it. No reconnection is
needed and no tunnel drops. This is a reload, not a restart —
`docker restart sparta-nginx` **would** drop the agent connections, and
is not needed here.

---

## Upgrading

Upgrading Sparta is two separate jobs: **the server** (console, nginx,
relay) and **each agent host**. They are upgraded differently, and the
agents are the part most easily missed.

### The server

Extract the new release **over** your existing install directory, then
re-run the installer:

```bash
cd /opt/sparta
curl -fsSLO https://<download-url>/sparta-<new-version>.tar.gz
tar xzf sparta-<new-version>.tar.gz
./setup.sh --license /path/to/your-license.sparlic
docker compose --profile relay up -d relay
```

**Use your current license** — the one active in your console — copied
to the host. A license downloads Sparta while it is served: a trial to
its last day, a paid license to the end of its grace period. A revoked
license, or one that has stopped, does not; `setup.sh` says which and
what to do, before it changes anything. If it stops at the download
itself, run it again with the same file; running it twice is safe.

Extracting over the top is intentional. It keeps `.env` — and therefore
your encryption key — exactly where it is. **Do not create a new
directory for the new version:** a fresh directory has no `.env`, so the
installer would generate a *new* encryption key and every existing agent
identity would become unreadable.

Release archives never contain `.env`, so extraction cannot overwrite
yours.

`setup.sh` updates the version in `.env` for you and leaves every other
value untouched. It does not restart the relay, which is why the last
command is separate — `setup.sh` will remind you.

**Check the extraction actually happened.** `tar` reports success even
when it writes nothing — for example if the install directory is not
writable by your user. The old `setup.sh` then runs and prints a
benign-looking "version already X" message, and you are still on the old
release with no error anywhere.

```bash
grep '^SPARTA_VERSION_DEFAULT=' /opt/sparta/setup.sh
```

That prints one line, and it must show the version you just
downloaded. If it shows the old one, the extraction did nothing — check
the directory's ownership and re-extract with `sudo` if needed.

**Your database is migrated automatically.** If a release changes the
schema, the console takes a backup first and applies the change at
startup, reporting both in `docker logs sparta-console` including the
backup's path. If a release changes nothing, you will see a single
`Database schema up to date` line and no backup is taken — that is
normal, not a failed upgrade. Should a migration ever fail, the console
**refuses to start** rather than run against a half-changed database,
and names the backup it took.

### Each agent host

Upgrading the server does not upgrade any agent. After the server, on
each agent host, run the installer **downloaded from the upgraded
console** (any agent's panel offers it) with `--upgrade`:

```bash
sudo sh sparta-agent-install.sh --upgrade
```

One run upgrades every agent on that host. Agents that were running are
restarted on the new version; an agent that was stopped is left
stopped. Each restarted agent must come back: start, still be running 5
seconds later, and — if it was connected to its relay before — be
answered by its relay again within 30 seconds. If one does not, the host
is put back on the version it was running, and the command says which
agent and why. So upgrade the server first, and run `--upgrade` while
the relay can be reached. The tunnel list in the console shows the
version each agent reports.

From 0.1.14 an upgrade also puts the agents' memory limit in place
(see [What an agent can do on its host](#what-an-agent-can-do-on-its-host));
it takes effect at once, with no restart.

The control command left on the host carries no agent, so an upgrade
always needs the downloaded installer. An older installer than the one
installed is refused unless you add `--allow-downgrade`.

### Upgrading from 0.1.9

0.1.10 changes two things that an install of 0.1.9 or earlier meets once:

- **A license is required.** An install with no license stops every
  tunnel when the upgraded console starts. Have your license file ready
  and activate it straight after the upgrade (*6. Activate your
  license*, above); the tunnels come back as soon as it is active, with
  no Apply Config and nothing to do on any agent's host.
- **Agents are no longer containers.** Replace each agent's container
  with an agent installed from the console:
  1. Check the agent's host against *Agent hosts*, above. A host that
     does not meet them needs replacing with one that does.
  2. From the tunnel's panel in the upgraded console, download the
     installer and that agent's config. An App Agent needs a local port
     saved for each data source first (1024–65535).
  3. On the host, stop and remove the agent's container
     (`docker rm -f <container>`).
  4. Install the agent with the command the panel shows.

  Replace every agent when you upgrade the server; do not leave
  container agents running against an upgraded server.

### Rolling back

**The server — only to a release with the same schema version.** Some
releases change the console's database (*Your database is migrated
automatically*, above). An older console cannot run a database a newer
one has changed: it refuses to start, and the console stays down until
you go forward again. Your tunnels keep running meanwhile, but you cannot
manage them.

| release | schema version |
|---|---|
| 0.1.9 | 3 |
| 0.1.10 | 6 |
| 0.1.11 | 6 |
| 0.1.12 | 6 |
| 0.1.13 | 7 |
| 0.1.14 | 12 |
| 0.1.15 | 12 |
| 0.1.16 | 12 |

So 0.1.13 rolls back to none of them: its console moves the database
to schema 7. 0.1.12 rolls back to 0.1.11 or 0.1.10, and none of them
to 0.1.9. 0.1.14 was never published, so 0.1.15 has no release to roll
back to. 0.1.16 rolls back to 0.1.15.
Each release's notes say its schema version. If you have rolled back
across a change and the console will not start, go forward again to the
release you came from: it needs no migration and starts as it was.

To roll back to a release with the same schema version, set
`SPARTA_VERSION` in `.env` back to it, then bring the stack up
directly:

```bash
cd /opt/sparta
docker compose --profile relay up -d
```

**Do not re-run `./setup.sh` to roll back.** Extraction already replaced
it with the *new* release's copy, and it rewrites `SPARTA_VERSION` in
`.env` to its own version unconditionally. It reports this as
`✓ Version updated: <old> → <new>` — a success message in the opposite
direction to the one you asked for, leaving you on the release you were
trying to leave.

Alternatively, re-extract the previous release's tarball over
`/opt/sparta` and run *its* `setup.sh`. That makes the old version the
installer's own default, so reconciliation carries `.env` down for you.

**An agent host.** One earlier version is kept on each host:

```bash
sudo /usr/local/sbin/sparta-agent --rollback
```

puts every agent on the host back on the version the last `--upgrade`
replaced, restarting those that are running. It is kept or undone as an
upgrade is (*Each agent host*, above). A second `--rollback` goes
forward again.

On a Debian or Ubuntu host, do not roll an agent back to 0.1.10: an
agent from 0.1.10 cannot verify the relay's certificate there, and an
agent with `tls_verify: true` will not connect. 0.1.11 and later can.

---

## Troubleshooting

**First: what is the relay actually serving?**

Most confusing symptoms come down to a gap between what the console
shows and what the relay has loaded. The console holds the tunnels you
created; the relay serves only what is in its own config file. Those can
differ — when a license does not cover a tunnel, after a tunnel is
deactivated, or when a change was never applied.

```bash
docker exec sparta-relay sh -c \
  "sed -n '/^tunnels:/,/^relay:/p' /etc/sparta/relay_config.yaml \
   | sed 's/secret: .*/secret: <redacted>/'"
```

That prints every tunnel the relay is serving and the data source
address it holds for each. **A tunnel missing from that output is not
being served, whatever the console shows.**

> Run it exactly as written. The file holds live tunnel secrets in plain
> text, and the command redacts them *inside* the container so they
> never reach your shell history. Do not `cat` the file, and never send
> its raw contents to anyone.

**The console will not start.**
```bash
docker compose logs console
```
Do **not** delete `.env` — it holds this install's encryption key.

**The installer says `.env` is incomplete.**
A previous run was interrupted. If this install has never worked,
`rm .env && ./setup.sh`. If it *has* worked before, do not delete it —
restore `.env` from your backup instead.

**Nothing can be created, or every tunnel has stopped.**
Read the notice above every page in the console: it says whether no
license is active or which license ended, and when. Activate a valid
license under **Settings**; tunnels come back without Apply Config. An
agent that was turned away while the tunnels were stopped retries every
few minutes, so allow that long — or restart it on its host to force the
attempt.

**An agent is rejected with `Unknown tunnel_id`, or a tunnel is shown
as suspended.**
The agent reached the relay, and the relay is not serving that tunnel.
Three causes:
- the tunnel has not been applied yet (it needs a data source, then
  **Apply Config**);
- the tunnel is suspended under the license: more tunnels are configured
  than the license covers, the oldest keep working up to its number, and
  the rest are suspended, not deleted, and come back, oldest first, when
  a license covering them is activated or another tunnel is deleted;
- or the tunnel was deleted, and the config on the host belongs to
  nothing. Install the agent again from the tunnel that replaced it.

An agent turned away like this waits five minutes before it tries again.
After fixing the cause, allow that long, or restart it on its host to
make it try at once: `sudo systemctl restart sparta-agent@<name>`.

**Agents will not connect.**
Check that a license is active, that port 443 is reachable from the
agent's network, and that the relay is actually running
(`docker compose ps` — remember the `--profile relay` flag). Then read
the agent's own log on its host (`sudo journalctl -u
sparta-agent@<name>`). An agent never stops trying to reach its relay:
until it does, it logs `Relay not reached since <time> (…); still trying`
as an error about every two minutes (`reconnect_max_time` in its config).

**An agent still will not connect after I corrected its credential.**
The relay reports a rejected credential as a permanent failure, and the
agent then retries only every **5 minutes** — so a correct fix can look
like no fix at all for that long. Its log reads `Auth failed. This looks
permanent, not a network issue … Retrying in 300s`. Run
`sudo systemctl restart sparta-agent@<name>` on its host to force the
attempt immediately.

**An agent keeps restarting, or will not start.**
systemd restarts a failed agent every five seconds for as long as it is
enabled. `systemctl status sparta-agent@<name>` shows its state, and the
reason is in its log, not on the terminal: `sudo journalctl -u
sparta-agent@<name>`. To stop the retries, take it out with
`--uninstall` (*Taking an agent out*, above).

**`systemctl reload` failed.**
The terminal shows only `Job for … failed` and a pointer to
`systemctl status` and `journalctl`; the reason is in the agent's log.
Most often the new file changed something other than data sources,
which a reload refuses: use the replace command in the agent's panel
instead.

**A data source address change had no effect.**
The agent is still using its old config. Give it the new one, as
*Changing an agent's config* describes. To confirm, compare the address
in the relay config (the command at the top of this section) with the
address the agent's log says it is dialling.

**An agent's log says `[Errno 16] Device or resource busy` when it
connects.**
The host resolves names through a lookup module that the agent's
sandbox cannot load — one outside `/usr/lib64` or
`/usr/lib/x86_64-linux-gnu`, typically from a third-party directory or
identity product. Give the agent a relay address it can resolve without
that module, such as one in `/etc/hosts` or ordinary DNS.

**An agent's log is gone after a reboot.**
On RHEL 9 the journal is kept in memory only, by default. To keep it
across reboots, create its directory and restart the journal service:
`sudo mkdir -p /var/log/journal && sudo systemctl restart
systemd-journald`.

**After stopping an agent, `systemctl status` still says "connected".**
systemd keeps the last status line an agent wrote. The unit's own state,
on the line above it, is what to read.

**Every tunnel reads "relay offline" but the relay looks healthy.**
The services find each other by container name. Do not change
`container_name` in `docker-compose.yml`.

**`docker ps` shows `sparta-nginx` as `(unhealthy)`.**
nginx is running but not listening where it should: on 19443 (the
console) always, and on 443 (the agents) once setup is complete.
`docker inspect --format '{{json .State.Health.Log}}' sparta-nginx`
names the port that is missing, and `docker logs sparta-nginx` usually
says why (most often a certificate or site config nginx refused). Docker
does not restart an unhealthy container; fix the cause, then
`docker compose restart nginx`.

**Image download fails.**
`setup.sh` says why. An answer from the download service says what to
do. If the download itself fails, check the host's outbound access
(*Requirements*, above) — with a proxy, Docker's own proxy settings —
and its free disk space.

**What to send when you contact support.**

Sparta is self-hosted, so we cannot look at your install. A first
message containing these things usually replaces a day of
back-and-forth:

1. the redacted relay config, from the command at the top of this
   section
2. `curl -sk https://localhost:19443/api/meta`, run on the Sparta host
3. `docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'`, run
   on the Sparta host
4. on the agent's host: `sudo /usr/local/sbin/sparta-agent --list`, and
   `sudo journalctl -u sparta-agent@<name> -n 200`

**Never send `.env`, an unredacted `relay_config.yaml`, or any agent
config** (`agent_config.yaml`, `agent_config_listen.yaml`, or a file
under `/etc/sparta` on an agent host). Each carries live secrets.

---

## Uninstalling

```bash
cd /opt/sparta
docker compose --profile relay down          # stops everything
docker compose --profile relay down -v       # ALSO DELETES ALL DATA
```

`-v` removes the volumes holding your database, certificates and
configuration. There is no undo. Agents are taken out on their own
hosts — see *Taking an agent out*, above.
