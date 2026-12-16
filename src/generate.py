#"""Gera uma continuação de texto com um checkpoint treinado."""

import argparse
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tokenizer import CharTokenizer
from model import ImperiumLanguageModel
from spellcheck import PortugueseSpellCorrector


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--prompt",
        type=str,
        default="Jogador: Quem é você?\nImperium:",
    )
    parser.add_argument("--max-new-tokens", type=int, default=250)
    parser.add_argument("--temperature", type=float, default=0.8)
    args = parser.parse_args()

    checkpoint_path = ROOT / "checkpoints" / "imperium_ai.pt"
    if not checkpoint_path.exists():
        raise FileNotFoundError(
            "Checkpoint não encontrado. Execute primeiro: python src/train.py"
        )

    # O arquivo é um checkpoint criado pelo próprio projeto.
    checkpoint = torch.load(checkpoint_path, map_location="cpu")
    tokenizer = CharTokenizer.from_dict(checkpoint["tokenizer"])
    config = checkpoint["config"]

    model = ImperiumLanguageModel(**config)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()

    prompt_ids = tokenizer.encode(args.prompt)
    if not prompt_ids:
        prompt_ids = [0]
    context = torch.tensor([prompt_ids], dtype=torch.long)

    output = model.generate(
        context,
        max_new_tokens=args.max_new_tokens,
        temperature=args.temperature,
    )
    generated_text = tokenizer.decode(output[0, len(prompt_ids):].tolist())
    corpus_text = "\n\n".join(
        path.read_text(encoding="utf-8").strip()
        for path in (
            ROOT / "data" / "treinamento.txt",
            ROOT / "data" / "conversas_mlbb.txt",
        )
    )
    corrector = PortugueseSpellCorrector(corpus_text)
    print(args.prompt + corrector.correct(generated_text))


if __name__ == "__main__":
    main()
