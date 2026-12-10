# Face detector model

`blaze_face_full_range.tflite` is Google's MediaPipe BlazeFace full-range face
detector.

- Source: https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_full_range/float16/1/blaze_face_full_range.tflite
- Used for: stable active-speaker crop selection for 9:16 reframing
- Fallback: OpenCV Haar cascade if MediaPipe or this model cannot be loaded

MediaPipe is distributed by Google under the Apache License 2.0. Confirm the
upstream model card and license terms before redistributing this asset in a
commercial product.
