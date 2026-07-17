# Demo de TLS

*[Read in English](README.md)*

Una demostración práctica de cómo **TLS (Transport Layer Security)** protege los datos en tránsito. El experimento monta una pequeña red Docker con un cliente, un servidor, una Autoridad Certificadora (CA) privada y un atacante intermedio, para poder comparar directamente qué puede ver un espía sobre HTTP plano frente a HTTPS.

## Escenario

| Contenedor | Rol |
|---|---|
| `alice` | El cliente. Envía peticiones GET/POST (incluyendo un login falso) a Bob. |
| `bob` | El servidor. Sirve un servidor de eco por HTTP y, más adelante, la misma aplicación por TLS usando un certificado emitido por la CA. |
| `eve` | La atacante. Está en la misma red que Alice y Bob, realiza ARP spoofing para colocarse en medio de su tráfico y captura los paquetes con `tshark`. |
| `ca` | Una Autoridad Certificadora privada, ejecutando [`step-ca`](https://github.com/smallstep/certificates), usada para emitir el certificado TLS de Bob. |

### Redes

- **`network1`**: conecta a `alice`, `bob` y `eve`. Es el segmento en el que Eve realiza el ARP spoofing y la captura de paquetes.
- **`network2`**: conecta únicamente a `bob` y `ca`. Eve no tiene acceso a esta red, replicando cómo una CA real se mantiene aislada del tráfico que protege.

Como Eve puede colocarse como intermediaria (man-in-the-middle) en `network1` sin importar si Bob sirve HTTP o HTTPS, la demo aísla la única variable que importa: **si el tráfico está cifrado o no**.

## Requisitos

- Docker y Docker Compose
- Familiaridad básica con la línea de comandos

## Puesta en marcha

1. Construye e inicia todos los contenedores:

   ```
   docker compose up -d --build
   ```

2. Abre una terminal en cada contenedor que necesites (normalmente Alice, Bob y Eve; Eve necesita `NET_ADMIN`/`NET_RAW`, ya concedidos en `docker-compose.yml`):

   ```
   docker exec -it alice bash
   docker exec -it bob bash
   docker exec -it eve bash
   ```

3. Sigue los pasos de abajo (también disponibles tal cual en [`steps.txt`](steps.txt)).

## El experimento

El experimento tiene tres partes. Ejecútalas en orden, cada una en su(s) propia(s) terminal(es) conectada(s) al contenedor correspondiente.

### Parte 1 — HTTP (texto plano)

Bob levanta un servidor HTTP normal. Eve hace ARP spoofing a Alice y a Bob para que su tráfico pase por ella, y lo captura con `tshark` mientras Alice envía una petición GET y una POST con un usuario/contraseña falsos.

```
# BOB
python3 server.py --port 80

# EVE
touch part1_http.pcap
getent hosts alice
getent hosts bob
arpspoof -i eth0 -t <IP_DE_ALICE> <IP_DE_BOB> > /dev/null 2>&1 &
arpspoof -i eth0 -t <IP_DE_BOB> <IP_DE_ALICE> > /dev/null 2>&1 &
tshark -i eth0 -f "tcp port 80" -w part1_http.pcap

# ALICE
curl http://bob
curl -X POST http://bob -d "username=alice&password=Sup3rSecret!"

# EVE (Ctrl+C para detener la captura, luego inspeccionarla)
tshark -r part1_http.pcap -T fields -e frame.number -e frame.time_relative -e _ws.col.Info
tshark -r part1_http.pcap -x
```

**Resultado esperado:** Eve puede leer en texto claro el contenido de las peticiones y respuestas, incluidas las credenciales enviadas por POST, demostrando que HTTP por sí solo no ofrece confidencialidad, incluso sin ser el destinatario legítimo.

### Parte 2 — HTTPS (TLS)

Bob ahora establece confianza con la CA, solicita un certificado para sí mismo y sirve la misma aplicación por TLS. Eve sigue haciendo ARP spoofing y capturando el tráfico exactamente igual que antes; lo único que cambia es que ahora el contenido va cifrado.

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

# EVE (Ctrl+C para detener, luego inspeccionar)
tshark -r part2_https.pcap -T fields -e frame.number -e frame.time_relative -e _ws.col.Info
tshark -r part2_https.pcap -x
```

> **Cómo obtener el fingerprint de la CA:** `step ca bootstrap` necesita el fingerprint del certificado raíz de la CA. Puedes obtenerlo del log de arranque del contenedor (`docker logs ca`, se imprime una vez durante la inicialización), o desde dentro del contenedor de Bob, calculando el hash de la copia del certificado raíz que Docker Compose ya monta en modo solo lectura en `/ca-root`:
> ```
> step certificate fingerprint /ca-root/certs/root_ca.crt
> ```

**Resultado esperado:** Eve captura el mismo handshake TCP y el handshake TLS, pero el contenido de las peticiones y respuestas HTTP —incluidas las credenciales— es texto cifrado ilegible. Esta es la lección central de la demo: TLS protege los datos incluso cuando un atacante controla por completo la ruta de red.

### Parte 3 — Extra: suites de cifrado e intercambio de claves

Esta parte explora cómo la elección de la **suite de cifrado** (la combinación concreta de intercambio de claves, autenticación y algoritmo de cifrado) afecta a la conexión, sin cambiar el resultado en cuanto a confidencialidad.

```
# BOB — ECDHE-ECDSA-CHACHA20-POLY1305 (certificado ECDSA, cifrado ChaCha20-Poly1305)
python3 server.py --tls --cert certs/server.crt --key certs/server.key --port 443 --cipher ECDHE-ECDSA-CHACHA20-POLY1305

# ALICE
curl -k https://bob
curl -k -X POST https://bob -d "username=alice&password=Sup3rSecret!"

# BOB — solicita un certificado RSA y cambia a ECDHE-RSA-AES256-GCM-SHA384
step ca certificate localhost certs/server-rsa.crt certs/server-rsa.key --kty RSA --size 2048
python3 server.py --tls --cert certs/server-rsa.crt --key certs/server-rsa.key --port 443 --cipher ECDHE-RSA-AES256-GCM-SHA384

# ALICE
curl -k https://bob
curl -k -X POST https://bob -d "username=alice&password=Sup3rSecret!"
```

**Resultado esperado:** Sin importar el algoritmo de intercambio de claves (ECDHE), el tipo de clave del certificado (ECDSA vs. RSA) o el cifrado simétrico (ChaCha20-Poly1305 vs. AES-256-GCM), el tráfico capturado por Eve sigue estando cifrado e ilegible. Esto demuestra que la protección de TLS no depende de una combinación específica de algoritmos, sino que es una propiedad del protocolo usado correctamente.

## Limpieza

```
docker compose down -v
```

`-v` también elimina el volumen `ca-data`, por lo que la CA se reinicializará (e imprimirá un nuevo fingerprint) la próxima vez que levantes el stack.

## Componentes de terceros y licencias

Este proyecto construye imágenes de contenedor sobre software de código abierto que no modifica ni redistribuye en forma de código fuente:

- **[`step-ca`](https://github.com/smallstep/certificates)** y el CLI **`step`**, ambos de [Smallstep Labs, Inc.](https://smallstep.com/), están licenciados bajo la [Apache License 2.0](https://github.com/smallstep/certificates/blob/master/LICENSE). Este proyecto usa la imagen oficial de Docker `smallstep/step-ca` e instala el paquete `.deb` oficial de `step-cli`; no incluye ni modifica su código fuente, por lo que no es necesario añadir aquí un fichero de licencia adicional, pero sus derechos de autor y condiciones de licencia siguen siendo atribuibles a Smallstep Labs, Inc.
- Las imágenes base (`ubuntu:24.04`) y las herramientas (`curl`, `tshark`, `dsniff`/`arpspoof`, Python 3) provienen de sus respectivos proyectos y de los repositorios de paquetes de Ubuntu, bajo sus propias licencias.

El código creado para esta demo (Dockerfiles, `server.py`, `docker-compose.yml`, guion de pasos y este README) está licenciado bajo la Licencia MIT; consulta [`LICENSE.txt`](LICENSE.txt).

## ⚠️ Nota de seguridad

`arpspoof` y la captura de tráfico se usan aquí **únicamente dentro de una red Docker local y aislada creada para esta demo**. No ejecutes ARP spoofing ni captura de paquetes contra redes o dispositivos que no sean tuyos o para los que no tengas autorización explícita.

## Aviso sobre el uso de IA

Este proyecto —incluyendo la configuración de Docker, los scripts de la demo, el guion de pasos y la documentación— fue creado con la asistencia de [Claude](https://claude.com), el modelo de IA de Anthropic.
