#!/usr/bin/env python3
"""Run a layered ASR workflow and normalize results for video-use.

Default policy:
1. local whisper.cpp + Doubao as the normal review pair
2. ElevenLabs Scribe is a sharp optional peer, paired with either Doubao or
   local Whisper for disputed segments / word-level cut checks. It is not run
   as a third full-pass provider by default.

Each provider writes its raw result plus a normalized JSON containing top-level
`words`, which can be passed to video-use `timeline_view.py --transcript`.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_WHISPER = "/opt/homebrew/bin/whisper-cli"
DEFAULT_MODEL = "~/.cache/whisper.cpp/models/ggml-large-v3-turbo.bin"
DEFAULT_VIDEO_USE = "~/Developer/video-use"
DOUBAO_FLASH_URL = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/recognize/flash"


@dataclass
class ProviderResult:
    name: str
    ok: bool
    raw_path: Path | None = None
    normalized_path: Path | None = None
    text: str = ""
    error: str = ""


def run(cmd: list[str], cwd: Path | None = None) -> None:
    subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=True)


def load_env(paths: list[Path]) -> dict[str, str]:
    env = dict(os.environ)
    for path in paths:
        if not path.exists():
            continue
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            env.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    return env


def extract_audio(video: Path, wav: Path) -> None:
    wav.parent.mkdir(parents=True, exist_ok=True)
    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video),
        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
        str(wav),
    ])


def sec(ms: int | float | None) -> float:
    return float(ms or 0) / 1000.0


def whisper_time(value: str) -> float:
    value = value.strip().replace(",", ".")
    parts = value.split(":")
    if len(parts) == 3:
        h, m, s = parts
        return int(h) * 3600 + int(m) * 60 + float(s)
    if len(parts) == 2:
        m, s = parts
        return int(m) * 60 + float(s)
    return float(value)


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def segment_word(text: str, start: float, end: float, provider: str, speaker: str | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {
        "text": normalize_text(text),
        "start": start,
        "end": max(end, start),
        "type": "word",
        "provider": provider,
    }
    if speaker:
        item["speaker_id"] = speaker
    return item


def chunk_cjk_words(raw_words: list[dict[str, Any]], provider: str, max_chars: int = 8) -> list[dict[str, Any]]:
    """Group char-level Chinese ASR words into readable chunks for video-use.

    Doubao often returns Chinese at character granularity. video-use's packer
    joins `words[].text` with spaces, so char-level output becomes unreadable.
    We keep raw provider JSON separately and expose chunked tokens here.
    """
    chunks: list[dict[str, Any]] = []
    buf: list[str] = []
    start: float | None = None
    end: float | None = None
    speaker: str | None = None
    punctuation = set("，。！？；：、,.!?;:")

    def flush() -> None:
        nonlocal buf, start, end, speaker
        text = "".join(buf).strip()
        if text and start is not None:
            chunks.append(segment_word(text, start, end or start, provider, speaker))
        buf = []
        start = None
        end = None
        speaker = None

    for w in raw_words:
        text = str(w.get("text") or "").strip()
        if not text:
            continue
        ws = sec(w.get("start_time")) if "start_time" in w else float(w.get("start", 0) or 0)
        we = sec(w.get("end_time")) if "end_time" in w else float(w.get("end", ws) or ws)
        if start is None:
            start = ws
            speaker = w.get("speaker_id") or w.get("speaker")
        buf.append(text)
        end = we
        if text in punctuation or len("".join(buf)) >= max_chars:
            flush()
    flush()
    return chunks


def write_normalized(
    path: Path,
    provider: str,
    source: Path,
    text: str,
    words: list[dict[str, Any]],
    raw_path: Path | None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "provider": provider,
        "source": str(source),
        "text": normalize_text(text),
        "words": words,
        "raw_path": str(raw_path) if raw_path else None,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def run_local(video: Path, outdir: Path, whisper: str, model: str, language: str, prompt: str) -> ProviderResult:
    provider = "local"
    provider_dir = outdir / provider
    provider_dir.mkdir(parents=True, exist_ok=True)
    wav = provider_dir / "audio.wav"
    raw_prefix = provider_dir / "asr"
    raw_json = provider_dir / "asr.json"
    normalized = provider_dir / "video-use-transcript.json"

    try:
        extract_audio(video, wav)
        cmd = [
            str(Path(whisper).expanduser()),
            "-m", str(Path(model).expanduser()),
            "-f", str(wav),
            "-l", language,
            "-oj", "-osrt",
            "-of", str(raw_prefix),
            "-np",
        ]
        if prompt:
            cmd.extend(["--prompt", prompt, "--carry-initial-prompt"])
        run(cmd)
        data = json.loads(raw_json.read_text(encoding="utf-8"))
        segments = data.get("transcription", [])
        words: list[dict[str, Any]] = []
        texts: list[str] = []
        for seg in segments:
            text = normalize_text(seg.get("text", ""))
            if not text:
                continue
            offsets = seg.get("offsets") or {}
            if offsets:
                start = sec(offsets.get("from"))
                end = sec(offsets.get("to"))
            else:
                timestamps = seg.get("timestamps") or {}
                start = whisper_time(timestamps.get("from", "0"))
                end = whisper_time(timestamps.get("to", str(start)))
            words.append(segment_word(text, start, end, provider))
            texts.append(text)
        write_normalized(normalized, provider, video, "".join(texts), words, raw_json)
        return ProviderResult(provider, True, raw_json, normalized, "".join(texts))
    except Exception as exc:  # noqa: BLE001
        return ProviderResult(provider, False, error=str(exc))


def doubao_headers(api_key: str, resource_id: str, request_id: str) -> dict[str, str]:
    return {
        "Content-Type": "application/json",
        "X-Api-Key": api_key,
        "X-Api-Resource-Id": resource_id,
        "X-Api-Request-Id": request_id,
        "X-Api-Sequence": "-1",
    }


def run_doubao_flash(video: Path, outdir: Path, env: dict[str, str], language: str) -> ProviderResult:
    provider = "doubao"
    provider_dir = outdir / provider
    provider_dir.mkdir(parents=True, exist_ok=True)
    wav = provider_dir / "audio.wav"
    raw_json = provider_dir / "raw.json"
    normalized = provider_dir / "video-use-transcript.json"
    api_key = env.get("DOUBAO_API_KEY", "")
    resource_id = env.get("DOUBAO_RESOURCE_ID", "volc.bigasr.auc_turbo")
    if not api_key:
        return ProviderResult(provider, False, error="DOUBAO_API_KEY missing")

    try:
        extract_audio(video, wav)
        audio_b64 = base64.b64encode(wav.read_bytes()).decode("ascii")
        request_id = str(uuid.uuid4())
        body = {
            "user": {"uid": env.get("DOUBAO_UID", "xunova")},
            "audio": {
                "data": audio_b64,
                "format": "wav",
                "rate": 16000,
                "bits": 16,
                "channel": 1,
            },
            "request": {
                "model_name": "bigmodel",
                "enable_itn": True,
                "enable_punc": True,
                "show_utterances": True,
            },
        }
        if language:
            body["audio"]["language"] = "zh-CN" if language == "zh" else language
        req = urllib.request.Request(
            DOUBAO_FLASH_URL,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers=doubao_headers(api_key, resource_id, request_id),
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=1800) as resp:
            headers = dict(resp.headers.items())
            payload = json.loads(resp.read().decode("utf-8") or "{}")
        status = headers.get("X-Api-Status-Code", "")
        if status and status != "20000000":
            raise RuntimeError(f"Doubao status {status}: {headers.get('X-Api-Message', '')}")
        raw_json.write_text(json.dumps({"headers": headers, "body": payload}, ensure_ascii=False, indent=2), encoding="utf-8")

        result = payload.get("result", payload)
        text = normalize_text(result.get("text", ""))
        raw_words: list[dict[str, Any]] = []
        for utt in result.get("utterances", []) or []:
            speaker = utt.get("speaker_id") or utt.get("speaker")
            for w in utt.get("words", []) or []:
                w2 = dict(w)
                if speaker and "speaker_id" not in w2:
                    w2["speaker_id"] = speaker
                raw_words.append(w2)
        if raw_words:
            words = chunk_cjk_words(raw_words, provider)
        else:
            words = [
                segment_word(
                    normalize_text(utt.get("text", "")),
                    sec(utt.get("start_time")),
                    sec(utt.get("end_time")),
                    provider,
                    utt.get("speaker_id") or utt.get("speaker"),
                )
                for utt in result.get("utterances", []) or []
                if normalize_text(utt.get("text", ""))
            ]
        if not text:
            text = "".join(w["text"] for w in words)
        write_normalized(normalized, provider, video, text, words, raw_json)
        return ProviderResult(provider, True, raw_json, normalized, text)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        return ProviderResult(provider, False, error=f"HTTP {exc.code}: {detail}")
    except Exception as exc:  # noqa: BLE001
        return ProviderResult(provider, False, error=str(exc))


def run_elevenlabs(video: Path, outdir: Path, env: dict[str, str], video_use_root: Path, language: str) -> ProviderResult:
    provider = "elevenlabs"
    provider_dir = outdir / provider
    edit_dir = provider_dir / "edit"
    raw_json = edit_dir / "transcripts" / f"{video.stem}.json"
    normalized = provider_dir / "video-use-transcript.json"
    if not env.get("ELEVENLABS_API_KEY"):
        return ProviderResult(provider, False, error="ELEVENLABS_API_KEY missing")
    try:
        provider_dir.mkdir(parents=True, exist_ok=True)
        local_env = dict(os.environ)
        local_env.update(env)
        cmd = [
            "uv", "run", "python", "helpers/transcribe.py",
            str(video),
            "--edit-dir", str(edit_dir),
        ]
        if language:
            cmd.extend(["--language", "zh" if language == "zh" else language])
        subprocess.run(cmd, cwd=str(video_use_root), env=local_env, check=True)
        data = json.loads(raw_json.read_text(encoding="utf-8"))
        text = normalize_text(data.get("text", ""))
        words = data.get("words", [])
        write_normalized(normalized, provider, video, text, words, raw_json)
        return ProviderResult(provider, True, raw_json, normalized, text)
    except Exception as exc:  # noqa: BLE001
        return ProviderResult(provider, False, error=str(exc))


def choose_primary(results: list[ProviderResult], preferred: str) -> ProviderResult | None:
    if preferred != "auto":
        return next((r for r in results if r.ok and r.name == preferred), None)
    for name in ["doubao", "local", "elevenlabs"]:
        hit = next((r for r in results if r.ok and r.name == name), None)
        if hit:
            return hit
    return None


def write_report(outdir: Path, video: Path, results: list[ProviderResult], primary: ProviderResult | None) -> None:
    lines = [
        "# ASR Router Report",
        "",
        f"- Video: `{video}`",
        f"- Primary transcript: `{primary.name if primary else 'none'}`",
        "",
        "| Provider | Status | Text length | Normalized JSON | Raw | Error |",
        "|---|---:|---:|---|---|---|",
    ]
    for r in results:
        lines.append(
            "| {name} | {status} | {length} | {norm} | {raw} | {err} |".format(
                name=r.name,
                status="ok" if r.ok else "failed",
                length=len(r.text or ""),
                norm=f"`{r.normalized_path}`" if r.normalized_path else "-",
                raw=f"`{r.raw_path}`" if r.raw_path else "-",
                err=(r.error or "").replace("|", "\\|")[:180] or "-",
            )
        )
    lines.extend([
        "",
        "## Policy",
        "",
        "- Local Whisper is the free/private baseline.",
        "- Doubao is the preferred Chinese/domain-term backbone when available.",
        "- ElevenLabs Scribe is a sharp optional peer for disputed snippets or word-level cut checks.",
        "- Do not run local + Doubao + ElevenLabs as a full three-provider chain by default; use either local + Doubao, Doubao + ElevenLabs, or local + ElevenLabs.",
        "- If ElevenLabs balance/quota fails, continue with Doubao + local.",
        "- Do not overwrite source media. Provider raw outputs are preserved for later review.",
        "",
    ])
    (outdir / "asr-router-report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--outdir", type=Path, default=None)
    parser.add_argument("--providers", default="local,doubao", help="Provider pair to run. Defaults to local,doubao. Use doubao,elevenlabs or local,elevenlabs for precision checks.")
    parser.add_argument("--primary", default="auto", choices=["auto", "local", "doubao", "elevenlabs"])
    parser.add_argument("--language", default="zh")
    parser.add_argument("--whisper", default=DEFAULT_WHISPER)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--prompt", default="")
    parser.add_argument("--video-use-root", type=Path, default=Path(DEFAULT_VIDEO_USE).expanduser())
    parser.add_argument("--install-video-use-transcript", action="store_true", help="Copy primary normalized JSON to <video_parent>/edit/transcripts/<video_stem>.json")
    args = parser.parse_args()

    video = args.video.expanduser().resolve()
    if not video.exists():
        sys.exit(f"video not found: {video}")
    outdir = (args.outdir or (video.parent / "edit" / "asr-router")).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    env = load_env([
        args.video_use_root / ".env",
        Path.cwd() / ".env",
        Path.home() / ".config/asr-router.env",
    ])

    requested = [p.strip() for p in args.providers.split(",") if p.strip()]
    results: list[ProviderResult] = []
    for provider in requested:
        if provider == "local":
            results.append(run_local(video, outdir, args.whisper, args.model, args.language, args.prompt))
        elif provider == "doubao":
            results.append(run_doubao_flash(video, outdir, env, args.language))
        elif provider == "elevenlabs":
            results.append(run_elevenlabs(video, outdir, env, args.video_use_root.expanduser().resolve(), args.language))
        else:
            results.append(ProviderResult(provider, False, error=f"unknown provider: {provider}"))

    primary = choose_primary(results, args.primary)
    if primary and primary.normalized_path:
        merged = outdir / "merged.video-use.json"
        shutil.copyfile(primary.normalized_path, merged)
        if args.install_video_use_transcript:
            dest = video.parent / "edit" / "transcripts" / f"{video.stem}.json"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(primary.normalized_path, dest)

    write_report(outdir, video, results, primary)

    summary = {
        "video": str(video),
        "outdir": str(outdir),
        "primary": primary.name if primary else None,
        "results": [
            {
                "provider": r.name,
                "ok": r.ok,
                "normalized": str(r.normalized_path) if r.normalized_path else None,
                "error": r.error,
            }
            for r in results
        ],
        "report": str(outdir / "asr-router-report.md"),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
