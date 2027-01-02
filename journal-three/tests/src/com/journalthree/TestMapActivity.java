package com.journalthree;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.widget.Button;

public final class TestMapActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        if (getIntent().getData() == null ||
                !"geo:0,0?q=-31.950000%2C115.860000".equals(getIntent().getData().toString())) {
            finish();
            return;
        }
        Button point = new Button(this);
        point.setText("选择偏移后的地图点");
        point.setOnClickListener(view -> {
            Intent share = new Intent(Intent.ACTION_SEND).setType("text/plain")
                .putExtra(Intent.EXTRA_TEXT, "Dropped pin\nhttps://www.google.com/maps/search/?api=1&query=-31.92%2C115.89");
            startActivity(Intent.createChooser(share, null));
        });
        setContentView(point);
    }
}
