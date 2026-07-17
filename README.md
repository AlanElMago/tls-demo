# TLS Demo

*[Leer en español](README.es.md)*

A hands-on demonstration of how **TLS (Transport Layer Security)** protects data in transit. The experiment sets up a small Docker network with a client, a server, a private Certificate Authority (CA), and an on-path attacker, so you can directly compare what an eavesdropper sees over plain HTTP versus HTTPS.

## Scenario

| Container | Role |
|---|---|
| `alice` | The client. Sends GET/POST requests (including a fake login) to Bob. |
| `bob` | The server. Serves an HTTP echo server, and later the same server over TLS using a certificate issued by the CA. |
| `eve` | The attacker. Sits on the same network as Alice and Bob, performs ARP spoofing to place herself in the middle of their traffic, and captures packets with `tshark`. |
| `ca` | A private Certificate Authority, running [`step-ca`](https://github.com/smallstep/certificates), used to issue Bob's TLS certificate. |

### Networks

- **`network1`**: connects `alice`, `bob`, and `eve`. This is the segment Eve performs ARP spoofing and packet capture on.
- **`network2`**: connects `bob` and `ca` only. Eve has no access to this network, mirroring how a real CA is kept isolated from the traffic it secures.

Because Eve can position herself as a man-in-the-middle on `network1` regardless of whether Bob is serving HTTP or HTTPS, the demo isolates the one variable that matters: **is the traffic encrypted or not**.

## Requirements

- Docker and Docker Compose
- Basic familiarity with the command line

## Getting started

1. Build and start all containers:

   ```
   docker compose up -d --build
   ```

2. Open a shell in each container you need (typically Alice, Bob, and Eve — Eve needs `NET_ADMIN`/`NET_RAW`, already granted in `docker-compose.yml`):

   ```
   docker exec -it alice bash
   docker exec -it bob bash
   docker exec -it eve bash
   ```

3. Follow the steps below (also available verbatim in [`steps.txt`](steps.txt)).

## The experiment

The experiment has three parts. Run them in order, each in its own terminal(s) attached to the relevant container.

### Part 1 — HTTP (plaintext)

Bob starts a plain HTTP server. Eve ARP-spoofs both Alice and Bob so their traffic flows through her, then captures it with `tshark` while Alice sends a GET request and a POST request containing a fake username/password.

```
# BOB
python3 server.py --port 80

# EVE
touch part1_http.pcap
getent hosts alice
getent hosts bob
arpspoof -i eth0 -t <ALICE_IP> <BOB_IP> > /dev/null 2>&1 &
arpspoof -i eth0 -t <BOB_IP> <ALICE_IP> > /dev/null 2>&1 &
tshark -i eth0 -f "tcp port 80" -w part1_http.pcap

# ALICE
curl http://bob
curl -X POST http://bob -d "username=alice&password=Sup3rSecret!"

# EVE (Ctrl+C to stop the capture, then inspect it)
tshark -r part1_http.pcap -T fields -e frame.number -e frame.time_relative -e _ws.col.Info
tshark -r part1_http.pcap -x
```

**Expected result:** Eve can read the request/response bodies in the clear, including the POSTed credentials — proving that HTTP alone offers no confidentiality, even without her being the intended recipient.

### Part 2 — HTTPS (TLS)

Bob now bootstraps trust in the CA, requests a certificate for himself, and serves the same application over TLS. Eve is still ARP-spoofing and capturing traffic exactly as before — the only thing that changes is that the payload is now encrypted.

```
# BOB
step ca bootstrap --ca-url https://ca:9000 --fingerprint <fingerprint> --install
step ca certificate bob certs/server.crt certs/server.key
python3 server.py --tls --cert certs/server.crt --key certs/server.key --port 443

# EVE
touch part2_https.pcap
tshark -i eth0 -f "tcp port 443" -w part2_https.pcap

# ALICE
curl -k https://bob
curl -k -X POST https://bob -d "username=alice&password=Sup3rSecret!"

# EVE (Ctrl+C to stop, then inspect)
tshark -r part2_https.pcap -T fields -e frame.number -e frame.time_relative -e _ws.col.Info
tshark -r part2_https.pcap -x
```

> **Finding the CA fingerprint:** `step ca bootstrap` needs the CA's root certificate fingerprint. You can get it either from the CA's startup logs (`docker logs ca`, it's printed once during initialization), or from inside Bob's container by hashing the copy of the root certificate that Docker Compose already mounts read-only at `/ca-root`:
> ```
> step certificate fingerprint /ca-root/certs/root_ca.crt
> ```

**Expected result:** Eve captures the same TCP handshake and TLS handshake, but the HTTP request/response bodies — including the credentials — are unreadable ciphertext. This is the core lesson of the demo: TLS protects data even when an attacker fully controls the network path.

### Part 3 — Extra: cipher suites and key exchange

This part explores how the choice of **cipher suite** (the specific combination of key exchange, authentication, and encryption algorithms) affects the connection, without changing the outcome of confidentiality.

```
# BOB — ECDHE-ECDSA-CHACHA20-POLY1305 (ECDSA certificate, ChaCha20-Poly1305 cipher)
python3 server.py --tls --cert certs/server.crt --key certs/server.key --port 443 --cipher ECDHE-ECDSA-CHACHA20-POLY1305

# ALICE
curl -k https://bob
curl -k -X POST https://bob -d "username=alice&password=Sup3rSecret!"

# BOB — request an RSA certificate and switch to ECDHE-RSA-AES256-GCM-SHA384
step ca certificate localhost certs/server-rsa.crt certs/server-rsa.key --kty RSA --size 2048
python3 server.py --tls --cert certs/server-rsa.crt --key certs/server-rsa.key --port 443 --cipher ECDHE-RSA-AES256-GCM-SHA384

# ALICE
curl -k https://bob
curl -k -X POST https://bob -d "username=alice&password=Sup3rSecret!"
```

**Expected result:** Regardless of the key exchange algorithm (ECDHE), the certificate's key type (ECDSA vs. RSA), or the symmetric cipher (ChaCha20-Poly1305 vs. AES-256-GCM), the traffic captured by Eve remains encrypted and unreadable. This shows that TLS's protection doesn't depend on one specific algorithm combination — it's a property of the protocol used correctly.

## Cleaning up

```
docker compose down -v
```

`-v` also removes the `ca-data` volume, so the CA will re-initialize (and print a new fingerprint) next time you bring the stack up.

## Third-party components and licenses

This project builds container images on top of open-source software that it does not modify or redistribute in source form:

- **[`step-ca`](https://github.com/smallstep/certificates)** and the **`step` CLI**, both by [Smallstep Labs, Inc.](https://smallstep.com/), are licensed under the [Apache License 2.0](https://github.com/smallstep/certificates/blob/master/LICENSE). This project pulls the official `smallstep/step-ca` Docker image and installs the official `step-cli` `.deb` package — it doesn't bundle or modify their source, so no additional license file needs to be shipped here, but their copyright and license terms remain attributable to Smallstep Labs, Inc.
- Base images (`ubuntu:24.04`) and tooling (`curl`, `tshark`, `dsniff`/`arpspoof`, Python 3) come from their respective upstream projects and Ubuntu's package repositories, under their own licenses.

The code written for this demo itself (Dockerfiles, `server.py`, `docker-compose.yml`, run sheet, and this README) is licensed under the MIT License — see [`LICENSE.txt`](LICENSE.txt).

## ⚠️ Safety note

`arpspoof` and traffic capture are used here **only inside an isolated, local Docker network created for this demo**. Do not run ARP spoofing or packet sniffing against networks or devices you don't own or don't have explicit authorization to test.

## AI disclosure

This project — including the Docker setup, demo scripts, run sheet, and documentation — was created with the assistance of [Claude](https://claude.com), Anthropic's AI model.
