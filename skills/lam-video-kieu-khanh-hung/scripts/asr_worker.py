"""Chép lời một file wav 16 kHz mono bằng faster-whisper, ra danh sách từ có mốc thời gian.

Chạy bằng Python của venv ASR (footage.py gọi), không chạy tay:
    <venv-python> -I asr_worker.py <wav> <out.json> <model> <device> <compute_type> <language> [prompt]

Đọc wav bằng module `wave` rồi đưa mảng numpy vào model, vì bản PyAV đi kèm faster-whisper
có lúc không mở được file trên Windows (lỗi `metadata_errors`).
"""
import json
import sys
import time
import wave

import numpy as np
from faster_whisper import WhisperModel


def main() -> None:
    wav_path, out_path, model_name, device, compute_type, language = sys.argv[1:7]
    prompt = sys.argv[7] if len(sys.argv) > 7 and sys.argv[7] else None
    with wave.open(wav_path) as handle:
        if handle.getframerate() != 16000 or handle.getnchannels() != 1 or handle.getsampwidth() != 2:
            raise SystemExit("asr_worker cần wav 16 kHz, mono, 16-bit")
        audio = np.frombuffer(handle.readframes(handle.getnframes()), np.int16).astype(np.float32) / 32768
    started = time.time()
    model = WhisperModel(model_name, device=device, compute_type=compute_type)
    segments, info = model.transcribe(
        audio,
        language=language,
        word_timestamps=True,
        vad_filter=False,
        condition_on_previous_text=False,
        initial_prompt=prompt,
    )
    words = []
    for segment in segments:
        for word in segment.words or []:
            text = word.word.strip()
            if text:
                words.append({"text": text, "start": round(word.start, 3), "end": round(word.end, 3), "p": round(word.probability, 3)})
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump({"model": model_name, "language": language, "duration": round(len(audio) / 16000, 3), "words": words}, handle, ensure_ascii=False)
    print(json.dumps({"words": len(words), "seconds": round(time.time() - started, 1)}))


if __name__ == "__main__":
    main()
