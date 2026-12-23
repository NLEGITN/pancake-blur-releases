# 👁 Watch the gameplay: the recognition model

`gameplay-eyes-1.onnx` in two parts (GitHub keeps files under 100 MB). The Pancake Blur app downloads and joins them when you press Get it.

It is the picture half of **SigLIP 2 ViT-B/16 224** by Google (Copyright Google LLC, https://github.com/google-research/big_vision),
used under the Apache License 2.0 (see `LICENSE`). Changed: only the picture half, converted to ONNX in half precision, takes 8-bit pictures.

sha256 of the joined file: `238b9611fe0cbc6f8c961fcc2ad0074d74d7c0f556842d7c62daf9d51232b21f`

# 🎧 The hearing model

`gameplay-ears-1.onnx` tells gunfire, explosions, crashes, sirens, screams and laughing apart. It is **CED mini** by Xiaomi
(https://huggingface.co/mispeech/ced-mini), used under the Apache License 2.0 (see `LICENSE`), in the ONNX form with 8-bit
weights made by the sherpa-onnx project (https://huggingface.co/k2-fsa/sherpa-onnx-ced-mini-audio-tagging-2024-04-19). The file is not changed.

sha256: `ff29f39f9fbe637f72535160e9d006d61d872fdab0fce838672265b9b38cf946`
