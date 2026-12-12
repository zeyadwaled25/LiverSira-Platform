# nlp-models-v1

The model files of the LiverSira report (NLP) pipeline. They are gitignored in [LiverSira-AI](https://github.com/zeyadwaled25/LiverSira-AI), so they are kept here, and the `deploy` workflow downloads them for the Hugging Face deployment.

| Asset | Path in LiverSira-AI | SHA-256 |
|---|---|---|
| `learned_presence_word_logreg_final.joblib` | `results/nlp/final_test/learned_presence_word_logreg_final.joblib` | `333d4e2aed0c93e3add9934e662b4461ae0db6bf6c8de49eb04f3a61f49ea19a` |
| `model.safetensors` | `models/transformers/extraction/clinicalbert/seed42/model.safetensors` | `8145de7fcecfc01202b15947c0cd143c171dde14ea1f8430c92ef0768f944b3c` |
| `tokenizer.json` | `models/transformers/extraction/clinicalbert/seed42/tokenizer.json` | `cb26b43c98e8266ae3e99c2a583cf8315d73b33a17e6b20b4df7ff1f22392d34` |
| `tokenizer_config.json` | `models/transformers/extraction/clinicalbert/seed42/tokenizer_config.json` | `f2798e35c25f42f2183aa52a2f9ad1cb28509c09744b862298ba7633fce54d91` (with LF line ends) |

The hashes are the ones in `results/nlp/phase8/candidates_freeze.json`, and `deploy/huggingface/make_space.py` refuses a file that does not match them. A `.joblib` file is a Python pickle: load it only after checking its hash.

### Licence

These weights were trained on report text from AbdomenAtlas 3.0 Mini (Bassi et al., "RadGPT: Constructing 3D Image-Text Tumor Datasets", ICCV 2025), which is distributed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). They are shared under the same licence: non-commercial use only, with attribution, and under the same terms. The extraction model is fine-tuned from Bio_ClinicalBERT (Alsentzer et al., 2019). The MIT licence of the code does not cover these files.

They are a graduation project's research models, not a medical device: not for clinical decisions.
