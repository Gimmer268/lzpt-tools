package com.gimmer268.a7r2uipc;

import android.app.Activity;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Environment;
import android.view.KeyEvent;
import android.view.View;

import java.io.File;
import java.io.FileOutputStream;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

public class ProbeActivity extends Activity {
    private static final int BLOG_ID = 0x000301d7;
    private static final String[] OPTIONS = {
        "1. Native ABI self-test",
        "2. QUERY G_CHK_CMP 0404/0001",
        "3. QUERY G_CHK_ERR_PRM 0404/0002",
        "4. Drain pending reply",
        "5. Exit"
    };

    private ProbeView view;
    private boolean libraryReady;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        view = new ProbeView();
        view.setFocusable(true);
        view.setFocusableInTouchMode(true);
        view.requestFocus();
        setContentView(view);
        append("A7R2 UIPC probe. No native code has run yet.\n"
            + "Wheel/D-pad: select. Centre: run. MENU: exit.");
    }

    private final class ProbeView extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final StringBuilder body = new StringBuilder();
        private int selected;
        private boolean busy;

        ProbeView() {
            super(ProbeActivity.this);
            paint.setTypeface(Typeface.MONOSPACE);
        }

        void appendText(String text) {
            body.append(text);
            if (body.length() > 24000) {
                body.delete(0, body.length() - 20000);
            }
            postInvalidate();
        }

        void setBusy(boolean value) {
            busy = value;
            postInvalidate();
        }

        @Override
        protected void onDraw(Canvas canvas) {
            canvas.drawColor(Color.BLACK);
            int pad = 22;
            int y = 34;
            paint.setTypeface(Typeface.DEFAULT_BOLD);
            paint.setTextSize(22);
            paint.setColor(0xFFF2B85C);
            canvas.drawText("A7R2 UIPC Probe  v0.7  READ-ONLY", pad, y, paint);
            y += 34;

            paint.setTextSize(17);
            for (int i = 0; i < OPTIONS.length; i++) {
                paint.setColor(i == selected ? Color.WHITE : 0xFFB9B9B9);
                paint.setTypeface(i == selected ? Typeface.DEFAULT_BOLD : Typeface.MONOSPACE);
                canvas.drawText((i == selected ? "> " : "  ") + OPTIONS[i], pad, y, paint);
                y += 27;
            }

            y += 5;
            paint.setTypeface(Typeface.MONOSPACE);
            paint.setTextSize(14);
            paint.setColor(busy ? 0xFFFFC04D : 0xFF70D38A);
            canvas.drawText(busy ? "BUSY" : "IDLE", pad, y, paint);
            y += 25;

            paint.setColor(0xFFE0E0E0);
            String[] lines = body.toString().split("\n", -1);
            int lineHeight = 18;
            int start = Math.max(0, lines.length - Math.max(1, (getHeight() - y - 10) / lineHeight));
            for (int i = start; i < lines.length; i++) {
                canvas.drawText(lines[i], pad, y, paint);
                y += lineHeight;
            }
        }

        @Override
        public boolean onKeyDown(int keyCode, KeyEvent event) {
            if (busy) {
                return true;
            }
            int scan = event.getScanCode();
            if (isUp(keyCode, scan)) {
                selected = (selected + OPTIONS.length - 1) % OPTIONS.length;
                invalidate();
                return true;
            }
            if (isDown(keyCode, scan)) {
                selected = (selected + 1) % OPTIONS.length;
                invalidate();
                return true;
            }
            if (isMenu(keyCode, scan)) {
                finish();
                return true;
            }
            if (isCentre(keyCode, scan)) {
                execute(selected);
                return true;
            }
            return super.onKeyDown(keyCode, event);
        }
    }

    private static boolean isUp(int keyCode, int scan) {
        return keyCode == KeyEvent.KEYCODE_DPAD_UP || keyCode == KeyEvent.KEYCODE_DPAD_LEFT
            || scan == 103 || scan == 105 || scan == 523 || scan == 526;
    }

    private static boolean isDown(int keyCode, int scan) {
        return keyCode == KeyEvent.KEYCODE_DPAD_DOWN || keyCode == KeyEvent.KEYCODE_DPAD_RIGHT
            || scan == 108 || scan == 106 || scan == 522 || scan == 525;
    }

    private static boolean isCentre(int keyCode, int scan) {
        return keyCode == KeyEvent.KEYCODE_DPAD_CENTER || keyCode == KeyEvent.KEYCODE_ENTER
            || scan == 232;
    }

    private static boolean isMenu(int keyCode, int scan) {
        return keyCode == KeyEvent.KEYCODE_BACK || keyCode == KeyEvent.KEYCODE_MENU || scan == 514;
    }

    private void append(final String text) {
        runOnUiThread(new Runnable() {
            public void run() {
                view.appendText(text.endsWith("\n") ? text : text + "\n");
            }
        });
    }

    private boolean ensureNative() {
        if (libraryReady) {
            return true;
        }
        try {
            System.loadLibrary("a7r2uipc");
            libraryReady = true;
            append("JNI loaded.");
            return true;
        } catch (Throwable t) {
            append("JNI load failed: " + t);
            return false;
        }
    }

    private void execute(int option) {
        if (option == 4) {
            finish();
            return;
        }
        if (!ensureNative()) {
            return;
        }
        view.setBusy(true);
        final int selected = option;
        append("\n\n=== " + OPTIONS[selected] + " ===");
        new Thread(new Runnable() {
            public void run() {
                try {
                    if (selected == 0) {
                        append(nativeSelfTest());
                    } else if (selected == 1) {
                        query(0x0404, 0x0001, "G_CHK_CMP-0404-0001");
                    } else if (selected == 2) {
                        query(0x0404, 0x0002, "G_CHK_ERR_PRM-0404-0002");
                    } else if (selected == 3) {
                        drain();
                    }
                } catch (Throwable t) {
                    append("ERROR: " + t);
                } finally {
                    runOnUiThread(new Runnable() {
                        public void run() {
                            view.setBusy(false);
                        }
                    });
                }
            }
        }, "uipc-probe").start();
    }

    private void queue(int block, int code, int id, String label) throws Exception {
        String result = nativeQueue(block, code, id);
        if (result == null) {
            append("Queue error: " + nativeLastError());
            return;
        }
        append(label + ": " + result);
    }

    private void query(int block, int code, String label) throws Exception {
        queue(block, code, BLOG_ID, label);
        append("Reading synchronized reply...");
        drain();
    }

    private void drain() throws Exception {
        byte[] data = nativeDrainReply();
        if (data == null) {
            append("No pending reply: " + nativeLastError());
            return;
        }
        append("reply bytes=" + data.length);
        StringBuilder hex = new StringBuilder();
        for (int i = 0; i < Math.min(data.length, 96); i++) {
            hex.append(String.format("%02x", data[i] & 0xff));
            if ((i & 15) == 15) hex.append('\n'); else hex.append(' ');
        }
        append(hex.toString());
        append("Saved: " + save("reply-" + stamp() + ".bin", data));
    }

    private String save(String name, byte[] data) {
        File dir = null;
        try {
            dir = new File(Environment.getExternalStorageDirectory(), "A7R2-UIPC");
            if (!dir.isDirectory() && !dir.mkdirs()) dir = null;
        } catch (Throwable ignored) {
        }
        if (dir == null) dir = getFilesDir();
        File file = new File(dir, name);
        try {
            FileOutputStream out = new FileOutputStream(file);
            try {
                out.write(data);
                out.getFD().sync();
            } finally {
                out.close();
            }
            return file.getAbsolutePath();
        } catch (Throwable t) {
            return "failed: " + t;
        }
    }

    private static String stamp() {
        return new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(new Date());
    }

    private native String nativeSelfTest();
    private native String nativeQueue(int block, int code, int id);
    private native byte[] nativeDrainReply();
    private native String nativeLastError();
}
