package com.journalthree;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;

public final class CaptureProvider extends ContentProvider {
    static Uri uri(android.content.Context context, String name) {
        return new Uri.Builder().scheme("content").authority(context.getPackageName() + ".capture")
            .appendPath(name).build();
    }

    static Uri attachmentUri(android.content.Context context, String name, String displayName) {
        return uri(context, name).buildUpon().appendPath("preview")
            .appendQueryParameter("name", displayName).build();
    }

    static String attachmentType(String fileName) {
        int dot = fileName.lastIndexOf('.');
        if (dot < 0) return "application/octet-stream";
        String type = android.webkit.MimeTypeMap.getSingleton()
            .getMimeTypeFromExtension(fileName.substring(dot + 1).toLowerCase(java.util.Locale.ROOT));
        return type == null ? "application/octet-stream" : type;
    }

    private boolean attachment(Uri uri) {
        return uri.getPathSegments().size() == 2 && "preview".equals(uri.getLastPathSegment());
    }

    @Override public boolean onCreate() { return true; }

    private File file(Uri uri) {
        boolean preview = attachment(uri);
        if (!preview && uri.getPathSegments().size() != 1) {
            throw new IllegalArgumentException("Invalid attachment URI");
        }
        String name = uri.getPathSegments().get(0);
        String pattern = preview ? "[a-f0-9-]{36}(\\.[A-Za-z0-9]{1,20})?" : "[a-f0-9-]{36}\\.(jpg|mp4)";
        if (!name.matches(pattern)) throw new IllegalArgumentException("Invalid attachment name");
        return new File(new File(getContext().getFilesDir(), "media"), name);
    }

    @Override public String getType(Uri uri) {
        String name = file(uri).getName();
        return attachment(uri) ? attachmentType(name) : (name.endsWith(".mp4") ? "video/mp4" : "image/jpeg");
    }

    @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (attachment(uri) && !"r".equals(mode)) throw new SecurityException("Attachment is read-only");
        return ParcelFileDescriptor.open(file(uri), ParcelFileDescriptor.parseMode(mode));
    }

    @Override public Cursor query(Uri uri, String[] projection, String selection, String[] args, String sort) {
        File file = file(uri);
        String[] columns = projection == null ?
            new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE} : projection;
        MatrixCursor cursor = new MatrixCursor(columns, 1);
        String displayName = attachment(uri) ? uri.getQueryParameter("name") : null;
        Object[] row = new Object[columns.length];
        for (int i = 0; i < columns.length; i++) {
            if (OpenableColumns.DISPLAY_NAME.equals(columns[i])) row[i] = displayName == null ? file.getName() : displayName;
            if (OpenableColumns.SIZE.equals(columns[i])) row[i] = file.length();
        }
        cursor.addRow(row);
        return cursor;
    }

    @Override public Uri insert(Uri uri, ContentValues values) { throw new UnsupportedOperationException(); }
    @Override public int update(Uri uri, ContentValues values, String selection, String[] args) {
        throw new UnsupportedOperationException();
    }
    @Override public int delete(Uri uri, String selection, String[] args) { throw new UnsupportedOperationException(); }
}
