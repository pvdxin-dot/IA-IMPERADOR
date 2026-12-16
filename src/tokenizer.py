"""Tokenizer simples por caractere para o primeiro experimento do Imperium AI."""

class CharTokenizer:
    def __init__(self, text: str):
        # Dois símbolos especiais: desconhecido e preenchimento não são necessários
        # neste experimento, mas <unk> permite lidar com caracteres novos.
        self.unk_token = "<unk>"
        chars = sorted(set(text))
        self.vocab = [self.unk_token] + chars
        self.stoi = {ch: i for i, ch in enumerate(self.vocab)}
        self.itos = {i: ch for i, ch in enumerate(self.vocab)}

    def encode(self, text: str) -> list[int]:
        return [self.stoi.get(ch, self.stoi[self.unk_token]) for ch in text]

    def decode(self, ids: list[int]) -> str:
        return "".join(self.itos.get(int(i), self.unk_token) for i in ids)

    def to_dict(self) -> dict:
        return {"vocab": self.vocab}

    @classmethod
    def from_dict(cls, data: dict):
        obj = cls.__new__(cls)
        obj.unk_token = "<unk>"
        obj.vocab = data["vocab"]
        obj.stoi = {ch: i for i, ch in enumerate(obj.vocab)}
        obj.itos = {i: ch for i, ch in enumerate(obj.vocab)}
        return obj
