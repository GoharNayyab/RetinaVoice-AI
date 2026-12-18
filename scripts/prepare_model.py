"""Download the optional experimental pretrained model; never download patient data."""
from pathlib import Path

from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parent.parent
REPO = "Shadow0482/mithu-mobilevit-dr"


def main():
    for filename in ("mithu-vit.onnx", "config.json", "preprocessor_config.json", "README.md"):
        path = hf_hub_download(repo_id=REPO, filename=filename, local_dir=ROOT / "models")
        print(path)


if __name__ == "__main__":
    main()
