# Module 1 — Linux & Networking for DevOps

> Part of the **DevOps Interview Study Book & Fast-Track Runbook**
> Structure: Fast-Track Runbook → Real-World Code Snippets → Tiered Scenario-Based Q&A (Basic / Intermediate / Advanced).

---

## Table of Contents

1. [Fast-Track Runbook (Cheat Sheet)](#1-fast-track-runbook-cheat-sheet)
   - Linux Architecture
   - Filesystem Hierarchy
   - Processes & Signals
   - Permissions Model
   - Networking Stack
   - Subnetting (CIDR)
   - DNS
   - Load Balancing
   - Security Groups vs NACLs
   - Must-Know CLI Commands
2. [Real-World Code Snippets](#2-real-world-code-snippets)
   - Hardened `sshd_config`
   - Production `systemd` unit
   - Kernel tuning (`sysctl`)
   - `nftables` firewall
   - Nginx L7 load balancer
   - `tcpdump` triage workflow
   - `systemd-resolved` configuration
3. [Tiered Scenario-Based Interview Q&A](#3-tiered-scenario-based-interview-qa)
   - Basic — Foundational (20)
   - Intermediate — Implementation, Security & Optimization (20)
   - Advanced — Troubleshooting & Architecture (20)

---

## 1. Fast-Track Runbook (Cheat Sheet)

### Linux Architecture (the 60-second mental model)

```
User Space  -> shells, daemons (sshd, nginx), app binaries
   |  (syscalls via glibc)
Kernel Space -> process scheduler, VFS, network stack, drivers
   |
Hardware    -> CPU, RAM, NIC, Disk
```

- **PID 1** = `init` (systemd on modern distros). Reaps zombies, boots services.
- **cgroups v2** = resource limits (CPU, mem, IO) — foundation of containers.
- **namespaces** = isolation (pid, net, mnt, uts, ipc, user) — the other foundation of containers.
- **Capabilities** = fine-grained root (`CAP_NET_BIND_SERVICE`, `CAP_SYS_ADMIN`) — prefer over full root.

### Filesystem Hierarchy (what you actually touch)

| Path | What lives here |
|------|-----------------|
| `/etc` | System config (nginx, sshd, systemd units) |
| `/var/log` | Logs (`/var/log/syslog`, `/var/log/messages`, `/var/log/journal`) |
| `/proc` | Live kernel/process info (`/proc/<pid>/status`, `/proc/net/tcp`) |
| `/sys` | Kernel-exposed devices and tunables |
| `/opt` | Vendor apps |
| `/var/lib/docker` | Container storage |
| `/etc/systemd/system` | Custom unit files |

### Processes & Signals

- `ps -ef`, `ps auxf`, `top`, `htop`, `pidstat`, `pgrep`, `pstree -p`
- Signals: `SIGTERM(15)` = polite shutdown, `SIGKILL(9)` = force kill (cannot be trapped), `SIGHUP(1)` = reload config.
- Zombie process = child exited, parent didn't `wait()`. Fix the parent, not the zombie.
- Orphan = parent died; re-parented to PID 1.

### Permissions Model

- `rwx` for `user/group/other`. Numeric: `r=4, w=2, x=1`.
- `755` = owner rwx, others rx. `644` = owner rw, others r.
- **SUID** (`chmod 4755`) runs as owner (e.g., `passwd`).
- **SGID** on dir → new files inherit group.
- **Sticky bit** (`chmod +t /tmp`) → only owner can delete files.
- **ACLs**: `setfacl -m u:alice:rw file`, `getfacl file`.
- **Linux capabilities**: `setcap cap_net_bind_service=+ep /usr/bin/node` lets node bind to port 80 without root.

### Networking Stack

```
Application  (HTTP, gRPC)
Transport    (TCP, UDP, QUIC)
Network      (IP, ICMP, routing)
Link         (Ethernet, ARP, VLAN)
```

- **TCP handshake**: SYN → SYN/ACK → ACK. Teardown: FIN/ACK pairs.
- **TCP states to know**: `LISTEN`, `ESTABLISHED`, `TIME_WAIT`, `CLOSE_WAIT`, `FIN_WAIT_2`.
- `TIME_WAIT` floods → sender side problem (short-lived clients). Tune `net.ipv4.ip_local_port_range`, enable `tcp_tw_reuse`.
- `CLOSE_WAIT` piling up → **your app isn't closing sockets**. Code bug, not kernel.

### Subnetting (CIDR) — memorize this table

| CIDR | Mask | Hosts (usable) | Common use |
|------|------|----------------|------------|
| /30 | 255.255.255.252 | 2 | Point-to-point link |
| /29 | 255.255.255.248 | 6 | Small mgmt subnet |
| /28 | 255.255.255.240 | 14 | AWS min subnet |
| /24 | 255.255.255.0 | 254 | LAN |
| /16 | 255.255.0.0 | 65,534 | VPC default |
| /8 | 255.0.0.0 | 16M | RFC1918 10.0.0.0/8 |

- **Private ranges (RFC1918)**: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`.
- AWS/Azure reserve **5 IPs per subnet** (network, VPC router, DNS, future, broadcast).

### DNS — the resolution order

1. `/etc/hosts`
2. `/etc/nsswitch.conf` → decides order (`files dns`)
3. `/etc/resolv.conf` → nameservers
4. On systemd-resolved → `resolvectl status`

Record types: **A** (IPv4), **AAAA** (IPv6), **CNAME** (alias), **MX** (mail), **TXT** (SPF/DKIM/verification), **NS** (delegation), **SRV** (service).
TTL = cache lifetime. Low TTL = fast failover, higher QPS to DNS.

### Load Balancing

| Type | OSI | Example | Can see HTTP headers? |
|------|-----|---------|-----------------------|
| L4 | 4 | AWS NLB, HAProxy TCP, LVS | No |
| L7 | 7 | AWS ALB, Nginx, Envoy, Traefik | Yes |

Algorithms: **round-robin**, **least-conn**, **ip-hash** (sticky), **EWMA**, **weighted**.
Health checks: shallow (TCP) vs deep (HTTP 200 on `/healthz`). Always separate `/livez` vs `/readyz`.

### Security Groups vs NACLs (cloud)

|              | Security Group | NACL |
|--------------|----------------|------|
| Scope        | ENI/instance | Subnet |
| Stateful     | Yes (return traffic auto-allowed) | No (must allow both directions) |
| Rules        | Allow only | Allow + Deny |
| Evaluation   | All rules | Numbered, first match |

### Must-Know CLI Commands

```bash
# Process / resource
ps -eo pid,ppid,user,%cpu,%mem,cmd --sort=-%cpu | head
top -b -n1 | head -20
pidstat -u -p <pid> 1
lsof -p <pid>                   # open files/sockets
lsof -i :8080                   # who owns port 8080
strace -f -p <pid> -e trace=network

# Disk / IO
df -hT                          # mounts + fs type
du -xhd1 /var | sort -h
iostat -xz 1
iotop -oPa

# Memory
free -h
vmstat 1 5
cat /proc/meminfo | grep -E 'MemAvailable|Dirty|Swap'

# Network
ip -br a                        # brief interface list
ip route
ss -tulpen                      # sockets (replaces netstat)
ss -s                           # summary
ss -ant state time-wait | wc -l
tcpdump -ni eth0 'tcp port 443 and host 10.0.0.5' -w cap.pcap
mtr -rwzc 50 target.com         # better than traceroute
dig +short api.example.com
dig @8.8.8.8 example.com ANY +noall +answer
nslookup example.com
curl -v -o /dev/null -w 'dns=%{time_namelookup}s conn=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' https://api.example.com

# Systemd / logs
systemctl status nginx
systemctl list-units --failed
journalctl -u nginx -f --since "10 min ago"
journalctl -p err -b           # errors since boot

# Users / perms
id alice
sudo -l -U alice
getfacl /data
```

---

## 2. Real-World Code Snippets

### Hardened `sshd_config` (production SSH)

```ini
# /etc/ssh/sshd_config.d/99-hardening.conf
Port 22
Protocol 2
PermitRootLogin no               # root never logs in directly; use sudo
PasswordAuthentication no        # keys only; stops 99% of brute force
PubkeyAuthentication yes
KbdInteractiveAuthentication no
ChallengeResponseAuthentication no
UsePAM yes
X11Forwarding no                 # no GUI needed on servers
AllowAgentForwarding no
AllowTcpForwarding no            # block SSH-as-VPN unless needed
MaxAuthTries 3                   # throttle guessing
LoginGraceTime 30
ClientAliveInterval 300          # kill idle sessions after 10 min
ClientAliveCountMax 2
AllowGroups sshusers             # only this group may SSH in
Banner /etc/issue.net            # legal banner required in many orgs
```

### Production `systemd` unit for a Node service

```ini
# /etc/systemd/system/orders-api.service
[Unit]
Description=Orders API
After=network-online.target
Wants=network-online.target       # wait for real network, not just "up"

[Service]
Type=simple
User=orders                       # never run app as root
Group=orders
WorkingDirectory=/opt/orders
EnvironmentFile=/etc/orders/env    # keep secrets out of unit file
ExecStart=/usr/bin/node /opt/orders/server.js
Restart=on-failure                 # auto-restart on crash, NOT on clean exit
RestartSec=5s
StartLimitBurst=5                  # stop flapping loops
StartLimitIntervalSec=60

# Hardening
NoNewPrivileges=true               # block setuid escalation
PrivateTmp=true                    # isolated /tmp
ProtectSystem=strict               # /usr, /boot, /etc read-only
ProtectHome=true
ReadWritePaths=/var/lib/orders /var/log/orders
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
AmbientCapabilities=CAP_NET_BIND_SERVICE   # bind :80 without root
LimitNOFILE=65535                  # high fd limit for sockets

[Install]
WantedBy=multi-user.target
```

### Kernel tuning for a high-traffic edge node

```conf
# /etc/sysctl.d/99-perf.conf
# --- TCP ---
net.core.somaxconn = 65535                   # accept() backlog; default 128 is tiny
net.ipv4.tcp_max_syn_backlog = 65535         # SYN queue; blocks SYN floods early
net.ipv4.ip_local_port_range = 1024 65535    # more ephemeral ports -> fewer TIME_WAIT exhaustion
net.ipv4.tcp_tw_reuse = 1                    # reuse TIME_WAIT sockets for new outgoing conns
net.ipv4.tcp_fin_timeout = 15
net.ipv4.tcp_keepalive_time = 300            # detect dead peers faster

# --- Buffers (10GbE+) ---
net.core.rmem_max = 268435456
net.core.wmem_max = 268435456
net.ipv4.tcp_rmem = 4096 87380 134217728
net.ipv4.tcp_wmem = 4096 65536 134217728

# --- File descriptors ---
fs.file-max = 2097152

# Apply: sysctl --system
```

### `nftables` firewall (modern iptables replacement)

```nft
# /etc/nftables.conf
table inet filter {
  chain input {
    type filter hook input priority 0; policy drop;   # default deny

    iif lo accept                                      # loopback
    ct state established,related accept                # stateful allow for return traffic
    ct state invalid drop

    icmp type echo-request limit rate 5/second accept  # rate-limited ping
    ip saddr 10.0.0.0/8 tcp dport 22 accept            # SSH from private only
    tcp dport { 80, 443 } accept                       # public web
    log prefix "nft-drop: " flags all limit rate 5/minute
  }
  chain forward { type filter hook forward priority 0; policy drop; }
  chain output  { type filter hook output  priority 0; policy accept; }
}
```

### Nginx L7 load balancer (least-conn + health checks + TLS termination)

```nginx
# /etc/nginx/conf.d/api.conf
upstream orders_backend {
    least_conn;                              # better for long-lived requests than RR
    server 10.0.1.10:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=3 fail_timeout=10s backup;  # takes over if primaries fail
    keepalive 64;                            # reuse upstream conns -> lower latency
}

server {
    listen 443 ssl http2;
    server_name api.example.com;

    ssl_certificate     /etc/ssl/api.crt;
    ssl_certificate_key /etc/ssl/api.key;
    ssl_protocols TLSv1.2 TLSv1.3;           # drop TLSv1.0/1.1 - PCI/CIS requirement
    ssl_ciphers HIGH:!aNULL:!MD5;
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    location /healthz { return 200; access_log off; }   # LB probe target

    location / {
        proxy_pass http://orders_backend;
        proxy_http_version 1.1;              # required for keepalive upstream
        proxy_set_header Connection "";
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 2s;            # fail fast - the LB should never hang
        proxy_read_timeout    30s;
        proxy_next_upstream error timeout http_502 http_503 http_504;
    }
}
```

### Minimal `tcpdump` triage workflow

```bash
# Capture 60s of HTTPS to a specific backend; rotate at 50MB
sudo tcpdump -i eth0 -s0 -C 50 -W 4 -w api.pcap \
  'tcp port 443 and host 10.0.1.10'

# Only SYNs (connection attempts, useful for suspected SYN flood)
sudo tcpdump -ni eth0 'tcp[tcpflags] & tcp-syn != 0 and tcp[tcpflags] & tcp-ack == 0'

# Who is RST-ing us? (apps rejecting connections)
sudo tcpdump -ni eth0 'tcp[tcpflags] & tcp-rst != 0'

# Analyze later: open api.pcap in Wireshark or `tshark -r api.pcap -q -z conv,tcp`
```

### Golden `/etc/resolv.conf` behavior with systemd-resolved

```conf
# Managed by systemd-resolved -> /run/systemd/resolve/stub-resolv.conf
nameserver 127.0.0.53
options edns0 trust-ad

# Real upstreams configured via:
# /etc/systemd/resolved.conf
[Resolve]
DNS=10.0.0.2 1.1.1.1
FallbackDNS=8.8.8.8
DNSStubListener=yes
Cache=yes
DNSSEC=allow-downgrade
```

---

## 3. Tiered Scenario-Based Interview Q&A

### Basic — Foundational (20 Questions)

**Q1. What is the difference between a process and a thread in Linux?**
A process has its own address space, file descriptors, and PID. A thread shares memory and FDs with its parent process but has its own stack and `TID`. Linux implements both via `clone()` with different flags (`CLONE_VM`, `CLONE_FILES` etc.) — to the kernel they are both "tasks".

**Q2. What does `chmod 750` mean?**
Owner: `rwx` (7), group: `rx` (5), others: no access (0). Common for binaries/scripts restricted to a service user and its group.

**Q3. Difference between `>` and `>>`?**
`>` overwrites, `>>` appends. `2>&1` redirects stderr into stdout; `&>` is the Bash shortcut for both.

**Q4. What is a symbolic link vs hard link?**
Symlink = pointer to a path (breaks if target moves). Hard link = another directory entry for the same inode (same file on disk). Hard links can't cross filesystems or link directories.

**Q5. Explain `/etc/passwd` vs `/etc/shadow`.**
`/etc/passwd` is world-readable, stores username, UID, GID, home, shell. `/etc/shadow` is root-readable only, stores hashed passwords and aging policy.

**Q6. What does `kill -9` do and when should you avoid it?**
Sends `SIGKILL`; the kernel terminates the process immediately, no cleanup, no signal handlers. Avoid it for databases or stateful apps — you may corrupt data. Prefer `SIGTERM` (15) first, then `SIGKILL` as a last resort.

**Q7. What are the OSI layers you deal with most in DevOps?**
L3 (IP/routing), L4 (TCP/UDP, NLB, SGs), L7 (HTTP, ALB, Nginx, service mesh). L2 (ARP, VLAN) matters on-prem.

**Q8. Public vs private IP?**
Private IPs (RFC1918: `10/8`, `172.16/12`, `192.168/16`) are non-routable on the internet and used inside VPCs. Public IPs are globally routable, usually provided by the cloud or NAT'd.

**Q9. What is CIDR notation?**
`a.b.c.d/n` where `n` is the number of network bits. `/24` = 256 addresses (254 usable on-prem, 251 in AWS).

**Q10. Difference between TCP and UDP?**
TCP: connection-oriented, reliable, ordered, flow-controlled (handshake, retransmits). UDP: connectionless, best-effort, low overhead (DNS, VoIP, QUIC).

**Q11. What does `dig` do?**
Queries DNS. `dig +short A api.example.com` returns just IPs; `dig +trace` shows the full delegation chain from root.

**Q12. Explain DNS TTL.**
Time (seconds) a resolver may cache a record. Short TTL = fast failover but higher DNS QPS. For migration: lower TTL 24 hours **before** the cutover.

**Q13. What is `/etc/hosts` used for?**
Local static DNS overrides. Checked before DNS by default (per `/etc/nsswitch.conf`). Useful for dev and emergency rerouting.

**Q14. What is a reverse proxy?**
A server that accepts client traffic and forwards it to backend servers (Nginx, Envoy, HAProxy). Adds TLS termination, caching, auth, LB, path-based routing.

**Q15. L4 vs L7 load balancer?**
L4 operates on TCP/UDP (fast, protocol-agnostic, no header inspection). L7 understands HTTP (host/path routing, headers, cookies, WAF).

**Q16. What is NAT?**
Network Address Translation — rewrites source/destination IPs. SNAT lets private hosts egress with a shared public IP; DNAT (port forwarding) maps a public IP:port to an internal host.

**Q17. How do you check which process owns port 8080?**
`ss -ltnp | grep :8080` or `lsof -i :8080` or `fuser 8080/tcp`.

**Q18. Difference between `systemctl enable` and `systemctl start`?**
`start` starts now. `enable` creates symlinks so it starts on boot. `enable --now` does both.

**Q19. What is `cron` syntax?**
`m h dom mon dow cmd`. Example `*/5 * * * *` = every 5 min. `0 3 * * 0` = 03:00 every Sunday. Prefer systemd timers for new work (better logging, deps).

**Q20. Difference between `grep`, `sed`, `awk`?**
`grep` filters lines by pattern. `sed` edits streams (`sed 's/a/b/g'`). `awk` is a full text-processing language with field splitting (`awk '{print $2}'`).

---

### Intermediate — Implementation, Security & Optimization (20 Questions)

**Q1. How do you prevent an app from needing root just to bind to port 80?**
Three options: (1) run behind a reverse proxy; (2) grant the capability: `setcap cap_net_bind_service=+ep /usr/bin/node`; (3) in systemd set `AmbientCapabilities=CAP_NET_BIND_SERVICE`. All avoid granting full root.

**Q2. Your server has 50k sockets stuck in `CLOSE_WAIT`. Is it a kernel or app issue?**
**App issue.** `CLOSE_WAIT` means the remote side sent FIN and your app has not called `close()` on the socket. You have a leak — unclosed connections in your code or pool. Kernel tuning will not fix it.

**Q3. Difference between a stateful and stateless firewall; which is a Security Group?**
Stateful remembers connection state so return traffic is auto-allowed. SGs are stateful. NACLs are stateless — must allow both directions explicitly.

**Q4. What is the `TIME_WAIT` state and why does it exist?**
After a client closes a TCP connection it holds the socket in `TIME_WAIT` for `2*MSL` (~60s) so delayed packets from the old connection don't poison a new one with the same 5-tuple. Excessive `TIME_WAIT` on an outgoing client → increase local port range, enable `tcp_tw_reuse`, use connection pooling/keepalive.

**Q5. How do you harden SSH on a bastion?**
Disable password auth, disable root login, keys only, restrict `AllowGroups`, enable `MaxAuthTries 3`, use `fail2ban`/`crowdsec`, run on non-default port only if combined with other controls, enforce 2FA via PAM, log session recordings with `auditd` or `tlog`.

**Q6. Explain how DNS resolution works for `api.example.com` from a container in EKS.**
Pod → CoreDNS (ClusterIP `10.96.0.10`) → CoreDNS checks forward zones → forwards to VPC resolver (`.2` of the VPC CIDR) → VPC resolver recurses out to public DNS or returns cached. `ndots:5` in `/etc/resolv.conf` can cause unnecessary cluster-local lookups — fix via `dnsConfig` or by using FQDN with trailing dot.

**Q7. What does `net.core.somaxconn` do and when must you raise it?**
It's the kernel ceiling for the `accept()` queue (listen backlog). Default 128–4096 is tiny for high-throughput services (Nginx, Redis). Raise to 65535, and also set the app's `listen(backlog)` equally — the actual queue is `min(app_backlog, somaxconn)`.

**Q8. How do you find which process is consuming the most IO?**
`iotop -oPa`, `pidstat -d 1`, and `iostat -xz 1` to see per-device latency and queue depth. For block-level culprits: `biotop` / `biosnoop` from `bcc-tools`.

**Q9. SSL handshake is slow intermittently. How do you diagnose?**
`curl -w` timing breakdown (DNS/conn/TLS/TTFB), `openssl s_client -connect host:443 -servername host` to inspect certs and cipher, enable **TLS session resumption** / **session tickets**, verify OCSP stapling (`ssl_stapling on;` in Nginx), check CPU for AES-NI usage (`cat /proc/cpuinfo | grep aes`), and ensure HTTP/2 is enabled to amortize the handshake.

**Q10. What's the difference between an ALB, NLB, and GLB in AWS?**
ALB = L7 HTTP/HTTPS, host/path routing, WAF integration. NLB = L4 TCP/UDP, static IP, million+ RPS, preserves client IP. GLB (Gateway LB) = L3 for inserting inline security appliances (firewalls, IDS) transparently.

**Q11. You add a route in a VPC route table but traffic still fails. What do you check?**
Route table associated with the subnet? SG allows the traffic? NACL allows **both** directions? Target (IGW/NAT/TGW) is healthy? Destination has a return route back to you? NAT GW in a public subnet with IGW route?

**Q12. Why would you use a NAT Gateway vs a NAT Instance?**
NAT GW is managed (scales to 45 Gbps, HA per-AZ, no patching), ~5x the cost of a NAT Instance but no ops burden. NAT Instance is EC2, patch/HA on you, but cheaper and can be hardened/customized.

**Q13. What is MTU and when does it matter?**
Maximum Transmission Unit — largest L2 payload (usually 1500 bytes; 9001 jumbo on AWS). Mismatched MTU (e.g., VPN wrapping inside 1500) causes silent "small packets work, large transfers hang". Fix with `--mss-clamp` or lower MTU on the tunnel.

**Q14. How do you rotate logs without restarting a service?**
Use `logrotate` with `copytruncate` (simple but drops in-flight writes) or `postrotate ... /bin/kill -HUP $(cat pidfile)` to tell the app to reopen its log file. Nginx/HAProxy both reopen on SIGUSR1/SIGHUP.

**Q15. Explain reverse DNS and when you need it.**
PTR record maps IP → hostname. Required for mail servers (anti-spam checks) and some corporate compliance. In AWS it's set via `aws ec2 modify-address-attribute --domain-name ...` for EIPs.

**Q16. How do you make sure an outbound request from EC2 uses a specific source IP?**
Attach a secondary ENI/EIP and use policy routing (`ip rule add from <src> table 100`) or bind at the application layer. In containers, use NAT GW or an egress proxy with a known EIP.

**Q17. Difference between forward proxy and reverse proxy?**
Forward proxy sits in front of clients (egress control, caching, filtering — Squid). Reverse proxy sits in front of servers (ingress — Nginx, ALB).

**Q18. What is a floating / virtual IP and how is it implemented on-prem?**
A shared IP that can move between hosts for HA. Implemented via Keepalived (VRRP) or Pacemaker. On AWS, equivalent is a secondary private IP reassigned via API, or an NLB with multiple targets.

**Q19. Why is `tcp_tw_reuse` safer than `tcp_tw_recycle`?**
`tw_reuse` only reuses `TIME_WAIT` sockets for **new outbound** connections when safe via timestamps — low risk. `tw_recycle` (removed in kernel 4.12+) broke NAT'd clients because it rejected out-of-order timestamps. Never enable it on anything behind NAT.

**Q20. You run `curl` and it hangs. Where do you start?**
`curl -v` first → is it stuck on DNS, TCP connect, or TLS? Then `dig`, `mtr`, `openssl s_client`, check SG/NACL/route, `tcpdump` on both ends. Decide: name resolution, reachability, handshake, or application-layer timeout.

---

### Advanced — Troubleshooting & Architecture (20 Questions)

**Q1. Production alert: Nginx shows spike in 502s. Backend pods are "healthy" in Kubernetes. How do you root-cause?**
Step-by-step:
1. `kubectl get ep` — are pod IPs actually in the service endpoint list?
2. `kubectl describe pod` — any recent restarts? OOMKilled?
3. Check **upstream keepalive**: Nginx reuses a connection to a pod that was gracefully shut down but not yet removed from the service → sends request to closed socket → RST → 502. Fix: set `terminationGracePeriodSeconds` > `keepalive_timeout`, add `preStop` hook with `sleep 15`.
4. Check `proxy_next_upstream` — enable retries on `error timeout http_502`.
5. Inspect `tcpdump` on Nginx to confirm RST vs timeout.
Most common root cause: **pod rolling update race with LB keepalive**.

**Q2. Kernel on a web node reports `nf_conntrack: table full, dropping packet`. What happens, and how do you fix it?**
Conntrack tracks every connection for stateful firewalls. When full, new packets are dropped → spurious resets, latency. Fix:

```bash
sysctl -w net.netfilter.nf_conntrack_max=1048576
sysctl -w net.nf_conntrack_tcp_timeout_time_wait=30
```

Longer-term: offload LB traffic to a stateless path, or run `nft` with `notrack` for high-volume health checks.

**Q3. Users in region X report slow API. Pingable, but TTFB is 2s. Walk through the investigation.**
1. `curl -w` timing from the affected region — split DNS/conn/TLS/TTFB.
2. If **TLS high** → cert chain missing an intermediate, or CPU-pinned handshake, or OCSP stapling failing.
3. If **TTFB high but conn low** → backend latency; check APM traces, DB latency, downstream service calls.
4. If **conn high** → network path issue; `mtr --tcp -P 443` to find the hop with loss.
5. Check regional CDN cache hit rate; cold cache for a new asset will show up as inconsistent TTFB.
6. Correlate with a deploy — rolling deploys cause intermittent slow responses as new pods warm up (JIT, cache fill, DB conn pool init).

**Q4. Instance CPU is 100% `%sys` (system). What does this mean and how do you investigate?**
`%sys` = CPU inside kernel. Likely causes: heavy syscalls, network interrupt flood, excessive context switches, lock contention.
- `pidstat -w 1` — context switches/sec.
- `perf top` or `perf record -g` — hottest kernel functions.
- `cat /proc/interrupts` — NIC IRQs on single CPU → enable **RSS/RPS** or `irqbalance`.
- `dmesg` — any `softlockup` warnings?
Classic case: single-queue NIC handling 500k pps on one core → enable multi-queue + RPS.

**Q5. The load balancer health check passes, but real traffic fails. Why?**
Health check is too shallow (`GET /` returns 200 even when dependencies are down). Build a `/readyz` that checks DB connectivity, downstream health, and cache. Separate from `/livez` (just confirms process is alive — must **not** fail if DB is down, otherwise the LB kills all pods during a DB blip).

**Q6. A multi-AZ service suffers correlated outages during one AZ failure. What architectural fixes?**
Ensure: subnets per AZ, ASG spread across AZs with `AZRebalance` on, data stores with cross-AZ replication (RDS Multi-AZ, Aurora, EFS), health-checked target groups that eject unhealthy AZ, retry with exponential backoff and **zone-aware load balancing** (`topology aware routing` in K8s, outlier detection in Envoy). Also test with **chaos engineering** (`aws ec2 stop-instances`, fault injection).

**Q7. `ss -s` reports 300k open sockets but your app says 2k active. What is the gap?**
Mostly `TIME_WAIT` (from short-lived outbound HTTP), stale `CLOSE_WAIT` (app bug), or forgotten upstream keepalive pool. Use `ss -ant | awk '{print $1}' | sort | uniq -c` to break down by state. If `TIME_WAIT` dominates → enable connection pooling to downstream. If `CLOSE_WAIT` dominates → heap dump of the app and find the leaked socket owner.

**Q8. You enable DNSSEC and immediately some queries fail. Why?**
Resolvers that don't support EDNS0 or sit behind firewalls that drop large (>512 byte) UDP responses truncate DNSSEC answers, forcing TCP fallback that the firewall also blocks. Solution: ensure UDP responses up to 4096 bytes are allowed, and TCP/53 is open in both directions on all firewalls between resolver and authoritative servers.

**Q9. A Docker container cannot reach the internet, but the host can. What are the top five causes?**
1. `net.ipv4.ip_forward=0` on host → set to 1.
2. iptables FORWARD chain policy `DROP` without Docker's rules installed (common after `firewalld` restart).
3. DNS inside container pointing to `127.0.0.11` but no embedded DNS (non-default network).
4. MTU mismatch (overlay network MTU > host MTU).
5. SNAT rule missing from the Docker bridge (`MASQUERADE` in `nat POSTROUTING`).

Debug: `docker exec ... ip r`, `docker exec ... cat /etc/resolv.conf`, `iptables -t nat -L -n -v`.

**Q10. You see `SYN_RECV` piling up on a public-facing server. Interpret and remediate.**
SYN flood or legitimate spike. The server sent SYN/ACK but never got ACK.
- Enable **SYN cookies**: `sysctl -w net.ipv4.tcp_syncookies=1`.
- Raise `tcp_max_syn_backlog`.
- Front with an AWS Shield/ALB that absorbs SYN floods.
- If legitimate, scale horizontally and tune `somaxconn`/app backlog.

**Q11. After moving from classic ELB to ALB, 5xx errors from upstream increased. Why could that be?**
ALB uses **HTTP/1.1 keepalive** to backends; if your backend's `keepalive_timeout` is shorter than ALB's `idle_timeout` (default 60s), the backend closes idle conns while ALB tries to reuse them → 502. Fix: set backend keepalive `> 60s`. Also: ALB expects proper `Content-Length` or chunked encoding — malformed responses become 502.

**Q12. Inter-service calls intermittently fail with "no route to host" only during deploys. Diagnose.**
The service's endpoints are updated eventually; during pod termination, iptables/ipvs rules churn. New requests may route to a pod whose network namespace has been torn down, giving ICMP unreachable. Fix: (a) longer `terminationGracePeriodSeconds`, (b) `preStop` sleep ≥ 10s, (c) switch kube-proxy to IPVS for faster updates, or use eBPF (Cilium) which tracks endpoint readiness with lower latency.

**Q13. CIDR overlap: two VPCs you want to peer both use `10.0.0.0/16`. What are your options?**
Peering requires unique CIDRs. Options:
1. Renumber one VPC (hard).
2. Use **PrivateLink** (service-based, not VPC-wide).
3. Use **Transit Gateway with NAT** in a middle VPC (SNAT masks source CIDR).
4. **AWS VPC Lattice** or an overlay like Submariner for cross-cluster.

Lesson: never let dev teams pick overlapping CIDRs — maintain a central IPAM.

**Q14. You need to serve 1M concurrent WebSocket connections on one node. What tuning matters?**
- `ulimit -n 1048576`, `LimitNOFILE=1048576` in systemd.
- `fs.file-max`, `fs.nr_open` raised.
- `net.ipv4.ip_local_port_range` widened only matters client-side; server side listens on one port — not port exhaustion.
- `net.core.somaxconn` + app backlog.
- `net.ipv4.tcp_mem` tuned for high memory per socket.
- Use `SO_REUSEPORT` + multiple worker processes (Nginx `worker_processes auto; worker_connections 1048576;`).
- Pin workers to CPUs; disable `tcp_slow_start_after_idle`.

**Q15. You want zero-downtime kernel upgrade. What options exist?**
`kexec` for fast reboot, `kpatch`/`kgraft`/`livepatch` for live-patching critical fixes, or simply **cordon-drain-reboot** with LB health checks removing the node — the canonical cloud-native approach.

**Q16. Why might `traceroute` show `* * *` for several hops yet the target is reachable?**
ICMP/UDP time-exceeded responses are rate-limited or blocked at those hops; traffic still passes because the firewall only drops the probe type, not real TCP. Use `mtr --tcp -P 443` which probes with TCP SYN — many firewalls allow those.

**Q17. Explain how an ALB routes a request end-to-end in an EKS cluster using the AWS LB Controller.**
1. User → Route53 → ALB DNS.
2. ALB has target group with **Pod IPs** (IP target type) populated by the LB Controller watching Ingress/Service objects.
3. ALB terminates TLS, applies listener rules (host/path), forwards over the VPC CNI directly to pod IPs (no NodePort hop).
4. Pod responds; ALB applies response headers, access-logs to S3.

Key advantage over `type=LoadBalancer`: no `kube-proxy` / iptables hop → lower latency, preserves client IP in `X-Forwarded-For`.

**Q18. A newly deployed service's packets are getting silently dropped at 1500 bytes over a VPN. Explain and fix.**
Classic MTU/PMTUD issue. The VPN adds overhead (IPsec: ~56 bytes), effective MTU ~1400. Clients send 1500-byte packets with DF set; routers should return ICMP "fragmentation needed" but many firewalls drop ICMP → black hole. Fixes:
- Clamp TCP MSS on the tunnel: `iptables -I FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu`
- Lower MTU on the tunnel interface: `ip link set mtu 1400 dev tun0`
- Allow ICMP type 3 code 4 through firewalls.

**Q19. You see thousands of `503` from an Istio/Envoy sidecar with `UH` flag. What does that mean and where do you look?**
`UH` = No healthy upstream. Envoy has endpoints but all are marked unhealthy by outlier detection. Check:
- `kubectl get endpointslice` — are pods registering?
- `istioctl proxy-config endpoint <pod>` — what does Envoy see?
- Pod readiness probe correctness and timing.
- Outlier detection thresholds too aggressive (`consecutiveErrors: 1`) causing self-reinforcing ejection.
- mTLS mismatch between client and server sidecars (PERMISSIVE vs STRICT).

**Q20. Design a highly available bastion access path for 200 engineers across multiple accounts with full audit.**
- **SSM Session Manager** instead of raw SSH — no inbound ports, IAM-authenticated, full session logging to S3 + CloudWatch.
- Or: central **bastion ASG** behind NLB in a shared services account, VPC peering/TGW to workload accounts, hardened AMI (CIS), access via `aws-vault` + short-lived SSH certs from HashiCorp Vault SSH CA.
- Centralized SIEM ingestion of session logs; `auditd` rules for privileged commands; break-glass account separated with hardware MFA.
- No long-lived keys on disk; rotate via Vault; alert on any direct SSH not sourced from the bastion.

---

**End of Module 1.** Reply **"Next"** to continue with Module 2 — Shell Scripting (Bash).
