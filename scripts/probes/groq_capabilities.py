"""Validate the Groq capabilities used in the course: tool calling, strict structured
outputs, vision, speech-to-text (and text-to-speech to produce a test sample).

Usage: uv run python scripts/probes/groq_capabilities.py
Writes nothing secret; prints model ids, timings and results only.
"""

from __future__ import annotations

import base64
import io
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(base_url=os.environ["LLM_BASE_URL"], api_key=os.environ["LLM_API_KEY"])
TEXT_MODEL = os.environ.get("LLM_MODEL", "openai/gpt-oss-20b")
VISION_MODEL = "qwen/qwen3.8-27b"
OUT = Path(".cache/probes")
OUT.mkdir(parents=True, exist_ok=True)
results: dict[str, str] = {}


def section(name):
    def wrap(fn):
        print(f"\n=== {name}")
        t0 = time.perf_counter()
        try:
            fn()
            results[name] = f"OK ({time.perf_counter() - t0:.1f}s)"
        except Exception as exc:  # report and continue with the other probes
            results[name] = f"FAILED: {type(exc).__name__}: {str(exc)[:300]}"
        print(results[name])
        return fn
    return wrap


@section("tool calling")
def _():
    tools = [{
        "type": "function",
        "function": {
            "name": "get_equipment_status",
            "description": "Return the live status of an equipment item by its tag.",
            "parameters": {
                "type": "object",
                "properties": {"tag": {"type": "string", "description": "Equipment tag, e.g. P-104"}},
                "required": ["tag"],
            },
        },
    }]
    messages = [{"role": "user", "content": "Quel est l'état actuel de la pompe P-104 ?"}]
    r = client.chat.completions.create(model=TEXT_MODEL, messages=messages, tools=tools, tool_choice="auto")
    call = r.choices[0].message.tool_calls[0]
    print("model requested:", call.function.name, call.function.arguments)
    messages += [r.choices[0].message.model_dump(exclude_none=True),
                 {"role": "tool", "tool_call_id": call.id,
                  "content": json.dumps({"tag": "P-104", "state": "running", "vibration_mm_s": 3.1})}]
    final = client.chat.completions.create(model=TEXT_MODEL, messages=messages, tools=tools)
    print("final answer:", final.choices[0].message.content.strip()[:200])


@section("strict structured output (json_schema)")
def _():
    schema = {
        "type": "object",
        "properties": {
            "equipment": {"type": "string"},
            "fault_code": {"type": "string"},
            "severity": {"type": "string", "enum": ["low", "medium", "high"]},
            "actions": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["equipment", "fault_code", "severity", "actions"],
        "additionalProperties": False,
    }
    r = client.chat.completions.create(
        model=TEXT_MODEL,
        messages=[{"role": "user", "content": "Extract the incident: pump P-104 stopped with code E-07 "
                   "(cavitation), production halted 3 hours; filter cleaned and pressure sensor added."}],
        response_format={"type": "json_schema", "json_schema": {"name": "incident", "strict": True, "schema": schema}},
    )
    data = json.loads(r.choices[0].message.content)
    assert set(data) == set(schema["required"]), data
    print(json.dumps(data, ensure_ascii=False))


@section("vision")
def _():
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (640, 260), "white")
    d = ImageDraw.Draw(img)
    d.rectangle((20, 90, 180, 170), outline="black", width=3); d.text((45, 122), "TANK T-01", fill="black")
    d.line((180, 130, 300, 130), fill="black", width=3); d.text((205, 105), "FILTER F-3", fill="black")
    d.rectangle((300, 90, 460, 170), outline="black", width=3); d.text((330, 122), "PUMP P-104", fill="black")
    d.line((460, 130, 600, 130), fill="black", width=3); d.text((480, 105), "to header", fill="black")
    buf = io.BytesIO(); img.save(buf, format="PNG")
    (OUT / "diagram.png").write_bytes(buf.getvalue())
    b64 = base64.b64encode(buf.getvalue()).decode()
    r = client.chat.completions.create(
        model=VISION_MODEL,
        messages=[{"role": "user", "content": [
            {"type": "text", "text": "List the equipment tags in this process diagram, in flow order. Reply briefly."},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
        ]}],
    )
    print("vision answer:", r.choices[0].message.content.strip()[:300])


@section("text-to-speech (orpheus)")
def _():
    speech = client.audio.speech.create(
        model="canopylabs/orpheus-v1-english", voice="troy", response_format="wav",
        input="Pump P one zero four stopped with fault code E zero seven. Clean the suction filter.",
    )
    (OUT / "sample.wav").write_bytes(speech.read())
    print("wav bytes:", (OUT / "sample.wav").stat().st_size)


@section("speech-to-text (whisper)")
def _():
    # Prefer AUDIO_SAMPLE, then the TTS output, then any downloaded public-domain clip.
    candidates = [Path(p) for p in [os.environ.get("AUDIO_SAMPLE", "")] if p]
    candidates += [OUT / "sample.wav", *sorted(OUT.glob("*.ogg"))]
    samples = [p for p in candidates if p.exists()]
    if not samples:
        raise FileNotFoundError("no audio sample; set AUDIO_SAMPLE or put a .wav/.ogg in .cache/probes/")
    for path in samples:
        with path.open("rb") as f:
            tr = client.audio.transcriptions.create(
                model="whisper-large-v3-turbo", file=f, response_format="verbose_json")
        print(f"{path.name}: transcript={tr.text.strip()!r} language={getattr(tr, 'language', '?')} "
              f"duration={getattr(tr, 'duration', '?')}")


print("\nSUMMARY")
for k, v in results.items():
    print(f"- {k}: {v}")
# TTS is optional: Orpheus requires a one-time terms acceptance in the Groq console.
required = {k: v for k, v in results.items() if not k.startswith("text-to-speech")}
sys.exit(0 if all(v.startswith("OK") for v in required.values()) else 1)
