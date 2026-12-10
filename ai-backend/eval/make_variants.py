"""Buat audio TTS skenario demo A dan B beserta variasi suara untuk uji stabilitas.

Sintesis memakai eSpeak NG lokal (biner Linux melalui WSL) dan FFmpeg. Setiap varian
tersedia sebagai satu WAV campuran dan sebagai dua WAV per penutur (dua kanal).
Hasilnya data sintetis fiktif dan disimpan di luar repo.
"""

import argparse
import io
import json
import random
import subprocess
import wave
import zlib
from array import array
from math import sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "eval" / "datasets" / "scenarios_fiktif.json"
RATE = 22050
# Skenario B berlabel campuran; peran per giliran untuk pemilihan suara TTS saja.
ROLES = {
    "B-fiktif": ["dokter", "pasien", "dokter", "pasien", "dokter", "dokter", "dokter", "dokter"]
}
VOICES = {"dokter": ("id+m3", 128, 45), "pasien": ("id+f2", 122, 50)}
VARIANTS: dict[str, dict[str, float]] = {
    "dasar": {},
    "tempo090-nada-2": {"tempo": 0.9, "semitone": -2},
    "tempo110-nada+2": {"tempo": 1.1, "semitone": 2},
    "derau-snr20": {"snr": 20},
    "derau-snr10": {"snr": 10},
}


def synth(espeak: list[str], text: str, role: str) -> "array[int]":
    voice, speed, pitch = VOICES[role]
    result = subprocess.run(
        [*espeak, "--stdout", "-v", voice, "-s", str(speed), "-p", str(pitch), "--stdin"],
        input=text.encode("utf-8"),
        capture_output=True,
        check=True,
    )
    with wave.open(io.BytesIO(result.stdout), "rb") as source:
        if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, RATE):
            raise ValueError("eSpeak harus menghasilkan PCM16 mono 22.050 Hz")
        samples = array("h")
        samples.frombytes(source.readframes(source.getnframes()))
    return samples


def write_wav(path: Path, samples: "array[int]") -> None:
    with wave.open(str(path), "wb") as target:
        target.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        target.writeframes(samples.tobytes())


def render(espeak: list[str], scenario: dict[str, object]) -> dict[str, "array[int]"]:
    segments = scenario["segments"]
    assert isinstance(segments, list)
    roles = ROLES.get(str(scenario["id"])) or [segment["speaker"] for segment in segments]
    rng = random.Random(str(scenario["id"]))
    tracks = {"campuran": array("h"), "dokter": array("h"), "pasien": array("h")}
    lead = array("h", bytes(RATE))
    for track in tracks.values():
        track.extend(lead)
    for segment, role in zip(segments, roles, strict=True):
        speech = synth(espeak, segment["text"], role)
        silence = array("h", bytes(2 * len(speech)))
        tracks["campuran"].extend(speech)
        tracks["dokter"].extend(speech if role == "dokter" else silence)
        tracks["pasien"].extend(speech if role == "pasien" else silence)
        pause = array("h", bytes(2 * (rng.randrange(300, 600) * RATE // 1000)))
        for track in tracks.values():
            track.extend(pause)
    return tracks


def add_noise(samples: "array[int]", snr: float, seed: int) -> "array[int]":
    power = sum(value * value for value in samples) / max(1, len(samples))
    sigma = sqrt(power / (10 ** (snr / 10)))
    rng = random.Random(seed)
    return array("h", (max(-32768, min(32767, round(v + rng.gauss(0, sigma)))) for v in samples))


def transform(ffmpeg: str, source: Path, target: Path, tempo: float, semitone: float) -> None:
    filters = []
    if semitone:
        ratio = 2 ** (semitone / 12)
        filters += [f"asetrate={RATE * ratio:.0f}", f"aresample={RATE}", f"atempo={1 / ratio:.5f}"]
    if tempo != 1:
        filters.append(f"atempo={tempo}")
    subprocess.run(
        [
            ffmpeg,
            "-v",
            "error",
            "-y",
            "-i",
            str(source),
            "-af",
            ",".join(filters),
            "-c:a",
            "pcm_s16le",
            "-ar",
            str(RATE),
            str(target),
        ],
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Buat variasi TTS skenario demo A dan B")
    parser.add_argument("--output", type=Path, default=Path("D:/MedVoice-Tools/variants"))
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument(
        "--espeak",
        nargs="+",
        default=[
            "wsl.exe",
            "-e",
            "env",
            "LD_LIBRARY_PATH=/mnt/d/MedVoice-Tools/espeak/runtime/usr/lib/x86_64-linux-gnu"
            ":/mnt/d/MedVoice-Tools/espeak/runtime/usr/lib/x86_64-linux-gnu/pulseaudio",
            "/mnt/d/MedVoice-Tools/espeak/runtime/usr/bin/espeak-ng",
            "--path=/mnt/d/MedVoice-Tools/espeak/runtime/usr/lib/x86_64-linux-gnu",
        ],
    )
    parser.add_argument("--scenario", nargs="+", default=["A-fiktif", "B-fiktif"])
    args = parser.parse_args()
    scenarios = {row["id"]: row for row in json.loads(SCENARIOS.read_text(encoding="utf-8"))}
    manifest = []
    for scenario_id in args.scenario:
        base = render(args.espeak, scenarios[scenario_id])
        folder = args.output / scenario_id
        folder.mkdir(parents=True, exist_ok=True)
        for name, settings in VARIANTS.items():
            files = {}
            for track, samples in base.items():
                target = folder / f"{name}-{track}.wav"
                if "snr" in settings:
                    # Derau ruang dihitung dari campuran agar SNR setara di kedua kanal.
                    write_wav(
                        target,
                        add_noise(samples, settings["snr"], zlib.crc32(f"{name}-{track}".encode())),
                    )
                elif settings:
                    plain = folder / f"dasar-{track}.wav"
                    if not plain.is_file():
                        write_wav(plain, samples)
                    transform(
                        args.ffmpeg,
                        plain,
                        target,
                        settings.get("tempo", 1),
                        settings.get("semitone", 0),
                    )
                else:
                    write_wav(target, samples)
                files[track] = target.name
            manifest.append(
                {"scenario": scenario_id, "variant": name, "folder": str(folder), **files}
            )
            print(f"Selesai {scenario_id} {name}", flush=True)
    (args.output / "variants.json").write_text(
        json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
