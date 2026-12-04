"""Recurrent classifiers over vital-sign sequences (GRU main model, LSTM ablation)."""

from __future__ import annotations

import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence


class RecurrentRiskClassifier(nn.Module):
    """``(batch, time, features)`` padded sequences -> logits over the 4 risk classes.

    The final hidden state of the last *real* time step (packed sequences) is
    fed to a small MLP head.
    """

    def __init__(self, n_features: int, hidden: int = 32, cell: str = "gru", dropout: float = 0.2) -> None:
        super().__init__()
        rnn_cls = {"gru": nn.GRU, "lstm": nn.LSTM}[cell]
        self.cell = cell
        self.rnn = rnn_cls(n_features, hidden, batch_first=True)
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(hidden, hidden), nn.ReLU(), nn.Linear(hidden, 4))

    def forward(self, x: torch.Tensor, lengths: torch.Tensor) -> torch.Tensor:
        packed = pack_padded_sequence(x, lengths.cpu(), batch_first=True, enforce_sorted=False)
        _, h = self.rnn(packed)
        if self.cell == "lstm":
            h = h[0]
        return self.head(h[-1])
