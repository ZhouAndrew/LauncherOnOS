<?php
/**
 * Plugin Name: LauncherOnOS Daily Log REST
 * Description: Authenticated access to the site's bound daily WordPress log.
 * Version: 1.0.3
 * Requires at least: 6.0
 * Requires PHP: 7.4
 */

namespace LauncherOnOS\DailyLog;

defined('ABSPATH') || exit;

const READ_CAP = 'launcheronos_diary_read';
const APPEND_CAP = 'launcheronos_diary_append';
const MAX_MEDIA_BYTES = 100 * 1024 * 1024;

add_action('rest_api_init', static function () {
    register_rest_route('launcheronos/v1', '/daily-log/today', [
        [
            'methods' => 'GET',
            'callback' => __NAMESPACE__ . '\\read_today',
            'permission_callback' => __NAMESPACE__ . '\\permission',
        ],
        [
            'methods' => 'POST',
            'callback' => __NAMESPACE__ . '\\append_today',
            'permission_callback' => __NAMESPACE__ . '\\permission',
        ],
    ]);
    register_rest_route('launcheronos/v1', '/daily-log/today/media', [
        'methods' => 'POST',
        'callback' => __NAMESPACE__ . '\\upload_today',
        'permission_callback' => __NAMESPACE__ . '\\permission',
    ]);
});

final class Authentication
{
    private static $applicationUserId = 0;

    public static function recordApplicationPassword($user): void
    {
        self::$applicationUserId = (int) $user->ID;
    }

    public static function isApplicationUser(int $userId): bool
    {
        return $userId > 0 && self::$applicationUserId === $userId;
    }
}

add_action('application_password_did_authenticate', [Authentication::class, 'recordApplicationPassword']);

function error(string $code, string $message, int $status): \WP_Error
{
    return new \WP_Error('launcheronos_diary_' . $code, $message, ['status' => $status]);
}

function permission(\WP_REST_Request $request)
{
    if (!is_ssl()) {
        return error('https_required', 'HTTPS is required.', 403);
    }

    if (!Authentication::isApplicationUser(get_current_user_id())) {
        return error('authentication_required', 'A WordPress application password is required.', 401);
    }

    if (!current_user_can(READ_CAP) || ($request->get_method() === 'POST' && !current_user_can(APPEND_CAP))) {
        return error('forbidden', 'This account is not authorized for this diary operation.', 403);
    }

    return true;
}

function binding_key(string $date): string
{
    return 'launcheronos_daily_log_' . $date;
}

/** Read directly from the posts table for concurrency checks and read-back verification. */
function load_post(int $postId, string $date)
{
    global $wpdb;

    $post = $wpdb->get_row($wpdb->prepare(
        "SELECT ID, post_date, post_type, post_status, post_password, post_title, post_content
         FROM {$wpdb->posts} WHERE ID = %d",
        $postId
    ));

    if ($wpdb->last_error !== '') {
        return error('database_read', 'Could not read the bound diary.', 503);
    }

    if (!$post || $post->post_type !== 'post' || $post->post_status !== 'publish' || $post->post_password !== ''
        || diary_title_rank($post->post_title, $date) === 0) {
        return error('invalid_binding', 'The diary must be a published, unprotected post with a title matching this date.', 409);
    }

    return $post;
}

function diary_title_rank(string $title, string $date): int
{
    $day = \DateTimeImmutable::createFromFormat('!Y-m-d', $date, new \DateTimeZone('UTC'));
    if (!$day || $day->format('Y-m-d') !== $date) {
        return 0;
    }
    $decoded = html_entity_decode($title, ENT_QUOTES | ENT_HTML5, 'UTF-8');
    $normalized = strtolower(trim(preg_replace('/[\s\p{Z}]+/u', ' ', strip_tags($decoded)) ?? ''));
    if (preg_match('/(?<![a-z0-9])anki/', $normalized)) {
        return 0;
    }
    if ($normalized === $date) {
        return 3;
    }

    $month = '(?:' . strtolower($day->format('F')) . '|' . strtolower($day->format('M')) . ')';
    $standard = $month . ' 0?' . $day->format('j') . ' ' . strtolower($day->format('l')) .
        ' ' . $day->format('Y');
    if (preg_match('/^' . $standard . '$/D', $normalized)) {
        return 2;
    }

    $iso = preg_quote($date, '/');
    return preg_match('/(?<![a-z0-9])(?:' . $iso . '|' . $standard . ')(?![a-z0-9])/D', $normalized) ? 1 : 0;
}

function bound_post(string $date)
{
    global $wpdb;
    $posts = $wpdb->get_results($wpdb->prepare(
        "SELECT ID, post_title FROM {$wpdb->posts}
         WHERE post_type = 'post' AND post_status = 'publish' AND post_password = ''
           AND post_title LIKE %s",
        '%' . $wpdb->esc_like(substr($date, 0, 4)) . '%'
    ));
    if ($wpdb->last_error !== '') {
        return error('database_read', 'Could not search diary titles.', 503);
    }

    $best = 0;
    $matches = [];
    foreach ($posts as $post) {
        $rank = diary_title_rank($post->post_title, $date);
        if ($rank <= 0 || $rank < $best) {
            continue;
        }
        if ($rank > $best) {
            $best = $rank;
            $matches = [];
        }
        $matches[] = (int) $post->ID;
    }
    if (!$matches) {
        return error('unbound', 'No eligible diary title matches ' . $date . '.', 404);
    }
    if (count($matches) === 1) {
        return load_post($matches[0], $date);
    }

    $explicit = (int) get_option(binding_key($date), 0);
    if (in_array($explicit, $matches, true)) {
        return load_post($explicit, $date);
    }

    sort($matches, SORT_NUMERIC);
    return error('ambiguous_title', 'Multiple diary titles match equally well for ' .
        $date . '. Candidate post IDs: ' . implode(', ', $matches) . '.', 409);
}

function success(array $data): \WP_REST_Response
{
    $response = new \WP_REST_Response($data);
    $response->header('Cache-Control', 'private, no-store');
    return $response;
}

function read_today()
{
    $date = current_datetime()->format('Y-m-d');
    $post = bound_post($date);
    if (is_wp_error($post)) {
        return $post;
    }

    return success([
        'date' => $date,
        'post_id' => (int) $post->ID,
        'title' => $post->post_title,
        'content' => $post->post_content,
        'url' => get_permalink((int) $post->ID),
        'task_plan_upsert' => 1,
        'task_plan_blocks' => 1,
    ]);
}

function with_date_lock(string $date, callable $operation)
{
    global $wpdb;

    $lock = hash('sha256', DB_NAME . ':' . $wpdb->options . ':launcheronos-daily-log:' . $date);
    if ((string) $wpdb->get_var($wpdb->prepare('SELECT GET_LOCK(%s, 3)', $lock)) !== '1') {
        return error('busy', 'The diary is busy. Retry the same request.', 503);
    }

    try {
        return $operation();
    } finally {
        $wpdb->get_var($wpdb->prepare('SELECT RELEASE_LOCK(%s)', $lock));
    }
}

function append_today(\WP_REST_Request $request)
{
    $body = $request->get_json_params();
    $text = $body['text'] ?? null;
    if (!is_string($text) || trim($text) === '' || strlen($text) > 65536
        || strpos($text, "\0") !== false) {
        return error('invalid_text', 'Supply nonempty text of up to 64 KiB.', 400);
    }

    // Each line is text and cannot introduce a tag or a Gutenberg delimiter.
    $lines = preg_split('/\r\n|\r|\n/', $text);
    $escaped = array_map(
        static function (string $line): string {
            return htmlspecialchars($line, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
        },
        $lines
    );
    $block = "<!-- wp:paragraph -->\n<p>" . implode('<br>', $escaped) . "</p>\n<!-- /wp:paragraph -->";

    $revision = $body['slot_revision'] ?? null;
    if ($revision !== null && ($body['slot_blocks'] ?? false) === true) {
        if (count($escaped) > 2 || $text !== implode("\n", $lines)) {
            return error('invalid_slot', 'Expected one or two task plan paragraphs.', 400);
        }
        $paragraphs = array_map(static function (string $line): string {
            return "<!-- wp:paragraph -->\n<p>" . $line . "</p>\n<!-- /wp:paragraph -->";
        }, $escaped);
        $block = implode("\n<!-- launcheronos-plan-decision -->\n", $paragraphs);
    }
    $legacy = $body['legacy_archive_ids'] ?? [];
    if (array_key_exists('slot_revision', $body)) {
        if (!is_string($revision) || !preg_match('/\A[0-3]-[0-9]{12}-[A-Za-z0-9._-]{1,100}\z/', $revision)
            || !preg_match('/\Atask-slot-[a-f0-9]{64}\z/', (string) $request->get_header('Idempotency-Key'))
            || !is_array($legacy) || count($legacy) > 500) {
            return error('invalid_slot', 'Invalid task plan slot.', 400);
        }
        foreach ($legacy as $id) {
            if (!is_string($id) || !preg_match('/\A[A-Za-z0-9._-]{1,100}\z/', $id)) {
                return error('invalid_slot', 'Invalid task plan archive ID.', 400);
            }
        }
    }

    return write_today($request, $body, static function ($post, $date, $key) use ($text, $block, $revision, $legacy) {
        $digest = hash('sha256', 'text:' . $text);
        if ($revision !== null) {
            $oldKeys = array_map(static function ($id) {
                return hash('sha256', get_current_user_id() . ':task-plan-' . $id);
            }, $legacy);
            return upsert_plan_slot($post, $date, $key, $revision, $digest, $block, $oldKeys);
        }
        return append_block($post, $date, $key, $digest, $block);
    });
}

function write_today(\WP_REST_Request $request, array $body, callable $operation)
{
    $date = current_datetime()->format('Y-m-d');
    $key = (string) $request->get_header('Idempotency-Key');
    $target = $body['post_id'] ?? null;
    $postId = (is_int($target) || is_string($target))
        ? filter_var($target, FILTER_VALIDATE_INT, ['options' => ['min_range' => 1]])
        : false;
    if (!isset($body['date']) || !is_string($body['date']) || !$postId
        || !preg_match('/\A[A-Za-z0-9._-]{1,128}\z/', $key)) {
        return error('invalid_request', 'Supply date, numeric post_id and an Idempotency-Key.', 400);
    }

    if ($body['date'] !== $date) {
        return error('date_changed', 'The requested date is no longer today.', 409);
    }

    return with_date_lock($date, static function () use ($postId, $date, $key, $operation) {
        if (current_datetime()->format('Y-m-d') !== $date) {
            return error('date_changed', 'The requested date is no longer today.', 409);
        }

        $post = bound_post($date);
        if (is_wp_error($post)) {
            return $post;
        }

        if ((int) $post->ID !== $postId) {
            return error('binding_changed', 'The bound diary has changed.', 409);
        }

        $requestHash = hash('sha256', get_current_user_id() . ':' . $key);
        return $operation($post, $date, $requestHash);
    });
}

function upload_today(\WP_REST_Request $request)
{
    $files = $request->get_file_params();
    $file = $files['file'] ?? null;
    if (!is_array($file) || ($file['error'] ?? null) !== UPLOAD_ERR_OK
        || !is_string($file['tmp_name'] ?? null) || !is_uploaded_file($file['tmp_name'])
        || !is_string($file['name'] ?? null) || !is_int($file['size'] ?? null) || $file['size'] <= 0) {
        return error('invalid_upload', 'Supply one uploaded file in the file field.', 400);
    }

    if ($file['size'] > min(MAX_MEDIA_BYTES, wp_max_upload_size())) {
        return error('media_too_large', 'The file exceeds the site or diary upload limit.', 413);
    }

    return write_today($request, $request->get_body_params(), static function ($post, $date, $key) use ($file) {
        return attach_media($post, $date, $key, $file);
    });
}

function attach_media($post, string $date, string $key, array $file)
{
    global $wpdb;

    $mimes = [
        'jpg|jpeg|jpe' => 'image/jpeg', 'png' => 'image/png', 'gif' => 'image/gif',
        'webp' => 'image/webp', 'avif' => 'image/avif', 'mp4' => 'video/mp4',
        'webm' => 'video/webm', 'mov' => 'video/quicktime', 'pdf' => 'application/pdf',
    ];
    $type = wp_check_filetype_and_ext($file['tmp_name'], $file['name'], $mimes);
    if (empty($type['type'])) {
        return error('unsupported_media', 'Upload a supported image, video or PDF.', 415);
    }

    $fileHash = hash_file('sha256', $file['tmp_name']);
    if ($fileHash === false) {
        return error('upload_read_failed', 'Could not read the uploaded file.', 503);
    }

    $digest = hash('sha256', 'media:' . $fileHash . ':' . $file['name']);
    $marker = '<!-- launcheronos-diary:' . $key . ':';
    if (strpos($post->post_content, $marker) !== false
        && strpos($post->post_content, $marker . $digest . ' -->') === false) {
        return error('idempotency_conflict', 'The key was already used for a different operation.', 409);
    }

    $postId = (int) $post->ID;
    $slug = 'launcheronos-diary-' . $postId . '-' . $key;
    $attachment = $wpdb->get_row($wpdb->prepare(
        "SELECT ID, post_parent, post_content_filtered FROM {$wpdb->posts}
         WHERE post_type = 'attachment' AND post_name = %s",
        $slug
    ));
    if ($wpdb->last_error !== '') {
        return error('database_read', 'Could not look up the attachment.', 503);
    }

    if ($attachment) {
        if ((int) $attachment->post_parent !== $postId || $attachment->post_content_filtered !== $digest) {
            return error('idempotency_conflict', 'The key belongs to a different upload.', 409);
        }
        $mediaId = (int) $attachment->ID;
    } else {
        if (strpos($post->post_content, $marker) !== false) {
            return error('attachment_missing', 'The previously inserted attachment is missing.', 409);
        }

        require_once ABSPATH . 'wp-admin/includes/file.php';
        require_once ABSPATH . 'wp-admin/includes/media.php';
        require_once ABSPATH . 'wp-admin/includes/image.php';
        add_filter('big_image_size_threshold', '__return_false');
        try {
            $mediaId = media_handle_upload('file', $postId, [
                'post_name' => $slug,
                'post_content_filtered' => $digest,
            ], ['test_form' => false, 'mimes' => $mimes]);
        } finally {
            remove_filter('big_image_size_threshold', '__return_false');
        }
        if (is_wp_error($mediaId)) {
            return error('upload_failed', 'WordPress could not save the uploaded file.', 422);
        }
    }

    clean_post_cache($mediaId);
    $media = get_post($mediaId);
    $url = wp_get_attachment_url($mediaId);
    if (!$media || (int) $media->post_parent !== $postId || $media->post_name !== $slug
        || $media->post_content_filtered !== $digest || !$url) {
        return error('attachment_verification_failed', 'Could not verify the saved attachment.', 503);
    }

    $source = esc_url($url, ['http', 'https']);
    if ($source === '') {
        return error('attachment_url_invalid', 'WordPress did not return a usable attachment URL.', 503);
    }

    if (strpos($media->post_mime_type, 'image/') === 0) {
        $block = "<!-- wp:image {\"id\":{$mediaId}} -->\n"
            . "<figure class=\"wp-block-image\"><img src=\"{$source}\" alt=\"\" class=\"wp-image-{$mediaId}\"/>"
            . "</figure>\n<!-- /wp:image -->";
    } elseif (strpos($media->post_mime_type, 'video/') === 0) {
        $block = "<!-- wp:video {\"id\":{$mediaId}} -->\n"
            . "<figure class=\"wp-block-video\"><video controls src=\"{$source}\"></video>"
            . "</figure>\n<!-- /wp:video -->";
    } else {
        $label = esc_html(wp_basename($file['name']));
        $block = "<!-- wp:paragraph -->\n<p><a href=\"{$source}\">{$label}</a></p>\n<!-- /wp:paragraph -->";
    }

    return append_block($post, $date, $key, $digest, $block, ['media_id' => $mediaId, 'url' => $url]);
}

function upsert_plan_slot($post, string $date, string $key, string $revision, string $digest, string $block, array $oldKeys)
{
    $content = $post->post_content;
    $prefix = 'launcheronos-plan-slot:' . $key . ':';
    $marker = '<!-- ' . $prefix . $revision . ':' . $digest . ' -->';
    $entry = $marker . "\n" . $block;
    $result = ['date' => $date, 'post_id' => (int) $post->ID, 'duplicate' => false, 'task_plan_upsert' => 1];
    $ranges = [];
    $ownedMarkers = [$prefix => true];
    foreach ($oldKeys as $oldKey) {
        $ownedMarkers['launcheronos-diary:' . $oldKey . ':'] = false;
    }
    $current = null;
    foreach ($ownedMarkers as $owned => $canonical) {
        // Match only a marked, unedited text block. Gutenberg can wrap a bare comment in a paragraph.
        $tag = '<!-- ' . preg_quote($owned, '~') .
            ($canonical ? '(?<revision>[0-3]-[0-9]{12}-[A-Za-z0-9._-]{1,100}):' : '') .
            '(?<digest>[a-f0-9]{64}) -->';
        $pattern = '~(?<wrapper><p>)?' . $tag . '(?(wrapper)</p>)\s*<!-- wp:paragraph -->\s*<p>' .
            '(?<text>(?:[^<]|<br\s*/?>)*)</p>\s*<!-- /wp:paragraph -->' .
            ($canonical ? '(?:\s*<!-- launcheronos-plan-decision -->\s*<!-- wp:paragraph -->\s*<p>' .
                '(?<decision>[^<]*)</p>\s*<!-- /wp:paragraph -->)?' : '') . '~i';
        preg_match_all($pattern, $content, $found, PREG_SET_ORDER | PREG_OFFSET_CAPTURE);
        if (count($found) !== substr_count($content, '<!-- ' . $owned) || ($canonical && count($found) > 1)) {
            return error('slot_modified', 'A marked task plan paragraph was edited.', 409);
        }
        foreach ($found as $match) {
            $plain = html_entity_decode(preg_replace('~<br\s*/?>~i', "\n", $match['text'][0]), ENT_QUOTES | ENT_HTML5, 'UTF-8');
            if (isset($match['decision'])) {
                $plain .= "\n" . html_entity_decode($match['decision'][0], ENT_QUOTES | ENT_HTML5, 'UTF-8');
            }
            if (!hash_equals($match['digest'][0], hash('sha256', 'text:' . $plain))) {
                return error('slot_modified', 'A marked task plan paragraph was edited.', 409);
            }
            $ranges[$match[0][1]] = strlen($match[0][0]);
            if ($canonical) {
                $current = $match;
            }
        }
    }

    if ($current && strcmp($current['revision'][0], $revision) >= 0) {
        if ($current['revision'][0] === $revision && $current['digest'][0] !== $digest) {
            return error('idempotency_conflict', 'The slot revision was already used for different text.', 409);
        }
        $entry = $current[0][0];
    }
    if ($ranges) {
        // Keep the entry in the original position and leave all unrelated bytes in place.
        $anchor = $current ? $current[0][1] : min(array_keys($ranges));
        krsort($ranges);
        foreach ($ranges as $offset => $length) {
            $content = substr_replace($content, $offset === $anchor ? $entry : '', $offset, $length);
        }
    } else {
        $content .= "\n\n" . $entry;
    }
    if ($content === $post->post_content) {
        $result['duplicate'] = true;
        return success($result);
    }
    return save_diary_content($post, $date, $content, $result);
}

function append_block($post, string $date, string $key, string $digest, string $block, array $details = [])
{
    $postId = (int) $post->ID;
    $prefix = '<!-- launcheronos-diary:' . $key . ':';
    $marker = $prefix . $digest . ' -->';
    $result = ['date' => $date, 'post_id' => $postId, 'duplicate' => false] + $details;

    if (strpos($post->post_content, $prefix) !== false) {
        if (strpos($post->post_content, $marker) === false) {
            return error('idempotency_conflict', 'The key was already used for different text.', 409);
        }

        $result['duplicate'] = true;
        return success($result);
    }

    $entry = $marker . "\n" . $block;
    $content = $post->post_content . "\n\n" . $entry;
    return save_diary_content($post, $date, $content, $result, $entry);
}

function save_diary_content($post, string $date, string $content, array $result, string $appended = '')
{
    global $wpdb;
    $postId = (int) $post->ID;
    if (current_datetime()->format('Y-m-d') !== $date) {
        return error('date_changed', 'The requested date is no longer today.', 409);
    }

    // Change just the content and modification times, and reject a stale snapshot.
    $now = current_datetime();
    $changed = $wpdb->query($wpdb->prepare(
        "UPDATE {$wpdb->posts}
         SET post_content = %s, post_modified = %s, post_modified_gmt = %s
         WHERE ID = %d AND post_type = 'post' AND post_status = 'publish' AND post_password = '' AND BINARY post_title = BINARY %s
           AND BINARY post_content = BINARY %s",
        $content,
        $now->format('Y-m-d H:i:s'),
        $now->setTimezone(new \DateTimeZone('UTC'))->format('Y-m-d H:i:s'),
        $postId,
        $post->post_title,
        $post->post_content
    ));

    if ($changed === false) {
        return error('write_failed', 'The diary update failed. Retry with the same key.', 503);
    }

    if ($changed !== 1) {
        return error('stale_post', 'The diary changed during the update. Retry with the same key.', 409);
    }

    clean_post_cache($postId);
    $saved = load_post($postId, $date);
    if (is_wp_error($saved) || ($appended === '' ? $saved->post_content !== $content
        : strpos($saved->post_content, $appended) === false)) {
        return error('verification_failed', 'The write could not be verified. Retry with the same key.', 503);
    }

    wp_save_post_revision($postId);
    return success($result);
}

function bind_post(int $postId, bool $replace)
{
    $date = current_datetime()->format('Y-m-d');
    return with_date_lock($date, static function () use ($date, $postId, $replace) {
        $post = load_post($postId, $date);
        if (is_wp_error($post)) {
            return $post;
        }

        $key = binding_key($date);
        $existing = (int) get_option($key, 0);
        if ($existing > 0 && $existing !== $postId && !$replace) {
            return error('already_bound', 'This date is already bound. Use --replace to change it.', 409);
        }

        if ($existing !== $postId && !update_option($key, $postId, false)) {
            return error('binding_failed', 'Could not save the diary binding.', 503);
        }

        return $date;
    });
}

if (defined('WP_CLI') && WP_CLI) {
    \WP_CLI::add_command('launcheronos-diary bind', static function ($args, $assoc) {
        $postId = filter_var($args[0], FILTER_VALIDATE_INT, ['options' => ['min_range' => 1]]);
        if ($postId === false) {
            \WP_CLI::error('Supply a positive WordPress post ID.');
            return;
        }

        $date = bind_post($postId, isset($assoc['replace']));
        if (is_wp_error($date)) {
            \WP_CLI::error($date->get_error_message());
            return;
        }

        \WP_CLI::success("Bound diary {$date} to WordPress post {$postId}.");
    }, [
        'shortdesc' => 'Select a matching published diary to resolve a title tie for today.',
        'synopsis' => '<post-id> [--replace]',
    ]);
}
