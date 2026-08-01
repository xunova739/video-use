"""Transcribe audio or video with Doubao ASR first, Scribe as fallback.

Extracts mono 16kHz WAV via ffmpeg, uploads to the selected ASR provider,
and writes a normalized word-timestamp JSON to <edit_dir>/transcripts/<stem>.json.

Provider selection:
    auto    Uses Doubao when DOUBAO_API_KEY is set, otherwise Scribe.
    doubao  Volcengine/Doubao big ASR flash endpoint.
    scribe  ElevenLabs Scribe endpoint.

Usage:
    python helpers/transcribe.py <video_or_audio_path>
    python helpers/transcribe.py <path> --provider doubao
    python helpers/transcribe.py <path> --edit-dir /custom/edit --force
    python helpers/transcribe.py <path> --language zh
    python helpers/transcribe.py <path> --num-speakers 2
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests


SCRIBE_URL = "https://api.elevenlabs.io/v1/speech-to-text"
DOUBAO_FLASH_URL = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/recognize/flash"
DEFAULT_DOUBAO_RESOURCE_ID = "volc.bigasr.auc_turbo"
SOURCE_METADATA_KEY = "_video_use"


@dataclass(frozen=True)
class AsrConfig:
    provider: str
    elevenlabs_api_key: str = ""
    doubao_api_key: str = ""
    doubao_app_key: str = ""
    doubao_access_key: str = ""
    doubao_resource_id: str = DEFAULT_DOUBAO_RESOURCE_ID
    doubao_uid: str = "video-use"


def source_fingerprint(source: Path) -> dict[str, Any]:
    """Return the immutable fields used to validate a transcript cache."""
    digest = hashlib.sha256()
    with source.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return {
        "source_name": source.name,
        "source_size": source.stat().st_size,
        "source_sha256": digest.hexdigest(),
    }


def transcript_cache_matches_fingerprint(
    transcript_path: Path,
    fingerprint: dict[str, Any],
) -> bool:
    """Check whether a transcript was produced from the exact source bytes."""
    try:
        payload = json.loads(transcript_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    metadata = payload.get(SOURCE_METADATA_KEY)
    if not isinstance(metadata, dict):
        return False
    return (
        metadata.get("source_size") == fingerprint.get("source_size")
        and metadata.get("source_sha256") == fingerprint.get("source_sha256")
    )


def transcript_cache_matches_source(transcript_path: Path, source: Path) -> bool:
    """Validate an existing transcript against the current source file."""
    if not transcript_path.is_file() or not source.is_file():
        return False
    try:
        payload = json.loads(transcript_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    metadata = payload.get(SOURCE_METADATA_KEY)
    if not isinstance(metadata, dict):
        return False
    if metadata.get("source_size") != source.stat().st_size:
        return False
    return transcript_cache_matches_fingerprint(
        transcript_path,
        source_fingerprint(source),
    )


def _dotenv_candidates() -> list[Path]:
    repo_env = Path(__file__).resolve().parent.parent / ".env"
    cwd_env = Path(".env")
    candidates: list[Path] = []
    for candidate in [repo_env, cwd_env]:
        if candidate not in candidates:
            candidates.append(candidate)
    return candidates


def _parse_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_env_values() -> dict[str, str]:
    values: dict[str, str] = {}
    for candidate in _dotenv_candidates():
        values.update(_parse_dotenv(candidate))
    values.update({k: v for k, v in os.environ.items() if v})
    return values


def resolve_asr_config(provider: str = "auto") -> AsrConfig:
    env = load_env_values()
    provider = (
        provider
        or env.get("VIDEO_USE_ASR_PROVIDER")
        or env.get("ASR_PROVIDER")
        or "auto"
    ).lower()

    doubao_api_key = env.get("DOUBAO_API_KEY", "")
    doubao_app_key = env.get("DOUBAO_APP_KEY", "") or env.get("DOUBAO_API_APP_KEY", "")
    doubao_access_key = env.get("DOUBAO_ACCESS_KEY", "") or env.get("DOUBAO_API_ACCESS_KEY", "")
    elevenlabs_api_key = env.get("ELEVENLABS_API_KEY", "")

    if provider == "auto":
        if doubao_api_key or (doubao_app_key and doubao_access_key):
            provider = "doubao"
        elif elevenlabs_api_key:
            provider = "scribe"
        else:
            sys.exit(
                "No ASR key found. Set DOUBAO_API_KEY for Doubao ASR, "
                "or ELEVENLABS_API_KEY for Scribe."
            )

    if provider == "doubao" and not (doubao_api_key or (doubao_app_key and doubao_access_key)):
        sys.exit("DOUBAO_API_KEY not found in .env or environment")
    if provider == "scribe" and not elevenlabs_api_key:
        sys.exit("ELEVENLABS_API_KEY not found in .env or environment")
    if provider not in {"doubao", "scribe"}:
        sys.exit(f"unknown ASR provider: {provider}")

    return AsrConfig(
        provider=provider,
        elevenlabs_api_key=elevenlabs_api_key,
        doubao_api_key=doubao_api_key,
        doubao_app_key=doubao_app_key,
        doubao_access_key=doubao_access_key,
        doubao_resource_id=env.get("DOUBAO_RESOURCE_ID", DEFAULT_DOUBAO_RESOURCE_ID),
        doubao_uid=env.get("DOUBAO_UID", "video-use"),
    )


def extract_audio(input_path: Path, dest: Path) -> None:
    cmd = [
        "ffmpeg", "-y", "-i", str(input_path),
        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
        str(dest),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def call_scribe(
    audio_path: Path,
    config: AsrConfig,
    language: str | None = None,
    num_speakers: int | None = None,
) -> dict[str, Any]:
    data: dict[str, str] = {
        "model_id": "scribe_v1",
        "diarize": "true",
        "tag_audio_events": "true",
        "timestamps_granularity": "word",
    }
    if language:
        data["language_code"] = language
    if num_speakers:
        data["num_speakers"] = str(num_speakers)

    with open(audio_path, "rb") as f:
        resp = requests.post(
            SCRIBE_URL,
            headers={"xi-api-key": config.elevenlabs_api_key},
            files={"file": (audio_path.name, f, "audio/wav")},
            data=data,
            timeout=1800,
        )

    if resp.status_code != 200:
        raise RuntimeError(f"Scribe returned {resp.status_code}: {resp.text[:500]}")

    payload = resp.json()
    payload.setdefault("provider", "scribe")
    return payload


def _ms_to_seconds(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value) / 1000.0
    except (TypeError, ValueError):
        return None


def _doubao_headers(config: AsrConfig, request_id: str) -> dict[str, str]:
    headers = {
        "X-Api-Resource-Id": config.doubao_resource_id,
        "X-Api-Request-Id": request_id,
        "X-Api-Sequence": "-1",
    }
    if config.doubao_api_key:
        headers["X-Api-Key"] = config.doubao_api_key
    else:
        headers["X-Api-App-Key"] = config.doubao_app_key
        headers["X-Api-Access-Key"] = config.doubao_access_key
    return headers


def _normalize_doubao_response(
    payload: dict[str, Any],
    headers: requests.structures.CaseInsensitiveDict[str],
    config: AsrConfig,
    request_id: str,
    language: str | None,
) -> dict[str, Any]:
    result = payload.get("result") if isinstance(payload.get("result"), dict) else {}
    utterances = result.get("utterances") if isinstance(result.get("utterances"), list) else []
    words: list[dict[str, Any]] = []

    for utterance in utterances:
        if not isinstance(utterance, dict):
            continue
        speaker_id = utterance.get("speaker_id") or utterance.get("speaker") or "speaker_0"
        raw_words = utterance.get("words") if isinstance(utterance.get("words"), list) else []
        if raw_words:
            for item in raw_words:
                if not isinstance(item, dict):
                    continue
                text = str(item.get("text") or "").strip()
                start = _ms_to_seconds(item.get("start_time"))
                end = _ms_to_seconds(item.get("end_time"))
                if not text or start is None or end is None:
                    continue
                words.append({
                    "type": "word",
                    "text": text,
                    "start": start,
                    "end": end,
                    "speaker_id": speaker_id,
                })
            continue

        text = str(utterance.get("text") or "").strip()
        start = _ms_to_seconds(utterance.get("start_time"))
        end = _ms_to_seconds(utterance.get("end_time"))
        if text and start is not None and end is not None:
            words.append({
                "type": "word",
                "text": text,
                "start": start,
                "end": end,
                "speaker_id": speaker_id,
            })

    return {
        "provider": "doubao",
        "text": result.get("text") or payload.get("text") or "",
        "language_code": language,
        "words": words,
        "doubao": {
            "mode": "flash",
            "resource_id": config.doubao_resource_id,
            "request_id": request_id,
            "status_code": headers.get("X-Api-Status-Code", ""),
            "message": headers.get("X-Api-Message", ""),
            "log_id": headers.get("X-Tt-Logid", ""),
            "audio_info": payload.get("audio_info", {}),
        },
        "utterances": utterances,
    }


def call_doubao_flash(
    audio_path: Path,
    config: AsrConfig,
    language: str | None = None,
    num_speakers: int | None = None,
) -> dict[str, Any]:
    request_id = str(uuid.uuid4())
    audio_data = base64.b64encode(audio_path.read_bytes()).decode("utf-8")
    body: dict[str, Any] = {
        "user": {"uid": config.doubao_uid},
        "audio": {"data": audio_data},
        "request": {
            "model_name": "bigmodel",
            "enable_itn": True,
            "enable_punc": True,
        },
    }
    if num_speakers:
        body["request"]["enable_speaker_info"] = True

    resp = requests.post(
        DOUBAO_FLASH_URL,
        json=body,
        headers=_doubao_headers(config, request_id),
        timeout=1800,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Doubao ASR returned HTTP {resp.status_code}: {resp.text[:500]}")

    status_code = resp.headers.get("X-Api-Status-Code", "")
    if status_code and status_code != "20000000":
        message = resp.headers.get("X-Api-Message", "")
        log_id = resp.headers.get("X-Tt-Logid", "")
        raise RuntimeError(f"Doubao ASR failed: status={status_code} message={message} log_id={log_id}")

    payload = resp.json()
    return _normalize_doubao_response(payload, resp.headers, config, request_id, language)


def transcribe_one(
    video: Path,
    edit_dir: Path,
    config: AsrConfig,
    language: str | None = None,
    num_speakers: int | None = None,
    verbose: bool = True,
    force: bool = False,
    fingerprint: dict[str, Any] | None = None,
) -> Path:
    """Transcribe a single audio/video file. Returns path to transcript JSON."""
    transcripts_dir = edit_dir / "transcripts"
    transcripts_dir.mkdir(parents=True, exist_ok=True)
    out_path = transcripts_dir / f"{video.stem}.json"
    fingerprint = fingerprint or source_fingerprint(video)

    if (
        out_path.exists()
        and not force
        and transcript_cache_matches_fingerprint(out_path, fingerprint)
    ):
        if verbose:
            print(f"cached: {out_path.name}")
        return out_path
    if out_path.exists() and not force and verbose:
        print(f"  stale cache: {out_path.name}; source fingerprint changed or is missing")

    if verbose:
        print(f"  extracting audio from {video.name}", flush=True)

    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / f"{video.stem}.wav"
        extract_audio(video, audio)
        size_mb = audio.stat().st_size / (1024 * 1024)
        if verbose:
            print(f"  uploading {video.stem}.wav ({size_mb:.1f} MB) to {config.provider}", flush=True)
        if config.provider == "doubao":
            payload = call_doubao_flash(audio, config, language, num_speakers)
        else:
            payload = call_scribe(audio, config, language, num_speakers)

    payload[SOURCE_METADATA_KEY] = fingerprint

    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    dt = time.time() - t0

    if verbose:
        kb = out_path.stat().st_size / 1024
        print(f"  saved: {out_path.name} ({kb:.1f} KB) in {dt:.1f}s")
        if isinstance(payload, dict) and "words" in payload:
            print(f"    provider: {payload.get('provider', config.provider)}")
            print(f"    words: {len(payload['words'])}")

    return out_path


def main() -> None:
    ap = argparse.ArgumentParser(description="Transcribe audio/video with Doubao ASR or Scribe")
    ap.add_argument("video", type=Path, help="Path to audio or video file")
    ap.add_argument(
        "--edit-dir",
        type=Path,
        default=None,
        help="Edit output directory (default: <input_parent>/edit)",
    )
    ap.add_argument(
        "--provider",
        choices=["auto", "doubao", "scribe"],
        default="auto",
        help="ASR provider. auto prefers Doubao when DOUBAO_API_KEY is set.",
    )
    ap.add_argument(
        "--language",
        type=str,
        default=None,
        help="Optional ISO language code. Doubao currently ignores this.",
    )
    ap.add_argument(
        "--num-speakers",
        type=int,
        default=None,
        help="Optional number of speakers when known.",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing cached transcript for this input.",
    )
    args = ap.parse_args()

    video = args.video.resolve()
    if not video.exists():
        sys.exit(f"input not found: {video}")

    edit_dir = (args.edit_dir or (video.parent / "edit")).resolve()
    config = resolve_asr_config(args.provider)

    transcribe_one(
        video=video,
        edit_dir=edit_dir,
        config=config,
        language=args.language,
        num_speakers=args.num_speakers,
        force=args.force,
    )


if __name__ == "__main__":
    main()
