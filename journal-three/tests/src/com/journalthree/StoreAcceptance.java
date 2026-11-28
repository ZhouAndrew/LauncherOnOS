package com.journalthree;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.IntentFilter;
import android.net.Uri;
import android.view.accessibility.AccessibilityNodeInfo;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.pdf.PdfRenderer;
import android.os.ParcelFileDescriptor;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import android.widget.ScrollView;
import android.database.SQLException;
import android.database.sqlite.SQLiteDatabase;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.widget.VideoView;

import java.io.File;
import java.io.OutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.List;
import java.util.UUID;
import java.util.zip.ZipFile;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.BooleanSupplier;

public final class StoreAcceptance extends Instrumentation {
    private boolean testCurrentLocation;
    @Override public void onCreate(Bundle arguments) {
        super.onCreate(arguments);
        testCurrentLocation = arguments != null && "true".equals(arguments.getString("testCurrentLocation"));
        start();
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            verify(getTargetContext());
            verifyEditor(getTargetContext());
            verifyPlayback(getTargetContext());
            verifyPhotoAndExport(getTargetContext());
            verifyNewAttachments(getTargetContext());
            verifyJournalMode(getTargetContext());
            result.putString("stream", "\nPASS: SQLite create, legacy migration, ordered blocks, "
                + "search, edits, folders, trash, reopen and rollback\n"
                + "PASS: continuous editor, cross-media selection and replacement, SQLite readback\n"
                + "PASS: tapped in-body H.264 MP4, playback centered, advanced and returned to the note\n"
                + "PASS: JPEG rendered in the editor, paginated PDF, original attachment bytes\n"
                + "PASS: oversized previews are sampled, offscreen photos load on scroll, and HTML ZIP streams\n"
                + "PASS: system file picker result, inline open, SQLite and original ZIP bytes\n"
                + "PASS: clipboard coordinate preview, system map share and timed journal editing\n"
                + (testCurrentLocation ? "PASS: system GPS fix, inline map, and SQLite readback\n" : ""));
            finish(Activity.RESULT_OK, result);
        } catch (Throwable error) {
            result.putString("stream", android.util.Log.getStackTraceString(error));
            finish(Activity.RESULT_CANCELED, result);
        }
    }

    private void verifyEditor(Context context) throws Exception {
        Intent launch = new Intent(context, JournalActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        Activity activity = startActivitySync(launch);
        String title = "Editor acceptance " + UUID.randomUUID();
        runOnMainSync(() -> {
            View root = activity.findViewById(android.R.id.content);
            button(root, "新建备忘录").performClick();
            NoteEditor field = editor(root);
            require(field != null, "one editor after tapping new note");
            field.getText().append(title + "\nBeforeAfter");
            JournalStore.Block photo = new JournalStore.Block("image", "acceptance photo");
            photo.file = "acceptance.png";
            field.insertMedia(photo, field.length() - "After".length());
            JournalStore.Block video = new JournalStore.Block("video", "acceptance video");
            video.file = "acceptance.mp4";
            field.insertMedia(video, field.getSelectionEnd());
            int first = title.length() + 1;
            field.setSelection(first, field.length());
            require(field.getSelectionStart() == first && field.getSelectionEnd() == field.length(),
                "one native range across both attachments");
            List<JournalStore.Block> blocks = field.blocks();
            require(blocks.size() == 4 && blocks.get(1).file.equals(photo.file)
                && blocks.get(2).file.equals(video.file) && blocks.get(3).text.equals("After"),
                "insert at caret in visible editor");
            button(root, "完成").performClick();
        });
        waitForIdleSync();
        String id;
        try (JournalStore store = new JournalStore(context.getFilesDir())) {
            id = store.list("", title).get(0).id;
            require(store.find(id).blocks.size() == 4, "Done saves ordered attachments to SQLite");
        }
        runOnMainSync(() -> {
            View root = activity.findViewById(android.R.id.content);
            button(root, "列表").performClick();
        });
        waitForIdleSync();
        runOnMainSync(() -> {
            View root = activity.findViewById(android.R.id.content);
            View titleView = button(root, title);
            ((View) titleView.getParent()).performClick();
            NoteEditor field = editor(root);
            require(field != null && field.blocks().size() == 4, "open mixed note from actual list");
            field.setSelection(title.length() + 1, field.length());
            field.getText().replace(field.getSelectionStart(), field.getSelectionEnd(), "Replacement");
            require(field.blocks().size() == 1 && field.blocks().get(0).text.endsWith("Replacement"),
                "replacing range removes both attachment tokens");
            button(root, "完成").performClick();
            activity.finish();
        });
        waitForIdleSync();
        try (JournalStore store = new JournalStore(context.getFilesDir())) {
            JournalStore.Note saved = store.find(id);
            require(saved.blocks.size() == 1 && saved.blocks.get(0).text.equals(title + "\nReplacement"),
                "replacement survives close and SQLite reopen");
            store.deleteNote(id);
        }
    }

    private void verifyJournalMode(Context context) throws Exception {
        require(Coordinates.parse("-31.95，115.86").toString().equals("-31.950000,115.860000"), "plain coordinates");
        require(Coordinates.parse(" 91, 10 ") == null && Coordinates.parse("ordinary note") == null,
            "invalid latitude and regular prose are ignored");
        require(Coordinates.parse("https://www.openstreetmap.org/#map=13/-31.95/115.86") != null, "OSM link");
        require(Coordinates.parse("geo:0,0?q=-31.95%2C115.86") != null, "Android geo link");
        require(Coordinates.parse("https://www.google.com/maps/place/pin/@0,0,10z/data=!3d-31.92!4d115.89")
            .toString().equals("-31.920000,115.890000"), "pin coordinates take precedence over the camera center");
        require(Coordinates.parse("https://example.org/?q=10,20") == null, "unrelated links are ignored");
        require(Coordinates.attachmentValue("Dropped pin\nhttps://maps.app.goo.gl/fixture")
            .equals("https://maps.app.goo.gl/fixture"), "opaque share link is kept without guessing");
        String body = "Acceptance journal " + UUID.randomUUID();
        Intent launch = new Intent(context, JournalActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        Activity activity = startActivitySync(launch);
        View root = activity.findViewById(android.R.id.content);
        ClipboardManager clipboard = activity.getSystemService(ClipboardManager.class);
        String title;
        try {
            runOnMainSync(() -> {
                button(root, "进入日志").performClick();
                button(root, "写当前时间日志").performClick();
                NoteEditor field = editor(root);
                require(field.getSelectionStart() == field.length(), "cursor follows the generated timestamp");
                clipboard.setPrimaryClip(ClipData.newPlainText("coordinate test", "-31.95,115.86"));
            });
            awaitUi(() -> {
                View action = labelledView(root, "预览剪贴板坐标");
                return action != null && action.isShown();
            }, "foreground clipboard reveals a coordinate preview action");
            runOnMainSync(() -> button(root, "预览剪贴板坐标").performClick());
            clickDialogItem("用系统地图选点");
            clickDialogItem("打开系统地图");
            clickDialogItem("选择偏移后的地图点");
            clickDialogItem("日志三号 预览");
            clickDialogItem("插入位置");
            awaitUi(() -> editor(root).blocks().stream().anyMatch(JournalStore.Block::location),
                "the Android geo handler shares a manually selected pin back to the active entry");
            String[] timestamp = new String[1];
            runOnMainSync(() -> {
                NoteEditor field = editor(root);
                timestamp[0] = field.blocks().get(0).text.trim();
                require(timestamp[0].matches("\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}"), "automatic timestamp");
                field.getText().append("\n" + body);
                button(root, "完成").performClick();
            });
            title = timestamp[0];
            awaitUi(() -> labelledView(root, title) != null, "done goes back to the timestamped journal list");
            runOnMainSync(() -> {
                View item = button(root, title);
                ((View) item.getParent()).performClick();
                require(editor(root).getText().toString().contains(body), "selecting an older entry reopens that entry");
                editor(root).getText().append(" edited");
                button(root, "完成").performClick();
            });
            try (JournalStore store = new JournalStore(context.getFilesDir())) {
                JournalStore.Note entry = store.find(store.list(JournalStore.JOURNAL, body).get(0).id);
                require(entry.body().contains(body + " edited"), "editing changes the existing journal entry");
                require(entry.blocks.stream().anyMatch(block -> block.location() && block.text.equals("-31.920000,115.890000")),
                    "confirmed map coordinates survive SQLite readback");
                store.deleteNote(entry.id);
            }
        } finally {
            runOnMainSync(activity::finish);
            waitForIdleSync();
        }
    }

    private void verifyNewAttachments(Context context) throws Exception {
        String title = "New attachment acceptance " + UUID.randomUUID();
        String label = "原始附件.bin";
        byte[] fixture = {0, 7, 0, -1, 12};
        File media = new File(context.getFilesDir(), "media");
        File source = new File(media, UUID.randomUUID() + ".bin");
        File zip = File.createTempFile("journal-attachments-", ".zip", context.getCacheDir());
        Intent intent = new Intent(context, JournalActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        Activity activity = startActivitySync(intent);
        View root = activity.findViewById(android.R.id.content);
        IntentFilter picker = new IntentFilter(Intent.ACTION_OPEN_DOCUMENT);
        picker.addCategory(Intent.CATEGORY_OPENABLE);
        picker.addDataType("*/*");
        Uri fixtureUri = CaptureProvider.attachmentUri(context, source.getName(), label);
        ActivityMonitor filePick = addMonitor(picker,
            new ActivityResult(Activity.RESULT_OK, new Intent().setData(fixtureUri)), true);
        IntentFilter fileView = new IntentFilter(Intent.ACTION_VIEW);
        fileView.addDataScheme("content");
        fileView.addDataType("*/*");
        ActivityMonitor fileOpen = addMonitor(fileView, null, true);
        IntentFilter mapView = new IntentFilter(Intent.ACTION_VIEW);
        mapView.addDataScheme("geo");
        ActivityMonitor locationOpen = addMonitor(mapView, null, true);
        try {
            Files.write(source.toPath(), fixture);
            runOnMainSync(() -> {
                button(root, "新建备忘录").performClick();
                NoteEditor field = editor(root);
                field.getText().append(title + "\n");
                field.setSelection(field.length());
                button(root, "附件").performClick();
            });
            clickDialogItem("选择文件");
            awaitUi(() -> editor(root).blocks().stream().anyMatch(block -> "file".equals(block.kind)),
                "system file picker result inserts a file block");
            require(filePick.getHits() == 1, "file chooser uses ACTION_OPEN_DOCUMENT");

            if (testCurrentLocation) {
                runOnMainSync(() -> button(root, "附件").performClick());
                clickDialogItem("当前位置");
                awaitUi(() -> editor(root).blocks().stream().anyMatch(JournalStore.Block::location),
                    "location attachment is inserted from the Android location service");
            }

            runOnMainSync(() -> button(root, "完成").performClick());
            if (testCurrentLocation) tapAttachment(activity, root, "location");
            tapAttachment(activity, root, "file");
            require(fileOpen.getHits() == 1, "tapping the file requests an Android viewer");
            if (testCurrentLocation) require(locationOpen.getHits() == 1, "tapping the position opens a map");

            try (JournalStore store = new JournalStore(context.getFilesDir())) {
                JournalStore.Note saved = store.find(store.list("", title).get(0).id);
                JournalStore.Block attached = saved.blocks.stream().filter(x -> "file".equals(x.kind))
                    .findFirst().orElseThrow(() -> new AssertionError("file survived SQLite readback"));
                require(label.equals(attached.text), "original display name survives SQLite readback");
                require(!attached.file.equals(source.getName()), "the app keeps an independent copy");
                require(Arrays.equals(fixture, Files.readAllBytes(new File(media, attached.file).toPath())),
                    "file is copied without transformation");
                if (testCurrentLocation) {
                    JournalStore.Block location = saved.blocks.stream().filter(JournalStore.Block::location)
                        .findFirst().orElseThrow(() -> new AssertionError("location survived SQLite readback"));
                    String[] coords = location.text.split(",");
                    require(coords.length == 2 && Math.abs(Double.parseDouble(coords[0]) + 31.95) < 0.001
                        && Math.abs(Double.parseDouble(coords[1]) - 115.86) < 0.001 && location.file.isEmpty(),
                        "SQLite keeps the detected coordinates in latitude,longitude order");
                }
                try (OutputStream output = Files.newOutputStream(zip.toPath())) {
                    NoteExport.writeOriginals(saved.blocks, media, output);
                }
                try (ZipFile exported = new ZipFile(zip)) {
                    require(exported.size() == 1 && exported.getEntry(label) != null, "ZIP uses original name");
                    byte[] read = new byte[fixture.length];
                    try (java.io.DataInputStream input =
                            new java.io.DataInputStream(exported.getInputStream(exported.getEntry(label)))) {
                        input.readFully(read);
                        require(Arrays.equals(read, fixture) && input.read() == -1, "arbitrary file bytes survive ZIP");
                    }
                }
                Files.deleteIfExists(new File(media, attached.file).toPath());
                store.deleteNote(saved.id);
            }
        } finally {
            removeMonitor(filePick);
            removeMonitor(fileOpen);
            removeMonitor(locationOpen);
            runOnMainSync(activity::finish);
            waitForIdleSync();
            Files.deleteIfExists(source.toPath());
            Files.deleteIfExists(zip.toPath());
        }
    }

    private void clickDialogItem(String label) {
        long deadline = SystemClock.uptimeMillis() + 5_000;
        do {
            AccessibilityNodeInfo window = getUiAutomation().getRootInActiveWindow();
            if (window != null) {
                for (AccessibilityNodeInfo node : window.findAccessibilityNodeInfosByText(label)) {
                    if (!label.contentEquals(node.getText())) continue;
                    for (AccessibilityNodeInfo action = node; action != null; action = action.getParent()) {
                        if (action.isClickable() && action.isEnabled() && action.performAction(AccessibilityNodeInfo.ACTION_CLICK)) return;
                    }
                }
            }
            SystemClock.sleep(80);
        } while (SystemClock.uptimeMillis() < deadline);
        throw new AssertionError("Missing attachment picker action: " + label);
    }

    private void tapAttachment(Activity activity, View root, String kind) {
        awaitUi(() -> {
            NoteEditor field = editor(root);
            return Arrays.stream(field.getText().getSpans(0, field.length(), NoteEditor.MediaSpan.class))
                .anyMatch(span -> kind.equals(span.block.kind) && !span.bounds.isEmpty());
        }, "attachment is drawn before tapping: " + kind);
        runOnMainSync(() -> {
            NoteEditor field = editor(root);
            NoteEditor.MediaSpan span = Arrays.stream(
                field.getText().getSpans(0, field.length(), NoteEditor.MediaSpan.class))
                .filter(item -> kind.equals(item.block.kind)).findFirst().get();
            int[] origin = new int[2];
            field.getLocationInWindow(origin);
            float x = origin[0] + field.getTotalPaddingLeft() + span.bounds.centerX() - field.getScrollX();
            float y = origin[1] + field.getTotalPaddingTop() + span.bounds.centerY() - field.getScrollY();
            long now = SystemClock.uptimeMillis();
            MotionEvent down = MotionEvent.obtain(now, now, MotionEvent.ACTION_DOWN, x, y, 0);
            MotionEvent up = MotionEvent.obtain(now, now + 35, MotionEvent.ACTION_UP, x, y, 0);
            activity.dispatchTouchEvent(down);
            activity.dispatchTouchEvent(up);
            down.recycle();
            up.recycle();
        });
    }

    private void verifyPhotoAndExport(Context context) throws Exception {
        String title = "Photo acceptance " + UUID.randomUUID();
        String fileName = UUID.randomUUID() + ".jpg";
        File media = new File(context.getFilesDir(), "media");
        File file = new File(media, fileName);
        File offscreenFile = new File(media, UUID.randomUUID() + ".jpg");
        View[] editorScroll = new View[1];
        File pdf = File.createTempFile("journal-", ".pdf", context.getCacheDir());
        File zip = File.createTempFile("journal-", ".zip", context.getCacheDir());
        Intent launch = new Intent(context, JournalActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        Activity activity = startActivitySync(launch);
        try {
            Bitmap fixture = Bitmap.createBitmap(1600, 1200, Bitmap.Config.ARGB_8888);
            fixture.eraseColor(Color.MAGENTA);
            try (OutputStream output = Files.newOutputStream(file.toPath())) {
                require(fixture.compress(Bitmap.CompressFormat.JPEG, 90, output), "write a camera-style JPEG");
            } finally {
                fixture.recycle();
            }
            Bitmap sampled = PhotoPreview.decode(file, 640);
            require(sampled != null && Math.max(sampled.getWidth(), sampled.getHeight()) <= 640,
                "large photographs are sampled to the requested limit");
            sampled.recycle();

            JournalStore.Block photo = new JournalStore.Block("image", "拍摄照片.jpg");
            photo.file = fileName;
            JournalStore.Block second = new JournalStore.Block("image", "later photo");
            second.file = offscreenFile.getName();
            runOnMainSync(() -> {
                View root = activity.findViewById(android.R.id.content);
                button(root, "新建备忘录").performClick();
                NoteEditor field = editor(root);
                field.getText().append(title + "\n");
                field.insertMedia(photo, field.length());
                for (int line = 0; line < 80; line++) field.getText().append("\nOffscreen " + line);
                field.getText().append("\n");
                field.insertMedia(second, field.length());
                field.setSelection(0);
                editorScroll[0] = (View) field.getParent().getParent();
                button(root, "完成").performClick();
            });
            awaitPhotoPixels();
            // The second image is still absent during the first draw. An offscreen decode
            // would cache it as unavailable and it would stay blank after scrolling.
            Files.copy(file.toPath(), offscreenFile.toPath());
            runOnMainSync(() -> {
                ScrollView scroll = (ScrollView) editorScroll[0];
                scroll.scrollTo(0, scroll.getChildAt(0).getHeight());
                require(scroll.getScrollY() > scroll.getHeight(), "first photo is well offscreen");
            });
            awaitPhotoPixels();
            StringBuilder content = new StringBuilder();
            for (int index = 0; index < 110; index++) content.append("备忘录 line ").append(index).append('\n');
            List<JournalStore.Block> blocks = Arrays.asList(
                photo, new JournalStore.Block("text", content.toString()));
            try (OutputStream output = Files.newOutputStream(pdf.toPath())) {
                NoteExport.writePdf(blocks, media, output);
            }
            try (PdfRenderer rendered = new PdfRenderer(
                    ParcelFileDescriptor.open(pdf, ParcelFileDescriptor.MODE_READ_ONLY))) {
                require(rendered.getPageCount() > 1, "PDF paginates long notes");
                try (PdfRenderer.Page first = rendered.openPage(0)) {
                    Bitmap page = Bitmap.createBitmap(first.getWidth(), first.getHeight(), Bitmap.Config.ARGB_8888);
                    try {
                        first.render(page, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
                        require(containsPhotoPixels(page), "PDF embeds the photo");
                    } finally {
                        page.recycle();
                    }
                }
            }
            try (OutputStream output = Files.newOutputStream(zip.toPath())) {
                JournalActivity.writeTextArchive(output, "html", title, blocks, media);
            }
            try (ZipFile archive = new ZipFile(zip)) {
                require(archive.getEntry("media/" + fileName) != null, "HTML ZIP includes the original JPEG");
                try (InputStream input = archive.getInputStream(archive.getEntry("note.html"))) {
                    java.io.ByteArrayOutputStream document = new java.io.ByteArrayOutputStream();
                    byte[] buffer = new byte[4096];
                    int read;
                    while ((read = input.read(buffer)) != -1) document.write(buffer, 0, read);
                    String html = new String(document.toByteArray(), StandardCharsets.UTF_8);
                    require(html.contains("<img") && html.contains("备忘录 line 109")
                        && html.endsWith("</body></html>"), "HTML stream is complete and flushed before attachments");
                }
            }
            try (OutputStream output = Files.newOutputStream(zip.toPath())) {
                NoteExport.writeOriginals(blocks, media, output);
            }
            try (ZipFile archive = new ZipFile(zip)) {
                require(archive.size() == 1, "originals ZIP contains only attachments");
                try (InputStream input = archive.getInputStream(archive.getEntry(photo.text))) {
                    java.io.ByteArrayOutputStream copied = new java.io.ByteArrayOutputStream();
                    byte[] buffer = new byte[4096];
                    int read;
                    while ((read = input.read(buffer)) != -1) copied.write(buffer, 0, read);
                    require(Arrays.equals(Files.readAllBytes(file.toPath()), copied.toByteArray()),
                        "ZIP preserves original JPEG bytes");
                }
            }
        } finally {
            runOnMainSync(activity::finish);
            waitForIdleSync();
            try (JournalStore store = new JournalStore(context.getFilesDir())) {
                for (JournalStore.Summary match : store.list("", title)) store.deleteNote(match.id);
            }
            Files.deleteIfExists(file.toPath());
            Files.deleteIfExists(offscreenFile.toPath());
            Files.deleteIfExists(pdf.toPath());
            Files.deleteIfExists(zip.toPath());
        }
    }

    private void awaitPhotoPixels() {
        long deadline = SystemClock.uptimeMillis() + 10_000;
        do {
            Bitmap image = getUiAutomation().takeScreenshot();
            if (image != null) {
                try {
                    if (containsPhotoPixels(image)) return;
                } finally {
                    image.recycle();
                }
            }
            SystemClock.sleep(125);
        } while (SystemClock.uptimeMillis() < deadline);
        throw new AssertionError("JPEG appears on screen after background decoding");
    }

    private static boolean containsPhotoPixels(Bitmap image) {
        for (int y = 0; y < image.getHeight(); y += 12) {
            for (int x = 0; x < image.getWidth(); x += 12) {
                int color = image.getPixel(x, y);
                if (Color.red(color) > 220 && Color.blue(color) > 220 && Color.green(color) < 40) return true;
            }
        }
        return false;
    }

    private void verifyPlayback(Context context) throws Exception {
        String fileName = "acceptance-" + UUID.randomUUID() + ".mp4";
        File file = new File(context.getFilesDir(), "media/" + fileName);
        try (InputStream input = getContext().getAssets().open("playback.mp4")) {
            Files.copy(input, file.toPath());
        }
        Activity activity = startActivitySync(new Intent(context, JournalActivity.class)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        View root = activity.findViewById(android.R.id.content);
        String title = "Playback acceptance " + UUID.randomUUID();
        try {
            runOnMainSync(() -> {
                button(root, "新建备忘录").performClick();
                NoteEditor field = editor(root);
                field.getText().append(title + "\n");
                JournalStore.Block video = new JournalStore.Block("video", "acceptance clip");
                video.file = fileName;
                field.insertMedia(video, field.length());
                button(root, "完成").performClick();
            });
            awaitUi(() -> {
                NoteEditor field = editor(root);
                NoteEditor.MediaSpan[] spans = field.getText().getSpans(0, field.length(), NoteEditor.MediaSpan.class);
                return spans.length == 1 && !spans[0].bounds.isEmpty();
            }, "video placeholder rendered in the note");
            runOnMainSync(() -> {
                NoteEditor field = editor(root);
                NoteEditor.MediaSpan span = field.getText().getSpans(0, field.length(), NoteEditor.MediaSpan.class)[0];
                int[] screen = new int[2];
                field.getLocationOnScreen(screen);
                float x = screen[0] + field.getTotalPaddingLeft() + span.bounds.centerX();
                float y = screen[1] + field.getTotalPaddingTop() + span.bounds.centerY();
                long now = SystemClock.uptimeMillis();
                MotionEvent down = MotionEvent.obtain(now, now, MotionEvent.ACTION_DOWN, x, y, 0);
                MotionEvent up = MotionEvent.obtain(now, now + 40, MotionEvent.ACTION_UP, x, y, 0);
                activity.dispatchTouchEvent(down);
                activity.dispatchTouchEvent(up);
                down.recycle();
                up.recycle();
            });
            awaitUi(() -> {
                VideoView playing = videoView(root);
                if (playing == null || !playing.isPlaying() || playing.getCurrentPosition() < 200) return false;
                NoteEditor field = editor(root);
                NoteEditor.MediaSpan card = field.getText()
                    .getSpans(0, field.length(), NoteEditor.MediaSpan.class)[0];
                int[] editorLocation = new int[2];
                int[] videoLocation = new int[2];
                field.getLocationOnScreen(editorLocation);
                playing.getLocationOnScreen(videoLocation);
                double cardCenter = editorLocation[0] + field.getTotalPaddingLeft() + card.bounds.centerX();
                double videoCenter = videoLocation[0] + playing.getWidth() / 2.0;
                return playing.getWidth() > 0 && playing.getWidth() < card.bounds.width()
                    && Math.abs(videoCenter - cardCenter) <= 1;
            }, "inline player advances and is horizontally centered in the card");
            awaitUi(() -> videoView(root) == null && editor(root) != null,
                "completed playback returns to the video placeholder");
        } finally {
            runOnMainSync(activity::finish);
            waitForIdleSync();
            try (JournalStore store = new JournalStore(context.getFilesDir())) {
                for (JournalStore.Summary match : store.list("", title)) store.deleteNote(match.id);
            }
            Files.deleteIfExists(file.toPath());
        }
    }

    private void awaitUi(BooleanSupplier condition, String description) {
        AtomicBoolean passed = new AtomicBoolean();
        long deadline = SystemClock.uptimeMillis() + 30_000;
        do {
            runOnMainSync(() -> passed.set(condition.getAsBoolean()));
            if (passed.get()) return;
            SystemClock.sleep(80);
        } while (SystemClock.uptimeMillis() < deadline);
        throw new AssertionError(description);
    }

    private static VideoView videoView(View view) {
        if (view instanceof VideoView) return (VideoView) view;
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int index = 0; index < group.getChildCount(); index++) {
                VideoView found = videoView(group.getChildAt(index));
                if (found != null) return found;
            }
        }
        return null;
    }

    private static View button(View root, String label) {
        View found = labelledView(root, label);
        if (found == null) throw new AssertionError("Missing view: " + label);
        return found;
    }

    private static View labelledView(View view, String label) {
        if (view instanceof TextView && label.contentEquals(((TextView) view).getText())) return view;
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int index = 0; index < group.getChildCount(); index++) {
                View found = labelledView(group.getChildAt(index), label);
                if (found != null) return found;
            }
        }
        return null;
    }

    private static NoteEditor editor(View view) {
        if (view instanceof NoteEditor) return (NoteEditor) view;
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int index = 0; index < group.getChildCount(); index++) {
                NoteEditor found = editor(group.getChildAt(index));
                if (found != null) return found;
            }
        }
        return null;
    }

    private static void verify(Context context) throws Exception {
        File root = new File(context.getCacheDir(), "sql-test-" + UUID.randomUUID());
        require(root.mkdir(), "make scratch directory");
        File legacy = new File(root, "journal.json");
        File media = new File(root, "media");
        require(media.mkdir(), "make media directory");
        byte[] originalPhoto = {1, 2, 3, 4};
        Files.write(new File(media, "photo.png").toPath(), originalPhoto);
        byte[] fixture = ("{\"folders\":[{\"id\":\"notes\",\"name\":\"备忘录\"},{\"id\":\"work\",\"name\":\"工作\"}],"
            + "\"notes\":[{\"id\":\"original\",\"folder\":\"work\",\"modified\":100,\"pinned\":true,\"deleted\":false,"
            + "\"blocks\":[{\"kind\":\"text\",\"text\":\"旅行\\nBefore\"},{\"kind\":\"image\",\"text\":\"Photo\",\"file\":\"photo.png\"},"
            + "{\"kind\":\"check\",\"text\":\"After\",\"checked\":true}]}]}").getBytes(StandardCharsets.UTF_8);
        Files.write(legacy.toPath(), fixture);
        String newId;
        try (JournalStore store = new JournalStore(root)) {
            require(store.folders().size() == 2, "folder migration");
            JournalStore.Note note = store.find("original");
            require(note.pinned && note.modified == 100 && note.folder.equals("work"), "note metadata migration");
            require(note.blocks.size() == 3 && note.blocks.get(1).file.equals("photo.png")
                && note.blocks.get(2).checked, "ordered media and checklist migration");
            require(Arrays.equals(Files.readAllBytes(new File(store.media, "photo.png").toPath()), originalPhoto),
                "original media bytes");
            require(store.list("work", "旅行").get(0).title.equals("旅行"), "Chinese search and title");
            require(store.list("work", "AFTER").size() == 1 && store.list("work", "%").isEmpty(),
                "case folding and literal search");
            store.createFolder(new JournalStore.Folder("moved", "移动"));
            JournalStore.Note created = store.draft("moved");
            newId = created.id;
            created.blocks.get(0).text = "新备忘录";
            store.saveNote(created);
            store.saveNote(created);
            require(store.count("moved") == 1, "single record across repeat writes");
            note.blocks.get(0).text = "旅行修订";
            note.blocks.remove(1);
            store.saveNote(note);
            note.folder = "moved";
            note.deleted = true;
            store.saveMetadata(note);
            require(store.count("work") == 0 && store.count(JournalStore.TRASH) == 1, "move and trash");
        }
        require(Arrays.equals(Files.readAllBytes(legacy.toPath()), fixture), "legacy archive remains untouched");
        try (JournalStore store = new JournalStore(root)) {
            JournalStore.Note note = store.find("original");
            require(note.deleted && note.folder.equals("moved") && note.blocks.size() == 2
                && note.blocks.get(0).text.equals("旅行修订") && note.blocks.get(1).checked, "readback after reopen");
            note.deleted = false;
            store.saveMetadata(note);
            List<JournalStore.Summary> active = store.list("", "");
            require(active.size() == 2 && active.get(0).id.equals("original"), "restore and pin ordering");
            store.deleteNote("original");
            require(store.find("original") == null, "delete note");
            JournalStore.Note created = store.find(newId);
            created.blocks.get(0).text = "";
            store.saveNote(created);
            require(store.count("") == 0, "empty note removal");
        }
        try (SQLiteDatabase database = SQLiteDatabase.openDatabase(
                new File(root, "database/journal.sqlite").getPath(), null, SQLiteDatabase.OPEN_READONLY)) {
            require(android.database.DatabaseUtils.longForQuery(database, "SELECT count(*) FROM note_blocks", null) == 0,
                "foreign-key cascade");
        }

        File failed = new File(context.getCacheDir(), "sql-failed-" + UUID.randomUUID());
        require(failed.mkdir(), "make failed-migration directory");
        File failedArchive = new File(failed, "journal.json");
        String invalid = new String(fixture, StandardCharsets.UTF_8)
            .replace("\"folder\":\"work\"", "\"folder\":\"missing\"");
        Files.write(failedArchive.toPath(), invalid.getBytes(StandardCharsets.UTF_8));
        try (JournalStore ignored = new JournalStore(failed)) {
            throw new AssertionError("foreign-key violation must roll back migration");
        } catch (SQLException expected) {
            require(Files.readAllBytes(failedArchive.toPath()).length > 0, "failed migration retains original");
        }
        Files.write(failedArchive.toPath(), fixture);
        try (JournalStore recovered = new JournalStore(failed)) {
            require(recovered.find("original") != null, "migration can retry after rollback");
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
