package com.journalthree;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.ImageDecoder;
import android.os.Build;
import android.util.Log;

import java.io.File;
import java.io.IOException;

final class PhotoPreview {
    private PhotoPreview() {}

    static Bitmap decode(File file, int maximumSide) {
        if (!file.isFile()) return null;
        if (Build.VERSION.SDK_INT >= 28) {
            try {
                return ImageDecoder.decodeBitmap(ImageDecoder.createSource(file), (decoder, info, source) -> {
                    int side = Math.max(info.getSize().getWidth(), info.getSize().getHeight());
                    decoder.setTargetSampleSize(sampleSize(side, maximumSide));
                    decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
                });
            } catch (IOException | IllegalArgumentException error) {
                Log.w("JournalThree", "ImageDecoder could not read attachment", error);
            }
        }
        BitmapFactory.Options options = new BitmapFactory.Options();
        options.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(file.getPath(), options);
        int side = Math.max(options.outWidth, options.outHeight);
        if (side <= 0) return null;
        options.inSampleSize = sampleSize(side, maximumSide);
        options.inJustDecodeBounds = false;
        return BitmapFactory.decodeFile(file.getPath(), options);
    }

    private static int sampleSize(int side, int maximumSide) {
        int sample = 1;
        while ((side - 1) / sample >= maximumSide) sample *= 2;
        return sample;
    }
}
