---
title: Private access
description: Open the NAS locally, create family browser sessions, and share a single album.
---

## Open the NAS from your computer

Run this from the computer where you want to open the browser:

```bash
ssh -N -L 8787:127.0.0.1:8787 user@nas
```

Open [http://127.0.0.1:8787/](http://127.0.0.1:8787/) and keep that terminal running. Add `-p PORT` if SSH uses a custom port. If local port 8787 is busy, change the first port in the command and in the browser address.

For everyday use on home Wi-Fi, use a local HTTPS reverse proxy with a certificate your devices trust. Chromantis accepts plain HTTP only from loopback with a loopback hostname, such as the SSH tunnel above. Network access needs both HTTPS and [API authentication](#configure-an-owner-token).

If a reverse proxy on the same machine terminates HTTPS, keep `API_BIND_HOST=127.0.0.1` and set `API_TRUST_LOCAL_PROXY=true` in `.env`. Restart the API. Configure the proxy to serve HTTPS on the private network, preserve the original `Host` including its port, and overwrite `X-Forwarded-Proto` with the actual scheme. Redirect HTTP at the proxy. The API trusts that header only from loopback and only after this explicit opt-in. Apply these settings when upgrading an existing HTTPS proxy setup.

## Configure an owner token

The NAS setup script creates an owner token for you. With a manual setup, set `TELEGRAM_ADMIN_CHAT_ALLOWLIST` to the owner chat ID and put an individually generated token for that ID in `API_CHAT_TOKENS`.

```dotenv
TELEGRAM_ADMIN_CHAT_ALLOWLIST=123456789
API_CHAT_TOKENS={"123456789":"replace-with-generated-token"}
```

Restart the API, then enter the individual token in the browser. Owners can manage access and share albums. A shared `API_TOKEN` is read-only. To let an authorized viewer curate through their own chat token, add their ID to `API_CURATOR_CHAT_IDS` and restart the API.

## Invite a family member without Telegram

On Android open **Administrar biblioteca → Biblioteca completa → Crear acceso para una persona**. Choose a limit of 1–10 devices and send the full code only to that person. They have 24 hours to register each device on the private HTTPS origin using Tailscale: **Pegar y continuar → Registrar dispositivo**. In the browser, open **Acceso familiar**, paste the complete message and name that browser. Each device gets its own renewable 90-day session. [How to revoke access and view history](../use/android.md#owner-panel).

For a one-use code from the command line, enable API authentication and run on the NAS:

```bash
.venv/bin/python scripts/family_access.py invite "Family tablet"
.venv/bin/python scripts/family_access.py list
.venv/bin/python scripts/family_access.py revoke 1
```

Send the one-time code privately. On the device, open the local Chromantis address, choose **Family access** (*Acceso familiar*) and enter the code within 24 hours. The session allows search and album review without administrator privileges. Use the ID shown by `list` to revoke a session. Issue a new code for another browser or after sign-out.

For a short invitation, run `python scripts/family_access.py invite "Family phone" --minutes 10` on the owner host. The code works with existing Android/manual sign-in, expires after ten minutes and can be redeemed once. The default remains 24 hours. Treat the displayed code as a secret.

Add `--server https://photos.example` to the invitation command to produce a pairing invitation for Android. It contains the one-time code, so send it privately. Android can also check an address from the sign-in screen before you issue an invitation. Use an HTTPS origin without credentials or a path. See the [Android pairing steps](../../use/android/).

### Recover access after a lost device

Use `list` on the NAS to identify the invitation or session for that device and revoke its ID. Revocation blocks subsequent protected requests. Then issue a new one-time code for the replacement device. Give each device a distinct label if one person uses several devices.

Chromantis stores hashes of the invitation and session secrets in SQLite. Redeeming a code replaces it with a new session secret. Treat that secret like a password until expiry or revocation. The browser uses a host-only `HttpOnly`, `SameSite=Strict` cookie with `Secure` on HTTPS and checks the exact origin for family writes. Android preserves the session locally using Android Keystore encryption. Family access covers archive searches and curation. Use a separate album link if the recipient should see only one album.

Android requests renewal on normal authenticated HTTPS reads. If you use a reverse proxy, forward `X-Chromantis-Session-Renewal` to the family API along with the session cookie. The owner dashboard shows the updated expiry. The family web also renews an active session when you browse over HTTPS. Both clients keep access for up to 90 days from the last renewal. Browser access over local HTTP keeps the original 90-day expiry. Pair again after expiry or revocation.

If the family web says the server is busy while redeeming an invitation, wait a moment, paste the same code and select **Entrar** again. The code keeps its original expiry.

If the server is temporarily unavailable when you sign out in Android or family web, wait a moment and select **Cerrar sesión** again. The server ends the session on that device when sign-out succeeds.

## Share one album

1. Sign in as owner and open the album in **Archive**.
2. Choose **Share album**. Set a recipient label, audience and duration. With the [guest viewer](../reference/api.md#private-owner-dashboard-and-guest-links) configured, choose **Navegador sin VPN** for copies stripped of camera metadata. **Solo red privada** gives access to originals and their metadata over the private network.
3. Select **Crear enlace → Copiar enlace** and send it to one or more people. The recipient label helps you identify the link in your panel.

Recipients can reuse and forward the link until it expires. Choose **Revocar** in the same panel to block further requests from everyone using that link. Previously saved copies stay on their devices.

## Mobile access spike

The loopback prototype exercises invitation redemption, a photo request, pausing and resuming access with the same session, revocation and rollback. It uses synthetic data and keeps the owner dashboard on its separate listener. Run it from the checkout with Python and OpenSSL.

```bash
python -m unittest discover -s tests -p test_family_relay.py -v
```

Android CI runs the existing HTTPS client through the family-only listener and local relay. A concurrent SQLite write temporarily delays pairing. Android retries with the same code, opens a synthetic photo and uses the stored session to open it again after a temporary pause. These checks run in the emulator. Switching between Wi-Fi and mobile data still needs a physical phone and an approved test endpoint.

For a manual rehearsal, follow the [synthetic emulator setup](../../use/android/#test-with-a-synthetic-archive) and add `--relay` to the fixture command. Use the same emulator address and the new one-time code. The local relay starts paused.

1. Type `resume` in the fixture terminal. Pair Android and open a photo.
2. Type `pause` and open another photo. Android should report that the server is temporarily unavailable. Type `resume` and select **Reintentar** to open that photo with the same session.
3. Type `revoke` and request another photo. Android should ask for a new invitation. Type `quit` to stop the rehearsal and remove its temporary archive and index.

On a disposable host for an approved trial, start a separate API listener for the family HTTPS route. Keep `API_BIND_HOST=127.0.0.1`, API authentication and the synthetic archive and SQLite settings in `.env`. If port 8789 is occupied, set `FAMILY_API_PORT` to a free port in `.env`. In the guided menu, choose **Iniciar la instancia familiar para un proxy**, or run:

```bash
bash scripts/setup_nas.sh --start-family-api
```

The command requires an existing SQLite index with at least one successful scan. If the first scan is still pending, choose **Reanudar la indexación** in the guided menu. If a later scan failed, the listener can start with the last successful index. The listener trusts HTTPS forwarding from a proxy on the same host and runs in the foreground. Stop it with Ctrl+C and run the same command to restart it. The private API can keep running on its own port. Use a port that is also different from the private dashboard's port.

In a second terminal, choose **Comprobar la instancia familiar para un proxy** in the menu, or run this command before connecting the HTTPS proxy:

```bash
.venv/bin/python scripts/check_setup.py --family-port
```

The check uses loopback only. It simulates an HTTPS request from the proxy and checks that the listener rejects anonymous archive access and API token authentication. If the check reports a problem, correct the port, the listener mode or the proxy trust setting and run it again. Once the proxy is connected, use **Check address** in Android to test the family's actual HTTPS address.

Point the HTTPS proxy at this listener. Pair Android or the family web with an invitation from the private dashboard. The family listener accepts these sessions and existing individual album links. API tokens keep working on the private API. When thumbnails are enabled, each listener uses its own cache with the configured size limit.

Provider documentation reviewed on December 8, 2026.

| Route | Setup and cost | HTTPS and operator controls |
| --- | --- | --- |
| Tailscale Serve | Private baseline. The owner and participating devices use a tailnet with HTTPS enabled. The Personal plan includes up to six users. [Serve](https://tailscale.com/docs/features/tailscale-serve) · [Personal plan](https://tailscale.com/pricing) | The node serves HTTPS to authorized tailnet clients. Inspect, turn off or remove the Serve configuration locally. [CLI](https://tailscale.com/docs/reference/tailscale-cli/serve) |
| Tailscale Funnel | First candidate for a trial. The owner uses a tailnet with MagicDNS, HTTPS and Funnel permission. The family uses a `ts.net` address without a provider account. Funnel is in beta, available on all plans and has bandwidth limits. [Funnel](https://tailscale.com/docs/features/tailscale-funnel) | TLS terminates on the serving node. The relays carry encrypted traffic. Inspect the exact route with `status` and turn it off with `off`. [CLI](https://tailscale.com/docs/reference/tailscale-cli/funnel) |
| Cloudflare Tunnel | Alternative for a custom hostname. The owner needs a Cloudflare account, a domain on Cloudflare and an outbound `cloudflared` connector. Tunnel is available across plans. Domain registration and terms for large media transfers can affect cost. [Setup](https://developers.cloudflare.com/tunnel/get-started/) · [Routing](https://developers.cloudflare.com/tunnel/concepts/routing/) | HTTPS terminates at the Cloudflare edge for a proxied hostname. Test that the family API stays uncached under the chosen rules. Rollback removes the published route and its DNS mapping, and stops a dedicated connector. [TLS](https://developers.cloudflare.com/ssl/origin-configuration/ssl-modes/full/) · [Cache behavior](https://developers.cloudflare.com/cache/concepts/default-cache-behavior/) |

Keep the private route as the default. The loopback test covers the shared API from an HTTPS client. Provider behavior, Android recovery after a network change and the owner dashboard controls still need their own checks. A public provider trial requires separate approval and a disposable synthetic service.
