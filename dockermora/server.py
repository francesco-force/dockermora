import asyncio
import os
import subprocess
import tempfile
import edge_tts
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

app = FastAPI()
API_TOKEN = os.getenv("MORA_TTS_TOKEN", "")
VOICE = os.getenv("EDGE_VOICE", "it-IT-DiegoNeural")

class TTSRequest(BaseModel):
    text: str

@app.get("/health")
def health():
    return {"ok": True, "voice": VOICE}

async def synth_edge(text: str, out_mp3: str) -> None:
    communicate = edge_tts.Communicate(
        text=text,
        voice=VOICE,
        rate="-12%",
        pitch="-15Hz"
    )
    await communicate.save(out_mp3)

@app.post("/tts")
async def tts(req: TTSRequest, authorization: str | None = Header(default=None)):
    if API_TOKEN and authorization != f"Bearer {API_TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")

    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty text")

    with tempfile.TemporaryDirectory() as tmp:
        mp3_path = os.path.join(tmp, "base.mp3")
        ogg_path = os.path.join(tmp, "mora.ogg")
        await synth_edge(text[:1200], mp3_path)

        subprocess.run(
            [
                "ffmpeg", "-y", "-i", mp3_path,
                "-af", "lowpass=f=2800,aecho=0.5:0.35:55:0.2",
                "-c:a", "libopus", "-b:a", "48k",
                ogg_path
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        with open(ogg_path, "rb") as f:
            data = f.read()
        return Response(content=data, media_type="audio/ogg")