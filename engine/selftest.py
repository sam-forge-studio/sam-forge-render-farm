"""Fails in the first minute, not after the video, when a package or tool is broken."""
import subprocess, tempfile, wave
import cairosvg
from faster_whisper.audio import decode_audio

def run():
    path = tempfile.mkdtemp() + "/test.wav"
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(bytes(4800))
    decode_audio(path)                                      # the caption timing reads audio this way
    cairosvg.svg2png(bytestring=b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8"/></svg>')
    subprocess.run(["ffmpeg", "-version"], check=True, capture_output=True)
