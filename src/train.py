"""Treina o primeiro modelo de linguagem pequeno do Imperium AI."""

import argparse
import json
import random
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tokenizer import CharTokenizer
from model import ImperiumLanguageModel


def get_batch(data: torch.Tensor, batch_size: int, block_size: int):
    max_start = len(data) - block_size - 1
    starts = torch.randint(0, max_start + 1, (batch_size,))
    x = torch.stack([data[i:i + block_size] for i in starts])
    y = torch.stack([data[i + 1:i + block_size + 1] for i in starts])
    return x, y


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-iters", type=int, default=1000)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--block-size", type=int, default=64)
    parser.add_argument("--eval-interval", type=int, default=100)
    args = parser.parse_args()

    random.seed(42)
    torch.manual_seed(42)
    device = torch.device("cpu")
    data_paths = [
        ROOT / "data" / "treinamento.txt",
        ROOT / "data" / "conversas_mlbb.txt",
    ]
    text = "\n\n".join(
        path.read_text(encoding="utf-8").strip() for path in data_paths
    )

    if len(text) < args.block_size + 2:
        raise ValueError(
            f"O arquivo precisa ter pelo menos {args.block_size + 2} caracteres."
        )

    tokenizer = CharTokenizer(text)
    encoded = torch.tensor(tokenizer.encode(text), dtype=torch.long)
    split = int(0.9 * len(encoded))
    train_data = encoded[:split]
    val_data = encoded[split:]
    if len(val_data) <= args.block_size:
        val_data = train_data[-(args.block_size + 2):]

    model = ImperiumLanguageModel(
        vocab_size=len(tokenizer.vocab),
        block_size=args.block_size,
    ).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4)

    print(f"Dispositivo: {device}")
    print(f"Caracteres no corpus: {len(text)}")
    print(f"Tamanho do vocabulário: {len(tokenizer.vocab)}")
    print("Treinamento iniciado. Use Ctrl+C para interromper.")

    for step in range(args.max_iters + 1):
        if step % args.eval_interval == 0 or step == args.max_iters:
            model.eval()
            with torch.no_grad():
                xb, yb = get_batch(train_data, args.batch_size, args.block_size)
                train_loss = model(xb, yb)[1].item()
                vx, vy = get_batch(val_data, min(args.batch_size, 8), args.block_size)
                val_loss = model(vx, vy)[1].item()
            print(
                f"passo {step:4d} | "
                f"perda treino {train_loss:.4f} | "
                f"perda validação {val_loss:.4f}"
            )
            model.train()

        if step == args.max_iters:
            break

        xb, yb = get_batch(train_data, args.batch_size, args.block_size)
        _, loss = model(xb, yb)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

    checkpoint_dir = ROOT / "checkpoints"
    checkpoint_dir.mkdir(exist_ok=True)
    checkpoint_path = checkpoint_dir / "imperium_ai.pt"
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "tokenizer": tokenizer.to_dict(),
            "config": {
                "vocab_size": len(tokenizer.vocab),
                "block_size": args.block_size,
                "d_model": 96,
                "n_heads": 4,
                "n_layers": 3,
                "dropout": 0.1,
            },
        },
        checkpoint_path,
    )
    print(f"Modelo salvo em: {checkpoint_path}")


if __name__ == "__main__":
    main()
