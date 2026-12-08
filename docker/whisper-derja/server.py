"""Offline Tunisian ASR; no network inference, no raw audio persistence."""
import io
import threading
import wave
import numpy as np
from fastapi import FastAPI, UploadFile, File, HTTPException
from faster_whisper import WhisperModel

MODEL = WhisperModel("/models/derja-ct2", device="cpu", compute_type="int8", cpu_threads=2, num_workers=1, local_files_only=True)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
lock = threading.Lock()

@app.get("/")
def ready():
    return {"ready": True, "model": "whisper-small-tunisian-derja-ct2"}

@app.post("/inference")
def inference(file: UploadFile = File(...)):
    raw = file.file.read(2_000_001)
    if len(raw) > 2_000_000:
        raise HTTPException(400, "Audio too large")
    try:
        with wave.open(io.BytesIO(raw), "rb") as w:
            frames = w.getnframes()
            if w.getnchannels()!=1 or w.getsampwidth()!=2 or w.getframerate()!=16000 or not 0 < frames <= 480000:
                raise ValueError("Invalid format")
            pcm = w.readframes(frames)
            if len(pcm) != frames*2:
                raise ValueError("Truncated audio")
        signal = np.frombuffer(pcm, dtype="<i2").astype(np.float32)/32768.0
    except (ValueError, wave.Error, EOFError, OSError):
        raise HTTPException(400, "Invalid audio")
    if not lock.acquire(blocking=False):
        raise HTTPException(503, "Local transcription busy")
    try:
        segments, _ = MODEL.transcribe(signal, language="ar", task="transcribe", beam_size=3, condition_on_previous_text=False, vad_filter=True, temperature=0.0)
        text = " ".join(s.text.strip() for s in segments).strip()
        if not text or len(text)>2000:
            raise HTTPException(422, "No usable speech detected")
        return {"text": text}
    finally:
        lock.release()
