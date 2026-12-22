"""Small CPU challengers trained from scratch in each fold."""

import numpy as np
import torch
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from torch import nn
from xgboost import XGBClassifier

WINDOW = 12
NAMES = ["Frequency", "Persistence", "XGBoost", "LSTM", "GRU", "Transformer"]


class Sequence(nn.Module):
    def __init__(self, name, dim):
        super().__init__()
        self.attention = name == "Transformer"
        if self.attention:
            self.input = nn.Linear(dim, 16)
            self.position = nn.Parameter(torch.randn(1, WINDOW, 16) * 0.02)
            self.core = nn.TransformerEncoderLayer(
                16, 2, 32, dropout=0, batch_first=True
            )
        else:
            self.core = getattr(nn, name)(dim, 16, batch_first=True)
        self.head = nn.Linear(16, 3)

    def forward(self, x):
        # Every token is at or before the decision time.
        z = (
            self.core(self.input(x) + self.position)
            if self.attention
            else self.core(x)[0]
        )
        return self.head(z[:, -1])


def neural(name, seq, y):
    torch.manual_seed(42)
    model = Sequence(name, seq.shape[-1])
    opt = torch.optim.AdamW(model.parameters(), lr=0.003)
    target = torch.tensor(y, dtype=torch.long)
    for epoch in range(6):
        model.train()
        for idx in torch.randperm(len(y)).split(64):
            opt.zero_grad()
            loss = nn.functional.cross_entropy(model(seq[idx]), target[idx])
            loss.backward()
            opt.step()
    model.eval()
    with torch.no_grad():
        return model(seq[len(y) :]).softmax(-1).numpy()


def predict(features, labels, train_end):
    """Return probabilities on validation, embargo and test, in that order."""
    torch.set_num_threads(1)
    z = StandardScaler().fit(features.iloc[:train_end]).transform(features).clip(-6, 6)
    state = z[:, features.columns.get_indexer(["vol", "trend"])]
    cluster = KMeans(3, n_init=10, random_state=42).fit(state[:train_end])
    centers = cluster.cluster_centers_
    high = centers[:, 0].argmax()
    other = sorted(set(range(3)) - {high}, key=lambda i: centers[i, 1])
    names = {high: "Volatile", other[0]: "Lower trend", other[1]: "Higher trend"}
    regimes = np.array([names[k] for k in cluster.predict(state[train_end:])])
    start = WINDOW - 1
    y = labels[start:train_end]
    base = (np.bincount(y, minlength=3) + 1) / (len(y) + 3)
    prior = np.tile(base, (len(regimes), 1))
    last = np.digitize(features["return"].values[train_end:], [-0.0015, 0.0015])
    probs = [prior, np.eye(3)[last] * 0.6 + 0.4 * prior]
    if len(np.unique(y)) != 3:
        raise ValueError("Insufficient class diversity")
    tree = XGBClassifier(
        max_depth=3, n_estimators=45, learning_rate=0.06, n_jobs=1, random_state=42
    )
    tree.fit(z[start:train_end], y)
    probs.append(tree.predict_proba(z[train_end:]))
    seq = (
        torch.tensor(z, dtype=torch.float32)
        .unfold(0, WINDOW, 1)
        .transpose(1, 2)
        .contiguous()
    )
    probs.extend(neural(n, seq, y) for n in NAMES[3:])
    return np.stack(probs, axis=1), regimes
