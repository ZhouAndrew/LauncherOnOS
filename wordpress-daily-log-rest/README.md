# LauncherOnOS Daily Log REST

This WordPress plugin authorizes other programs to read and append to today's bound diary. WordPress supplies the HTTPS endpoint and validates Application Passwords. No separate daemon is required.

## Install and authorize

Copy `launcheronos-daily-log.php` to `wp-content/plugins/launcheronos-daily-log/launcheronos-daily-log.php`, then activate **LauncherOnOS Daily Log REST** under **Plugins**. To use WP-CLI with an existing install, run the following setup on the WordPress server under the site's usual WP-CLI account:

```bash
wp_daily() { /usr/local/bin/wp --path=/var/www/html/wordpress "$@"; }

# Create a dedicated Subscriber, if it does not already exist.
wp_daily user get diary-client --field=ID >/dev/null 2>&1 ||
  wp_daily user create diary-client diary-client@example.invalid --role=subscriber

# Grant read access. Grant the second capability to clients that may write.
wp_daily user add-cap diary-client launcheronos_diary_read
wp_daily user add-cap diary-client launcheronos_diary_append

# Save this password in the client. WordPress displays it once.
wp_daily user application-password create diary-client 'Daily Log client' --porcelain
```

Use a separate Subscriber for each client or permission set. The custom capabilities grant access to this plugin's API. A Subscriber has no standard post editing or media upload privileges. Remove the append capability for a read-only client. Revoke an application's password from the user profile when decommissioning it. The endpoint requires an HTTPS request that WordPress recognizes as HTTPS and authenticates using the Application Password.

## Bind today's post

Open the intended diary in the WordPress editor and confirm its `post=...` ID. Bind this numeric ID on the server:

```bash
/usr/local/bin/wp --path=/var/www/html/wordpress launcheronos-diary bind 12345
```

Replace `12345` with the confirmed ID. The command requires an unprotected, published ordinary post whose publication date matches today in **WordPress Settings → General → Timezone**. The binding is stored on the server. Titles, categories and slugs do not determine the target. An existing binding can only be changed explicitly with `--replace`.

Run the bind command for each new daily post. A daily-post creation script can call this command with the ID WordPress returns when it creates the post. With no binding the API returns `404`.

## REST calls

The example uses curl's password prompt. For an unattended client, pass the credentials from its secret store over HTTPS. Keep TLS certificate verification enabled.

```bash
diary='https://andrew.local/wp-json/launcheronos/v1/daily-log/today'

# Get the site's current date, bound post ID, raw Gutenberg content and permalink.
curl --fail-with-body --user diary-client "$diary"

# Replace the date and post ID below with the values returned by GET.
curl --fail-with-body --user diary-client \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: text-entry-001' \
  --data '{"date":"2026-11-29","post_id":12345,"text":"Finished reviewing the notes."}' \
  "$diary"

curl --fail-with-body --user diary-client \
  -H 'Idempotency-Key: media-entry-001' \
  -F 'date=2026-11-29' -F 'post_id=12345' -F 'file=@./example.mp4' \
  "$diary/media"
```

| Endpoint | Effect |
| --- | --- |
| `GET /daily-log/today` | Read the published diary bound for the WordPress site's current date. |
| `POST /daily-log/today` | Append a plain-text paragraph, preserving existing Gutenberg content. |
| `POST /daily-log/today/media` | Upload one JPEG, PNG, GIF, WebP, AVIF, MP4, WebM, MOV or PDF and attach it to the bound diary. Images and videos become inline Gutenberg blocks. PDFs become links. The response includes `media_id` and `url`. |

Writes require the date and post ID returned by GET. If midnight passes or the binding changes, the request fails with `409`. Each new entry needs its own `Idempotency-Key`. On timeout, resend the same input and key. A repeated media request can reuse a verified attachment if the original upload succeeded but the diary append did not. The site and PHP upload limits apply, capped at 100 MiB per request. WordPress and the browser determine format and playback compatibility.

Writes through this plugin are serialized using a MySQL/MariaDB advisory lock. The final content update checks the original database contents and verifies the saved block by reading back. Gutenberg and existing scripts can still save the article on their own. Writers using an independent full-content save can overwrite changes after this plugin has finished, so coordinate writes through this API when several programs target the same log.
