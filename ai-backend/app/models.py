import argparse
import os
import subprocess
from importlib import import_module

from app.config import Settings

MODELS = {
    "large-v3-turbo": (
        "dropbox-dash/faster-whisper-large-v3-turbo",
        "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
    ),
    "large-v3": ("Systran/faster-whisper-large-v3", "edaa852ec7e145841d8ffdb056a99866b5f0a478"),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Unduh bobot STT untuk pemakaian luring")
    parser.add_argument("--model", choices=[*MODELS, "all"], default="all")
    parser.add_argument("--llm", action="store_true")
    options = parser.parse_args()
    settings = Settings()  # type: ignore[call-arg]
    if options.llm:
        subprocess.run(
            [settings.ollama_executable, "pull", settings.ollama_model],
            env=os.environ | {"OLLAMA_HOST": settings.ollama_url},
            check=True,
        )
        return
    downloader = import_module("huggingface_hub").snapshot_download
    for name, (repo, revision) in MODELS.items():
        if options.model in ("all", name):
            path = downloader(
                repo_id=repo,
                revision=revision,
                cache_dir=settings.stt_model_cache,
                allow_patterns=["*.json", "model.bin", "README.md"],
                max_workers=2,
            )
            print(f"{name}: {path}")


if __name__ == "__main__":
    main()
