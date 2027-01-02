package com.journalthree;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.database.SQLException;
import android.graphics.Color;
import android.graphics.Typeface;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.OpenableColumns;
import android.provider.MediaStore;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.BaseAdapter;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.MediaController;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import android.widget.VideoView;

import java.io.BufferedWriter;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.text.DateFormat;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import java.util.UUID;
import java.util.zip.Deflater;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

public final class JournalActivity extends Activity {
    private static final int PAPER = Color.rgb(247, 246, 239);
    private static final int INK = Color.rgb(26, 43, 39);
    private static final int FOREST = Color.rgb(34, 75, 64);
    private static final int MUTED = Color.rgb(78, 96, 87);
    private static final int RULE = Color.rgb(218, 225, 213);
    private static final int PICK = 1;
    private static final int EXPORT = 2;
    private static final int CAPTURE = 3;
    private static final int PICK_FILE = 4;
    private static final int LOCATION_PERMISSION = 5;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable autosave = this::save;
    private JournalStore store;
    private JournalStore.Note note;
    private String folder = JournalStore.DEFAULT;
    private String screen = "folders";
    private boolean dirty;
    private LinearLayout root;
    private FrameLayout editor;
    private ScrollView editorScroll;
    private NoteEditor noteEditor;
    private VideoView player;
    private FrameLayout playbackFrame;
    private MediaController videoControls;
    private int mediaStart;
    private String exportType;
    private boolean exporting;
    private String pendingCapture;
    private LocationListener locationListener;
    private AlertDialog locationDialog;
    private final Runnable locationTimeout = () -> {
        stopLocating();
        toast("定位超时，请在信号较好的地方重试");
    };
    private boolean searchMode;
    private boolean journalMode;
    private ClipboardManager clipboard;
    private TextView clipboardAction;
    private String clipboardLocation;
    private long clipboardTimestamp = Long.MIN_VALUE;
    private Coordinates lastLocation;
    private String sharedLocation;
    private String mapDestination;
    private int mapOffset;
    private AlertDialog locationPreview;
    private final ClipboardManager.OnPrimaryClipChangedListener clipboardListener = this::refreshClipboard;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().setStatusBarColor(PAPER);
        getWindow().setNavigationBarColor(PAPER);
        getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        try {
            store = new JournalStore(getFilesDir());
        } catch (IOException | SQLException error) {
            new AlertDialog.Builder(this).setMessage("无法读取备忘录。请重新打开应用。")
                .setPositiveButton("关闭", (dialog, which) -> finish()).setCancelable(false).show();
            return;
        }
        journalMode = getPreferences(MODE_PRIVATE).getBoolean("journalMode", false);
        clipboard = getSystemService(ClipboardManager.class);
        if (saved == null) {
            if (journalMode) showJournal();
            else showFolders();
            receiveLocation(getIntent());
            return;
        }
        folder = saved.getString("folder", JournalStore.DEFAULT);
        screen = saved.getString("screen", "folders");
        note = store.find(saved.getString("note"));
        mediaStart = saved.getInt("mediaStart");
        exportType = saved.getString("exportType");
        pendingCapture = saved.getString("pendingCapture");
        sharedLocation = saved.getString("sharedLocation");
        mapDestination = saved.getString("mapDestination");
        mapOffset = saved.getInt("mapOffset");
        if ("editor".equals(screen)) {
            if (note == null) {
                String draftFolder = saved.getString("draftFolder");
                String draftId = saved.getString("note");
                if (draftId == null || draftFolder == null) note = store.draft(folder.isEmpty() ? JournalStore.DEFAULT : folder);
                else {
                    note = new JournalStore.Note(draftId, draftFolder);
                    note.blocks.add(new JournalStore.Block("text", saved.getString("draftText", "")));
                }
            }
            showEditor(false);
        } else if ("list".equals(screen)) {
            showList();
        } else {
            showFolders();
        }
    }

    @Override public void onSaveInstanceState(Bundle out) {
        save();
        super.onSaveInstanceState(out);
        out.putString("screen", screen);
        out.putString("folder", folder);
        out.putString("note", note == null ? null : note.id);
        out.putInt("mediaStart", mediaStart);
        out.putString("exportType", exportType);
        out.putString("pendingCapture", pendingCapture);
        out.putString("sharedLocation", sharedLocation);
        out.putString("mapDestination", mapDestination);
        out.putInt("mapOffset", mapOffset);
        if (note != null) {
            out.putString("draftFolder", note.folder);
            if (!dirty && JournalStore.JOURNAL.equals(note.folder) && note.blocks.size() == 1) {
                String first = note.blocks.get(0).text;
                if (first.length() <= 40) out.putString("draftText", first);
            }
        }
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (store != null) receiveLocation(intent);
    }

    private void receiveLocation(Intent intent) {
        if (intent == null || !Intent.ACTION_SEND.equals(intent.getAction())) return;
        CharSequence text = intent.getCharSequenceExtra(Intent.EXTRA_TEXT);
        String value = Coordinates.attachmentValue(text);
        if (value == null) {
            toast("分享内容里没有可识别的坐标或地图链接");
            return;
        }
        sharedLocation = value;
        if ("editor".equals(screen) && note != null && !note.deleted) {
            showSharedLocation();
        } else {
            toast("请选择要插入位置的条目");
        }
    }

    @Override public void onResume() {
        super.onResume();
        if (clipboard != null) clipboard.addPrimaryClipChangedListener(clipboardListener);
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused) refreshClipboard();
    }

    @Override public void onPause() {
        if (clipboard != null) clipboard.removePrimaryClipChangedListener(clipboardListener);
        save();
        stopVideo();
        super.onPause();
    }

    @Override public void onStop() {
        stopLocating();
        super.onStop();
    }

    @Override public void onDestroy() {
        handler.removeCallbacks(autosave);
        stopVideo();
        if (store != null) store.close();
        super.onDestroy();
    }

    @Override public void onBackPressed() {
        if ("editor".equals(screen)) {
            leaveEditor();
        } else if ("list".equals(screen)) {
            if (searchMode) {
                searchMode = false;
                showList();
            } else {
                if (JournalStore.JOURNAL.equals(folder)) setJournalMode(false);
                showFolders();
            }
        } else {
            super.onBackPressed();
        }
    }

    private void leaveEditor() {
        if (!save()) return;
        hideKeyboard();
        mapDestination = null;
        note = null;
        showList();
    }

    private void finishEditing() {
        if (!save()) return;
        hideKeyboard();
        editor.requestFocus();
    }

    private void changed() {
        note.modified = System.currentTimeMillis();
        dirty = true;
        handler.removeCallbacks(autosave);
        handler.postDelayed(autosave, 240);
    }

    private boolean save() {
        handler.removeCallbacks(autosave);
        if (!dirty || note == null) return true;
        note.blocks.clear();
        note.blocks.addAll(noteEditor.blocks());
        if (!write(() -> store.saveNote(note))) return false;
        dirty = false;
        return true;
    }

    private boolean write(Runnable operation) {
        try {
            operation.run();
            return true;
        } catch (SQLException error) {
            android.util.Log.e("JournalThree", "Cannot save notes", error);
            toast("保存失败，请检查设备存储空间");
            return false;
        }
    }

    private int dp(float value) { return Math.round(value * getResources().getDisplayMetrics().density); }

    private LinearLayout vertical() {
        LinearLayout view = new LinearLayout(this);
        view.setOrientation(LinearLayout.VERTICAL);
        return view;
    }

    private LinearLayout horizontal() {
        LinearLayout view = new LinearLayout(this);
        view.setOrientation(LinearLayout.HORIZONTAL);
        view.setGravity(Gravity.CENTER_VERTICAL);
        return view;
    }

    private TextView text(String value, int size, int color) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextColor(color);
        view.setTextSize(size);
        return view;
    }

    private Button action(String label, Runnable run) {
        Button button = new Button(this, null, android.R.attr.borderlessButtonStyle);
        button.setText(label);
        button.setAllCaps(false);
        button.setTextColor(FOREST);
        button.setTextSize(14);
        button.setMinHeight(dp(48));
        button.setMinimumHeight(dp(48));
        button.setMinWidth(0);
        button.setMinimumWidth(0);
        button.setPadding(dp(10), 0, dp(10), 0);
        button.setOnClickListener(view -> run.run());
        return button;
    }

    private void page(String destination) {
        stopVideo();
        screen = destination;
        root = vertical();
        root.setBackgroundColor(PAPER);
        setContentView(root);
    }

    private void divider(LinearLayout layout) {
        View line = new View(this);
        line.setBackgroundColor(RULE);
        layout.addView(line, new LinearLayout.LayoutParams(-1, dp(1)));
    }

    private LinearLayout header(String title, String back, Runnable goBack) {
        LinearLayout bar = horizontal();
        bar.setPadding(dp(12), 0, dp(12), 0);
        if (back != null) bar.addView(action(back, goBack));
        TextView label = text(title, 17, INK);
        label.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        bar.addView(label, new LinearLayout.LayoutParams(0, -2, 1));
        root.addView(bar, new LinearLayout.LayoutParams(-1, dp(57)));
        divider(root);
        return bar;
    }

    private LinearLayout scrollContent() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        LinearLayout content = vertical();
        content.setPadding(dp(20), dp(14), dp(20), dp(20));
        scroll.addView(content, new ScrollView.LayoutParams(-1, -2));
        return content;
    }

    private TextView label(String value) {
        TextView view = text(value, 14, MUTED);
        view.setPadding(0, dp(16), 0, dp(8));
        return view;
    }

    private void showFolders() {
        hideKeyboard();
        searchMode = false;
        page("folders");
        LinearLayout bar = header("日志三号", null, null);
        bar.addView(action("新建文件夹", this::newFolder));
        LinearLayout content = scrollContent();
        content.addView(action(journalMode ? "进入日志 · 已启用" : "进入日志", this::showJournal));
        content.addView(label("此设备"));
        folderRow(content, "", "全部备忘录");
        for (JournalStore.Folder entry : store.folders()) folderRow(content, entry.id, entry.name);
        folderRow(content, JournalStore.TRASH, "最近删除");
        LinearLayout bottom = horizontal();
        bottom.setGravity(Gravity.END);
        bottom.setPadding(dp(12), 0, dp(12), 0);
        bottom.addView(action("新建备忘录", () -> {
            folder = JournalStore.DEFAULT;
            newNote();
        }));
        divider(root);
        root.addView(bottom);
    }

    private void folderRow(LinearLayout content, String id, String name) {
        LinearLayout row = horizontal();
        row.setMinimumHeight(dp(60));
        TextView nameView = text(name, 17, INK);
        row.addView(nameView, new LinearLayout.LayoutParams(0, -2, 1));
        int count = store.count(id);
        row.addView(text(String.valueOf(count), 14, MUTED));
        row.setContentDescription(name + "，" + count + " 条");
        row.setOnClickListener(view -> {
            folder = id;
            showList();
        });
        content.addView(row);
        divider(content);
    }

    private void newFolder() {
        EditText name = new EditText(this);
        name.setSingleLine(true);
        name.setHint("文件夹名称");
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle("新建文件夹").setView(name)
            .setNegativeButton("取消", null).setPositiveButton("创建", null).create();
        dialog.setOnShowListener(unused -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(button -> {
            String title = name.getText().toString().trim();
            if (title.isEmpty()) {
                name.setError("请输入文件夹名称");
                return;
            }
            JournalStore.Folder folder = new JournalStore.Folder(UUID.randomUUID().toString(), title);
            if (write(() -> store.createFolder(folder))) {
                dialog.dismiss();
                showFolders();
            }
        }));
        dialog.show();
    }

    private void showJournal() {
        if (!write(store::ensureJournalFolder)) return;
        setJournalMode(true);
        folder = JournalStore.JOURNAL;
        searchMode = false;
        showList();
    }

    private void setJournalMode(boolean enabled) {
        journalMode = enabled;
        getPreferences(MODE_PRIVATE).edit().putBoolean("journalMode", enabled).apply();
    }

    private void showList() {
        page("list");
        boolean journal = JournalStore.JOURNAL.equals(folder);
        LinearLayout bar = header(store.folderName(folder), "文件夹", () -> {
            if (journal) setJournalMode(false);
            showFolders();
        });
        if (!JournalStore.TRASH.equals(folder)) {
            bar.addView(action(searchMode ? "取消搜索" : "搜索", () -> {
                searchMode = !searchMode;
                hideKeyboard();
                showList();
            }));
            if (!journal) bar.addView(action("新建", this::newNote));
        }
        EditText search = new EditText(this);
        if (searchMode) {
            search.setSingleLine(true);
            search.setHint("搜索备忘录");
            search.setContentDescription("搜索备忘录");
            root.addView(search, new LinearLayout.LayoutParams(-1, -2));
        }
        if (journal) root.addView(action("写当前时间日志", this::newNote));
        ListView content = new ListView(this);
        content.setPadding(dp(20), dp(14), dp(20), dp(20));
        content.setClipToPadding(false);
        content.setDivider(null);
        content.setSelector(android.R.color.transparent);
        NoteListAdapter adapter = new NoteListAdapter();
        content.setAdapter(adapter);
        root.addView(content, new LinearLayout.LayoutParams(-1, 0, 1));
        adapter.load("");
        if (searchMode) {
            search.addTextChangedListener(watcher(() -> adapter.load(search.getText().toString())));
            showKeyboard(search);
        }
    }

    private final class NoteListAdapter extends BaseAdapter {
        private final DateFormat dates = DateFormat.getDateInstance(DateFormat.MEDIUM);
        private List<JournalStore.Summary> matches = new ArrayList<>();
        private int pinned;
        private String emptyLabel;

        void load(String query) {
            matches = store.list(folder, query);
            pinned = 0;
            if (!JournalStore.TRASH.equals(folder)) {
                while (pinned < matches.size() && matches.get(pinned).pinned) pinned++;
            }
            emptyLabel = query.trim().isEmpty() ? "暂无备忘录" : "没有匹配的备忘录";
            notifyDataSetChanged();
        }

        @Override public int getCount() {
            if (matches.isEmpty()) return 1;
            if (pinned == 0) return matches.size();
            return matches.size() + (pinned == matches.size() ? 1 : 2);
        }

        @Override public JournalStore.Summary getItem(int position) {
            if (matches.isEmpty()) return null;
            if (pinned == 0) return matches.get(position);
            if (position == 0 || position == pinned + 1) return null;
            return matches.get(position - (position <= pinned ? 1 : 2));
        }

        @Override public long getItemId(int position) { return position; }
        @Override public int getViewTypeCount() { return 2; }
        @Override public int getItemViewType(int position) { return getItem(position) == null ? 0 : 1; }
        @Override public boolean areAllItemsEnabled() { return false; }
        @Override public boolean isEnabled(int position) { return getItem(position) != null; }

        @Override public View getView(int position, View recycled, ViewGroup parent) {
            JournalStore.Summary entry = getItem(position);
            if (entry == null) {
                String heading = matches.isEmpty() ? emptyLabel : (position == 0 ? "已置顶" : "备忘录");
                TextView view = recycled == null ? label(heading) : (TextView) recycled;
                view.setText(heading);
                return view;
            }
            return noteRow((LinearLayout) recycled, entry, dates.format(new Date(entry.modified)));
        }
    }

    private View noteRow(LinearLayout container, JournalStore.Summary entry, String date) {
        if (container == null) {
            container = vertical();
            LinearLayout row = vertical();
            row.setPadding(0, dp(14), 0, dp(14));
            TextView title = text("", 18, INK);
            title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
            title.setMaxLines(1);
            row.addView(title);
            TextView detail = text("", 13, MUTED);
            detail.setMaxLines(1);
            detail.setEllipsize(android.text.TextUtils.TruncateAt.END);
            row.addView(detail);
            container.addView(row);
            divider(container);
        }
        LinearLayout row = (LinearLayout) container.getChildAt(0);
        ((TextView) row.getChildAt(0)).setText(entry.title);
        String snippet = entry.preview.isEmpty() ? "" : "  " + entry.preview;
        ((TextView) row.getChildAt(1)).setText(date + snippet);
        row.setOnClickListener(view -> {
            JournalStore.Note selected = store.find(entry.id);
            if (selected == null) return;
            hideKeyboard();
            searchMode = false;
            note = selected;
            showEditor(JournalStore.JOURNAL.equals(folder) && !selected.deleted);
        });
        row.setOnLongClickListener(view -> {
            JournalStore.Note selected = store.find(entry.id);
            if (selected != null) noteActions(selected);
            return true;
        });
        row.setOnTouchListener(new View.OnTouchListener() {
            private float x;
            private float y;
            @Override public boolean onTouch(View view, MotionEvent event) {
                if (event.getActionMasked() == MotionEvent.ACTION_DOWN) {
                    x = event.getX();
                    y = event.getY();
                }
                if (event.getActionMasked() == MotionEvent.ACTION_UP &&
                    x - event.getX() > dp(80) && Math.abs(y - event.getY()) < dp(40)) {
                    view.cancelLongPress();
                    JournalStore.Note selected = store.find(entry.id);
                    if (selected != null) {
                        if (entry.deleted) noteActions(selected);
                        else confirmTrash(selected);
                    }
                    return true;
                }
                return false;
            }
        });
        return container;
    }

    private void newNote() {
        hideKeyboard();
        searchMode = false;
        note = store.draft(folder.isEmpty() ? JournalStore.DEFAULT : folder);
        if (JournalStore.JOURNAL.equals(folder)) {
            String timestamp = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.ROOT).format(new Date());
            note.blocks.get(0).text = timestamp + "\n";
        }
        showEditor(true);
    }

    private void noteActions(JournalStore.Note entry) {
        if (entry == note && (!save() || !note.hasContent())) return;
        String[] options = entry.deleted ? new String[]{"恢复", "永久删除"} :
            new String[]{entry.pinned ? "取消置顶" : "置顶", "移动", "删除"};
        new AlertDialog.Builder(this).setTitle(entry.title()).setItems(options, (dialog, choice) -> {
            if (entry.deleted) {
                if (choice == 0) {
                    entry.deleted = false;
                    if (write(() -> store.saveMetadata(entry))) refreshNoteScreen();
                    else entry.deleted = true;
                } else {
                    new AlertDialog.Builder(this).setMessage("永久删除这条备忘录？")
                        .setNegativeButton("取消", null).setPositiveButton("删除", (prompt, button) -> {
                            if (write(() -> store.deleteNote(entry.id))) {
                                for (JournalStore.Block block : entry.blocks) {
                                    if (block.fileBacked()) new File(store.media, block.file).delete();
                                }
                                if (note == entry) note = null;
                                showList();
                            }
                        }).show();
                }
            } else if (choice == 0) {
                entry.pinned = !entry.pinned;
                if (write(() -> store.saveMetadata(entry))) refreshNoteScreen();
                else entry.pinned = !entry.pinned;
            } else if (choice == 1) {
                moveNote(entry);
            } else {
                confirmTrash(entry);
            }
        }).show();
    }

    private void refreshNoteScreen() {
        if ("editor".equals(screen)) showEditor(false);
        else showList();
    }

    private void confirmTrash(JournalStore.Note entry) {
        new AlertDialog.Builder(this).setMessage("移到最近删除？")
            .setNegativeButton("取消", null).setPositiveButton("删除", (dialog, button) -> {
                entry.deleted = true;
                if (write(() -> store.saveMetadata(entry))) {
                    hideKeyboard();
                    note = null;
                    showList();
                } else {
                    entry.deleted = false;
                }
            }).show();
    }

    private void moveNote(JournalStore.Note entry) {
        List<JournalStore.Folder> folders = store.folders();
        String[] names = folders.stream().map(item -> item.name).toArray(String[]::new);
        new AlertDialog.Builder(this).setTitle("移动到文件夹").setItems(names, (dialog, i) -> {
            String previous = entry.folder;
            entry.folder = folders.get(i).id;
            if (write(() -> store.saveMetadata(entry))) refreshNoteScreen();
            else entry.folder = previous;
        }).show();
    }

    private void showEditor(boolean keyboard) {
        page("editor");
        LinearLayout bar = header(JournalStore.JOURNAL.equals(note.folder) ? "日志" : "备忘录",
            "列表", this::leaveEditor);
        clipboardAction = null;
        bar.addView(action("更多", this::editorMenu));
        boolean journal = JournalStore.JOURNAL.equals(note.folder);
        if (!note.deleted) bar.addView(action("完成", journal ? this::leaveEditor : this::finishEditing));
        editorScroll = new ScrollView(this);
        editorScroll.setFillViewport(true);
        root.addView(editorScroll, new LinearLayout.LayoutParams(-1, 0, 1));
        editor = new FrameLayout(this);
        editor.setFocusableInTouchMode(true);
        editorScroll.addView(editor, new ScrollView.LayoutParams(-1, -2));

        noteEditor = new NoteEditor(this, store.media);
        noteEditor.setContentDescription("备忘录正文");
        noteEditor.setTextColor(INK);
        noteEditor.setHintTextColor(MUTED);
        noteEditor.setBackgroundColor(Color.TRANSPARENT);
        noteEditor.setPadding(dp(20), dp(12), dp(20), dp(18));
        noteEditor.setGravity(Gravity.TOP);
        noteEditor.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE |
            InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        noteEditor.setTextSize(18);
        noteEditor.setHint("开始书写");
        noteEditor.load(note.blocks, note.deleted, this::openAttachment);
        noteEditor.addTextChangedListener(watcher(() -> {
            stopVideo();
            changed();
        }));
        editor.addView(noteEditor, new FrameLayout.LayoutParams(-1, -2));
        editorScroll.setOnScrollChangeListener((view, x, y, oldX, oldY) -> noteEditor.postInvalidateOnAnimation());

        if (!note.deleted) {
            divider(root);
            LinearLayout toolbar = horizontal();
            toolbar.setGravity(Gravity.CENTER);
            toolbar.addView(action("格式", this::formatMenu));
            toolbar.addView(action("清单", () -> {
                noteEditor.insertChecklist();
                showKeyboard(noteEditor);
            }));
            toolbar.addView(action("附件", this::attachmentMenu));
            root.addView(toolbar, new LinearLayout.LayoutParams(-1, dp(52)));
            clipboardAction = action("预览剪贴板坐标", this::previewClipboard);
            clipboardAction.setVisibility(View.GONE);
            root.addView(clipboardAction);
            refreshClipboard();
        }
        if (keyboard) {
            noteEditor.setSelection(journal ? noteEditor.length() : 0);
            showKeyboard(noteEditor);
        } else {
            editor.requestFocus();
        }
        showSharedLocation();
    }

    private void openAttachment(NoteEditor.MediaSpan attachment) {
        JournalStore.Block item = attachment.block;
        if ("video".equals(item.kind)) {
            playInline(attachment);
        } else if (item.location()) {
            openLocation(item.text);
        } else {
            openFile(item);
        }
    }

    private void openFile(JournalStore.Block item) {
        if (!new File(store.media, item.file).isFile()) {
            toast("找不到附件文件");
            return;
        }
        Uri uri = CaptureProvider.attachmentUri(this, item.file, item.text);
        String mime = CaptureProvider.attachmentType(item.file);
        Intent open = new Intent(Intent.ACTION_VIEW).setDataAndType(uri,
            "application/octet-stream".equals(mime) ? "*/*" : mime)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try {
            startActivity(open);
        } catch (ActivityNotFoundException | SecurityException error) {
            toast("没有可打开此文件的应用，可在「更多」中导出原始附件");
        }
    }

    private void openLocation(String value) {
        Coordinates point = Coordinates.parse(value);
        if (point != null) {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, geo(point)));
                return;
            } catch (ActivityNotFoundException ignored) {}
        }
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(mapUrl(value))));
        } catch (ActivityNotFoundException error) {
            toast("找不到可打开位置的地图或浏览器");
        }
    }

    private static Uri geo(Coordinates point) {
        if (point == null) return Uri.parse("geo:0,0?z=2");
        String coordinate = point.toString();
        return Uri.parse("geo:0,0?q=" + Uri.encode(coordinate));
    }

    static String mapUrl(String value) {
        String link = Coordinates.mapLink(value);
        return link != null ? link : "https://www.google.com/maps/search/?api=1&query=" + Uri.encode(value);
    }

    static String locationTitle(String value) {
        return Coordinates.mapLink(value) == null ? value : "地图链接";
    }

    private void playInline(NoteEditor.MediaSpan attachment) {
        File file = new File(store.media, attachment.block.file);
        if (!file.isFile()) {
            toast("找不到视频文件");
            return;
        }
        stopVideo();
        hideKeyboard();
        android.graphics.RectF bounds = attachment.bounds;
        VideoView video = new VideoView(this);
        player = video;
        FrameLayout.LayoutParams geometry = new FrameLayout.LayoutParams(
            (int) bounds.width(), (int) bounds.height());
        geometry.leftMargin = noteEditor.getTotalPaddingLeft() + (int) bounds.left;
        geometry.topMargin = noteEditor.getTotalPaddingTop() + (int) bounds.top;
        // VideoView measures itself to fit the decoded aspect ratio. Center it
        // within a fixed-size frame that occupies the original card.
        playbackFrame = new FrameLayout(this);
        playbackFrame.addView(video, new FrameLayout.LayoutParams(-1, -1, Gravity.CENTER));
        editor.addView(playbackFrame, geometry);
        videoControls = new MediaController(this);
        videoControls.setAnchorView(video);
        video.setMediaController(videoControls);
        video.setOnCompletionListener(completed -> {
            if (player == video) stopVideo();
        });
        video.setOnErrorListener((view, what, extra) -> {
            if (player == video) {
                stopVideo();
                toast("此视频无法播放");
            }
            return true;
        });
        video.setVideoPath(file.getAbsolutePath());
        video.start();
    }

    private void stopVideo() {
        VideoView video = player;
        if (video == null) return;
        player = null;
        videoControls.hide();
        videoControls = null;
        video.stopPlayback();
        editor.removeView(playbackFrame);
        playbackFrame = null;
    }

    private void editorMenu() {
        if (note.deleted) {
            noteActions(note);
            return;
        }
        String[] types = {"pdf", "originals", "html", "md"};
        String[] actions = {"导出 PDF", "导出原始附件", "导出 HTML", "导出 Markdown", "整理备忘录"};
        new AlertDialog.Builder(this).setItems(actions, (dialog, choice) -> {
            if (choice == types.length) noteActions(note);
            else beginExport(types[choice]);
        }).show();
    }

    private void formatMenu() {
        new AlertDialog.Builder(this).setTitle("段落格式").setItems(new String[]{"正文", "标题"},
            (dialog, choice) -> {
                noteEditor.formatParagraph(choice == 1);
                changed();
                showKeyboard(noteEditor);
            }).show();
    }

    private void captureCaret() {
        int start = noteEditor.getSelectionStart();
        int end = noteEditor.getSelectionEnd();
        mediaStart = start < 0 || end < 0 ? noteEditor.length() : Math.min(start, end);
    }

    private void refreshClipboard() {
        if (clipboard == null || clipboardAction == null || !"editor".equals(screen)
                || note == null || note.deleted || !hasWindowFocus()) return;
        android.content.ClipDescription description = clipboard.getPrimaryClipDescription();
        if (description == null || !description.hasMimeType("text/*")) {
            clipboardTimestamp = Long.MIN_VALUE;
            clipboardLocation = null;
        } else if (description.getTimestamp() != clipboardTimestamp) {
            ClipData clip = clipboard.getPrimaryClip();
            if (clip == null || clip.getItemCount() == 0) return;
            clipboardLocation = Coordinates.attachmentValue(clip.getItemAt(0).getText());
            clipboardTimestamp = description.getTimestamp();
        }
        clipboardAction.setVisibility(clipboardLocation == null ? View.GONE : View.VISIBLE);
        if (clipboardLocation != null) {
            clipboardAction.setText(Coordinates.parse(clipboardLocation) == null
                ? "预览剪贴板地图链接" : "预览剪贴板坐标");
        }
    }

    private void previewClipboard() {
        if (clipboardLocation == null) return;
        captureCaret();
        int offset = note.id.equals(mapDestination) ? mapOffset : mediaStart;
        previewLocation(clipboardLocation, offset, false);
    }

    private void showSharedLocation() {
        if (sharedLocation == null || note == null || note.deleted || !"editor".equals(screen)) return;
        captureCaret();
        int offset = note.id.equals(mapDestination) ? mapOffset : mediaStart;
        previewLocation(sharedLocation, offset, true);
    }

    private void previewLocation(String value, int offset, boolean shared) {
        if (locationPreview != null) locationPreview.dismiss();
        JournalStore.Note destination = note;
        Coordinates point = Coordinates.parse(value);
        String details = point == null ? value : "纬度 " + point.latitude + "\n经度 " + point.longitude;
        locationPreview = new AlertDialog.Builder(this).setTitle(point == null ? "预览地图链接" : "预览坐标")
            .setMessage(details)
            .setNegativeButton("取消", (dialog, which) -> { if (shared) sharedLocation = null; })
            .setNeutralButton("用系统地图选点", (dialog, which) -> {
                if (shared) sharedLocation = null;
                pickLocation(point, offset);
            })
            .setPositiveButton("插入位置", (dialog, which) -> {
                if (shared) sharedLocation = null;
                addLocation(value, destination, offset);
            }).create();
        locationPreview.setOnCancelListener(dialog -> { if (shared) sharedLocation = null; });
        locationPreview.setOnDismissListener(dialog -> { if (dialog == locationPreview) locationPreview = null; });
        locationPreview.show();
    }

    private void pickLocation(Coordinates initial, int offset) {
        if (!save()) return;
        hideKeyboard();
        new AlertDialog.Builder(this).setTitle("在系统地图选点")
            .setMessage("在地图里选中地点，然后点「分享」并选择「日志三号」。也可以复制经纬度或地图链接，返回正文预览。")
            .setNegativeButton("取消", null)
            .setPositiveButton("打开系统地图", (dialog, which) -> {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, geo(initial)));
                    mapDestination = note.id;
                    mapOffset = offset;
                } catch (ActivityNotFoundException error) {
                    toast("此设备没有可接收选点的地图应用");
                }
            }).show();
    }

    private void addLocation(String value, JournalStore.Note destination, int offset) {
        if (note != destination || !"editor".equals(screen) || note.deleted) return;
        mapDestination = null;
        lastLocation = Coordinates.parse(value);
        addAttachment("location", value, "", offset);
    }

    private void attachmentMenu() {
        captureCaret();
        if (!save()) return;
        new AlertDialog.Builder(this).setTitle("插入附件")
            .setItems(new String[]{"选择照片或视频", "拍照", "录制视频", "当前位置", "选择文件", "地图选点"},
                (dialog, choice) -> {
                    switch (choice) {
                        case 0: pickAttachment(false); break;
                        case 1: captureMedia(false); break;
                        case 2: captureMedia(true); break;
                        case 3: insertCurrentLocation(); break;
                        case 4: pickAttachment(true); break;
                        case 5: pickLocation(lastLocation != null ? lastLocation : Coordinates.parse(clipboardLocation),
                            mediaStart); break;
                    }
                }).show();
    }

    private void pickAttachment(boolean anyFile) {
        Intent picker = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
        if (!anyFile) picker.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"image/*", "video/*"});
        try {
            startActivityForResult(picker, anyFile ? PICK_FILE : PICK);
        } catch (ActivityNotFoundException error) {
            toast("找不到系统文件选择器");
        }
    }

    private void insertCurrentLocation() {
        if (note == null || note.deleted || !"editor".equals(screen)) return;
        boolean precise = checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)
            == PackageManager.PERMISSION_GRANTED;
        if (!precise && checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)
                != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION,
                Manifest.permission.ACCESS_COARSE_LOCATION}, LOCATION_PERMISSION);
            return;
        }

        LocationManager manager = getSystemService(LocationManager.class);
        if (manager == null) {
            toast("此设备没有可用的定位服务");
            return;
        }
        stopLocating();
        JournalStore.Note destination = note;
        int offset = mediaStart;
        long oldestFix = SystemClock.elapsedRealtimeNanos() - TimeUnit.SECONDS.toNanos(30);
        locationListener = new LocationListener() {
            @Override public void onLocationChanged(Location fix) {
                if (locationListener != this || fix.getElapsedRealtimeNanos() < oldestFix) return;
                stopLocating();
                if (note != destination || !"editor".equals(screen)) return;
                String coordinates = String.format(Locale.ROOT, "%.6f,%.6f",
                    fix.getLatitude(), fix.getLongitude());
                addLocation(coordinates, destination, offset);
            }

            @Override public void onProviderEnabled(String provider) {}
            @Override public void onProviderDisabled(String provider) {}
            @Override public void onStatusChanged(String provider, int status, Bundle extras) {}
        };
        boolean requested = false;
        String[] providers = {"fused", LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER};
        for (String provider : providers) {
            try {
                if (!manager.isProviderEnabled(provider)) continue;
                manager.requestLocationUpdates(provider, 0, 0, locationListener, Looper.getMainLooper());
                requested = true;
            } catch (IllegalArgumentException | SecurityException ignored) {
                // Older devices and approximate permission may expose fewer providers.
            }
        }
        if (!requested) {
            stopLocating();
            toast("定位不可用，请检查系统定位和权限");
            return;
        }
        locationDialog = new AlertDialog.Builder(this).setMessage("正在获取当前位置…")
            .setNegativeButton("取消", (dialog, which) -> stopLocating())
            .setOnCancelListener(dialog -> stopLocating()).show();
        handler.postDelayed(locationTimeout, 30_000);
    }

    @Override public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(request, permissions, results);
        if (request != LOCATION_PERMISSION) return;
        for (int result : results) {
            if (result == PackageManager.PERMISSION_GRANTED) {
                insertCurrentLocation();
                return;
            }
        }
        toast("需要定位权限才能插入当前位置");
    }

    private void stopLocating() {
        handler.removeCallbacks(locationTimeout);
        if (locationListener != null) {
            LocationManager manager = getSystemService(LocationManager.class);
            try {
                if (manager != null) manager.removeUpdates(locationListener);
            } catch (SecurityException ignored) {
                // Permission may have changed while the system was locating the device.
            }
            locationListener = null;
        }
        if (locationDialog != null) {
            locationDialog.dismiss();
            locationDialog = null;
        }
    }

    private void captureMedia(boolean video) {
        pendingCapture = UUID.randomUUID().toString() + (video ? ".mp4" : ".jpg");
        Uri uri = CaptureProvider.uri(this, pendingCapture);
        Intent intent = new Intent(video ? MediaStore.ACTION_VIDEO_CAPTURE : MediaStore.ACTION_IMAGE_CAPTURE)
            .putExtra(MediaStore.EXTRA_OUTPUT, uri)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        intent.setClipData(ClipData.newRawUri("Journal Three", uri));
        try {
            startActivityForResult(intent, CAPTURE);
        } catch (ActivityNotFoundException | SecurityException error) {
            pendingCapture = null;
            toast("找不到可用的相机");
        }
    }

    @Override public void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == CAPTURE) {
            finishCapture(result, data);
            return;
        }
        if (result != RESULT_OK || data == null || data.getData() == null || note == null) return;
        Uri uri = data.getData();
        if (request == PICK || request == PICK_FILE) importAttachment(uri, request == PICK_FILE);
        if (request == EXPORT && exportType != null) writeExport(uri, exportType);
    }

    private void finishCapture(int result, Intent data) {
        String name = pendingCapture;
        pendingCapture = null;
        if (name == null) return;
        revokeUriPermission(CaptureProvider.uri(this, name),
            Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        File file = new File(store.media, name);
        if (result != RESULT_OK || note == null) {
            file.delete();
        } else if (file.length() > 0) {
            boolean video = name.endsWith(".mp4");
            addAttachment(video ? "video" : "image", video ? "录制视频.mp4" : "拍摄照片.jpg", name, mediaStart);
        } else {
            file.delete();
            Uri fallback = data == null ? null : data.getData();
            if (fallback == null) toast("相机未返回照片或视频");
            else importAttachment(fallback, false);
        }
    }

    private void importAttachment(Uri uri, boolean anyFile) {
        String name = mediaName(uri);
        String detected = getContentResolver().getType(uri);
        String type = detected == null ? CaptureProvider.attachmentType(name) : detected;
        if (!anyFile && !type.startsWith("image/") && !type.startsWith("video/")) {
            toast("请选择照片或视频");
            return;
        }
        int dot = name.lastIndexOf('.');
        String extension = dot < 0 ? "" : name.substring(dot + 1);
        if (!extension.matches("[A-Za-z0-9]{1,20}")) {
            extension = android.webkit.MimeTypeMap.getSingleton().getExtensionFromMimeType(type);
        }
        String fileName = UUID.randomUUID().toString() + (extension == null ? "" : "." + extension);
        String kind = anyFile ? "file" : (type.startsWith("video/") ? "video" : "image");
        File target = new File(store.media, fileName);
        JournalStore.Note destination = note;
        int start = mediaStart;
        AlertDialog progress = new AlertDialog.Builder(this).setMessage("正在导入附件")
            .setCancelable(false).show();
        new Thread(() -> {
            try (InputStream input = getContentResolver().openInputStream(uri);
                 OutputStream output = new FileOutputStream(target)) {
                if (input == null) throw new IOException("Cannot open attachment");
                if (copy(input, output) == 0 && !anyFile) throw new IOException("Attachment is empty");
            } catch (IOException | SecurityException error) {
                target.delete();
                runOnUiThread(() -> {
                    if (!isDestroyed()) {
                        progress.dismiss();
                        toast("无法导入附件");
                    }
                });
                return;
            }
            runOnUiThread(() -> {
                if (isDestroyed()) {
                    target.delete();
                    return;
                }
                progress.dismiss();
                if (note != destination || !"editor".equals(screen)) {
                    target.delete();
                    return;
                }
                addAttachment(kind, name, fileName, start);
            });
        }, "journal-attachment").start();
    }

    private void addAttachment(String kind, String label, String fileName, int offset) {
        JournalStore.Block item = new JournalStore.Block(kind, label);
        item.file = fileName;
        noteEditor.insertMedia(item, offset);
        save();
        showKeyboard(noteEditor);
    }

    private String mediaName(Uri uri) {
        try (Cursor cursor = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME},
                null, null, null)) {
            if (cursor != null && cursor.moveToFirst() && !cursor.isNull(0)) return cursor.getString(0);
        } catch (SecurityException error) {
            android.util.Log.w("JournalThree", "Cannot read attachment name", error);
        }
        return "附件";
    }

    private void beginExport(String type) {
        if (exporting) {
            toast("正在导出，请稍候");
            return;
        }
        if (!save() || !note.hasContent()) return;
        if ("originals".equals(type) && note.blocks.stream().noneMatch(JournalStore.Block::fileBacked)) {
            toast("这篇备忘录没有可导出的附件");
            return;
        }
        exportType = type;
        String title = note.title().replaceAll("[\\\\/:*?\"<>|]", "_");
        if (title.length() > 60) title = title.substring(0, 60);
        boolean pdf = "pdf".equals(type);
        String suffix = pdf ? ".pdf" : ("originals".equals(type) ? "-附件.zip" : "." + type + ".zip");
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType(pdf ? "application/pdf" : "application/zip")
            .putExtra(Intent.EXTRA_TITLE, title + suffix);
        try {
            startActivityForResult(intent, EXPORT);
        } catch (ActivityNotFoundException error) {
            toast("找不到系统文件选择器");
        }
    }

    private void writeExport(Uri destination, String type) {
        if (exporting) return;
        exporting = true;
        List<JournalStore.Block> blocks = new ArrayList<>(note.blocks);
        String title = note.title();
        File media = store.media;
        new Thread(() -> {
            boolean completed = false;
            try (OutputStream stream = getContentResolver().openOutputStream(destination)) {
                if (stream == null) throw new IOException("Cannot open export destination");
                if ("pdf".equals(type)) NoteExport.writePdf(blocks, media, stream);
                else if ("originals".equals(type)) NoteExport.writeOriginals(blocks, media, stream);
                else writeTextArchive(stream, type, title, blocks, media);
                completed = true;
            } catch (IOException | SecurityException error) {
                completed = false;
                android.util.Log.w("JournalThree", "Cannot export note", error);
            } finally {
                boolean success = completed;
                runOnUiThread(() -> {
                    exporting = false;
                    if (!isDestroyed()) toast(success ? "备忘录已导出" : "导出失败");
                });
            }
        }, "journal-export").start();
    }

    static void writeTextArchive(OutputStream stream, String type, String title,
                                 List<JournalStore.Block> blocks, File media) throws IOException {
        boolean html = "html".equals(type);
        Set<String> files = new LinkedHashSet<>();
        try (ZipOutputStream archive = new ZipOutputStream(stream)) {
            archive.setLevel(Deflater.BEST_SPEED);
            archive.putNextEntry(new ZipEntry("note." + type));
            BufferedWriter body = new BufferedWriter(new OutputStreamWriter(archive, StandardCharsets.UTF_8));
            if (html) body.append("<!doctype html><html lang=\"zh\"><meta charset=\"utf-8\"><title>")
                .append(escape(title)).append("</title><body>\n");
            for (JournalStore.Block block : blocks) {
                String value = block.text;
                if (block.location()) {
                    String url = mapUrl(value);
                    if (html) {
                        body.append("<p><a href=\"").append(escape(url)).append("\">位置 · ")
                            .append(escape(locationTitle(value))).append("</a></p>\n");
                    } else {
                        body.append("[位置 · ").append(locationTitle(value)).append("](<").append(url).append(">)\n\n");
                    }
                } else if (block.fileBacked()) {
                    files.add(block.file);
                    String path = "media/" + block.file;
                    if ("video".equals(block.kind)) {
                        body.append("<video controls src=\"").append(path).append("\"></video>\n\n");
                    } else if ("file".equals(block.kind)) {
                        if (html) {
                            body.append("<p><a href=\"").append(path).append("\" download=\"")
                                .append(escape(value)).append("\">").append(escape(value)).append("</a></p>\n");
                        } else {
                            body.append('[').append(markdownLabel(value)).append("](").append(path).append(")\n\n");
                        }
                    } else if (html) {
                        body.append("<img alt=\"").append(escape(value)).append("\" src=\"")
                            .append(path).append("\">\n");
                    } else {
                        body.append("![").append(markdownLabel(value))
                            .append("](").append(path).append(")\n\n");
                    }
                } else if (!value.isEmpty()) {
                    String prefix = "check".equals(block.kind)
                        ? (block.checked ? "- [x] " : "- [ ] ") : ("heading".equals(block.kind) ? "## " : "");
                    if (html) {
                        String tag = "heading".equals(block.kind) ? "h2" : "p";
                        String marker = "check".equals(block.kind) ? (block.checked ? "☑ " : "☐ ") : "";
                        body.append('<').append(tag).append('>').append(marker)
                            .append(escape(value).replace("\n", "<br>\n"))
                            .append("</").append(tag).append(">\n");
                    } else {
                        body.append(prefix).append(value).append("\n\n");
                    }
                }
            }
            if (html) body.append("</body></html>");
            body.flush();
            archive.closeEntry();
            for (String file : files) {
                archive.putNextEntry(new ZipEntry("media/" + file));
                try (InputStream source = new java.io.FileInputStream(new File(media, file))) {
                    copy(source, archive);
                }
                archive.closeEntry();
            }
        }
    }

    private static long copy(InputStream source, OutputStream target) throws IOException {
        byte[] buffer = new byte[64 * 1024];
        long count = 0;
        int length;
        while ((length = source.read(buffer)) != -1) {
            target.write(buffer, 0, length);
            count += length;
        }
        return count;
    }

    private static String markdownLabel(String value) {
        return value.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]").replace('\n', ' ');
    }

    private static String escape(String value) {
        return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace("\"", "&quot;");
    }

    private TextWatcher watcher(Runnable changedText) {
        return new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence text, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence text, int start, int before, int count) {
                changedText.run();
            }
            @Override public void afterTextChanged(Editable text) {}
        };
    }

    private void showKeyboard(EditText field) {
        field.requestFocus();
        field.post(() -> {
            if (field.isFocused()) getSystemService(InputMethodManager.class)
                .showSoftInput(field, InputMethodManager.SHOW_IMPLICIT);
        });
    }

    private void hideKeyboard() {
        View focus = getCurrentFocus();
        if (focus != null) getSystemService(InputMethodManager.class)
            .hideSoftInputFromWindow(focus.getWindowToken(), 0);
    }

    private void toast(String message) { Toast.makeText(this, message, Toast.LENGTH_SHORT).show(); }
}
