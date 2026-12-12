package com.journalthree;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.graphics.pdf.PdfDocument;
import android.text.Layout;
import android.text.StaticLayout;
import android.text.TextPaint;

import java.io.File;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.zip.Deflater;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

final class NoteExport {
    private static final int WIDTH = 595;
    private static final int HEIGHT = 842;
    private static final int MARGIN = 42;
    private static final int CONTENT_WIDTH = WIDTH - 2 * MARGIN;

    private NoteExport() {}

    static void writeOriginals(List<JournalStore.Block> blocks, File media, OutputStream output)
            throws IOException {
        Set<String> files = new HashSet<>();
        Set<String> names = new HashSet<>();
        try (ZipOutputStream zip = new ZipOutputStream(output)) {
            zip.setLevel(Deflater.BEST_SPEED);
            for (JournalStore.Block block : blocks) {
                if (!block.fileBacked() || !files.add(block.file)) continue;
                String name = block.text.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "_").trim();
                if (name.isEmpty() || name.equals(".") || name.equals("..")) name = block.file;
                int dot = name.lastIndexOf('.');
                String stem = dot > 0 ? name.substring(0, dot) : name;
                String extension = dot > 0 ? name.substring(dot) : "";
                int number = 2;
                while (!names.add(name.toLowerCase(Locale.ROOT))) {
                    name = stem + "-" + number++ + extension;
                }
                zip.putNextEntry(new ZipEntry(name));
                Files.copy(new File(media, block.file).toPath(), zip);
                zip.closeEntry();
            }
        }
    }

    static void writePdf(List<JournalStore.Block> blocks, File media, OutputStream output)
            throws IOException {
        PdfDocument document = new PdfDocument();
        try {
            PdfPages pages = new PdfPages(document);
            try {
                for (JournalStore.Block block : blocks) {
                    if ("image".equals(block.kind)) {
                        Bitmap photo = PhotoPreview.decode(new File(media, block.file), 1600);
                        if (photo == null) pages.text("无法预览 · " + block.text, false);
                        else pages.photo(photo);
                    } else if ("video".equals(block.kind)) {
                        pages.text("视频 · " + block.text, false);
                    } else if (block.location()) {
                        pages.text("位置 · " + JournalActivity.locationTitle(block.text) + "\n" + JournalActivity.mapUrl(block.text), false);
                    } else if ("file".equals(block.kind)) {
                        pages.text("文件 · " + block.text, false);
                    } else {
                        String marker = "check".equals(block.kind) ? (block.checked ? "☑ " : "☐ ") : "";
                        if (!block.text.isEmpty() || !marker.isEmpty()) {
                            pages.text(marker + block.text, "heading".equals(block.kind));
                        }
                    }
                }
            } finally {
                pages.finish();
            }
            document.writeTo(output);
        } finally {
            document.close();
        }
    }

    private static final class PdfPages {
        private final PdfDocument document;
        private PdfDocument.Page page;
        private int number;
        private int top;

        PdfPages(PdfDocument document) {
            this.document = document;
            next();
        }

        private void next() {
            finish();
            page = document.startPage(new PdfDocument.PageInfo.Builder(WIDTH, HEIGHT, ++number).create());
            top = MARGIN;
        }

        void finish() {
            if (page != null) document.finishPage(page);
            page = null;
        }

        void text(String value, boolean heading) {
            TextPaint paint = new TextPaint(Paint.ANTI_ALIAS_FLAG);
            paint.setColor(Color.BLACK);
            paint.setTextSize(heading ? 19 : 12);
            paint.setTypeface(heading ? Typeface.DEFAULT_BOLD : Typeface.DEFAULT);
            StaticLayout layout = StaticLayout.Builder.obtain(value, 0, value.length(), paint, CONTENT_WIDTH)
                .setAlignment(Layout.Alignment.ALIGN_NORMAL).setLineSpacing(2, 1).build();
            int line = 0;
            while (line < layout.getLineCount()) {
                int sourceTop = layout.getLineTop(line);
                if (top + layout.getLineBottom(line) - sourceTop > HEIGHT - MARGIN) next();
                int end = line + 1;
                while (end < layout.getLineCount()
                        && top + layout.getLineBottom(end) - sourceTop <= HEIGHT - MARGIN) end++;
                int height = layout.getLineBottom(end - 1) - sourceTop;
                Canvas canvas = page.getCanvas();
                canvas.save();
                canvas.clipRect(MARGIN, top, WIDTH - MARGIN, top + height);
                canvas.translate(MARGIN, top - sourceTop);
                layout.draw(canvas);
                canvas.restore();
                top += height;
                line = end;
            }
            top += 8;
        }

        void photo(Bitmap bitmap) {
            float scale = Math.min((float) CONTENT_WIDTH / bitmap.getWidth(),
                (float) (HEIGHT - 2 * MARGIN) / bitmap.getHeight());
            float width = bitmap.getWidth() * scale;
            int height = Math.max(1, Math.round(bitmap.getHeight() * scale));
            if (top + height > HEIGHT - MARGIN) next();
            float left = (WIDTH - width) / 2;
            page.getCanvas().drawBitmap(bitmap, null, new RectF(left, top, left + width, top + height),
                new Paint(Paint.FILTER_BITMAP_FLAG));
            top += height + 8;
        }
    }
}
