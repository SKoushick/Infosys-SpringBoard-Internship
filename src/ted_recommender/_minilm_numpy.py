"""
Lightweight pure-NumPy + HuggingFace `tokenizers` query encoder for MiniLM.

Eliminates importing PyTorch (~400 MB RSS) at runtime during online query
embedding while reproducing `sentence-transformers/all-MiniLM-L6-v2` outputs
to >0.999999 cosine similarity.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
from scipy.special import erf

logger = logging.getLogger(__name__)

QUERY_ENCODER_WEIGHTS_FILENAME = "minilm_query_encoder.npz"
QUERY_ENCODER_TOKENIZER_FILENAME = "minilm_tokenizer.json"

_INV_SQRT2 = 1.0 / math.sqrt(2.0)


def _layer_norm(x: np.ndarray, weight: np.ndarray, bias: np.ndarray, eps: float = 1e-12) -> np.ndarray:
    mean = x.mean(axis=-1, keepdims=True)
    var = ((x - mean) ** 2).mean(axis=-1, keepdims=True)
    return ((x - mean) / np.sqrt(var + eps)) * weight + bias


def _gelu(x: np.ndarray) -> np.ndarray:
    return 0.5 * x * (1.0 + erf(x * _INV_SQRT2))


def _softmax(x: np.ndarray, axis: int = -1) -> np.ndarray:
    x_max = np.max(x, axis=axis, keepdims=True)
    exp_x = np.exp(x - x_max)
    return exp_x / np.sum(exp_x, axis=axis, keepdims=True)


def export_minilm_numpy_artifacts(
    sbert_model,
    embeddings_dir: Path,
    weights_filename: str = QUERY_ENCODER_WEIGHTS_FILENAME,
    tokenizer_filename: str = QUERY_ENCODER_TOKENIZER_FILENAME,
) -> Tuple[Path, Path]:
    """
    Export SentenceTransformer BERT weights (float16) and fast tokenizer JSON
    so runtime query encoding runs with NumPy + `tokenizers` without PyTorch.
    """
    embeddings_dir.mkdir(parents=True, exist_ok=True)
    weights_path = embeddings_dir / weights_filename
    tokenizer_path = embeddings_dir / tokenizer_filename

    transformer = sbert_model[0]
    auto_model = transformer.auto_model
    config = auto_model.config
    state = auto_model.state_dict()

    def _arr(key: str, transpose: bool = False) -> np.ndarray:
        t = state[key].detach().cpu().numpy()
        if transpose:
            t = np.ascontiguousarray(t.T)
        return t.astype(np.float16)

    n_layers = int(getattr(config, "num_hidden_layers", 6))
    num_heads = int(getattr(config, "num_attention_heads", 12))
    max_seq_len = int(getattr(sbert_model, "max_seq_length", 256))
    layer_norm_eps = float(getattr(config, "layer_norm_eps", 1e-12))

    tensors: Dict[str, np.ndarray] = {
        "n_layers": np.array([n_layers], dtype=np.int32),
        "num_heads": np.array([num_heads], dtype=np.int32),
        "max_seq_len": np.array([max_seq_len], dtype=np.int32),
        "layer_norm_eps": np.array([layer_norm_eps], dtype=np.float32),
        "w_emb": _arr("embeddings.word_embeddings.weight"),
        "p_emb": _arr("embeddings.position_embeddings.weight"),
        "tt_emb": _arr("embeddings.token_type_embeddings.weight"),
        "emb_ln_w": _arr("embeddings.LayerNorm.weight"),
        "emb_ln_b": _arr("embeddings.LayerNorm.bias"),
    }

    for i in range(n_layers):
        prefix = f"encoder.layer.{i}"
        tensors[f"l{i}_qw"] = _arr(f"{prefix}.attention.self.query.weight", transpose=True)
        tensors[f"l{i}_qb"] = _arr(f"{prefix}.attention.self.query.bias")
        tensors[f"l{i}_kw"] = _arr(f"{prefix}.attention.self.key.weight", transpose=True)
        tensors[f"l{i}_kb"] = _arr(f"{prefix}.attention.self.key.bias")
        tensors[f"l{i}_vw"] = _arr(f"{prefix}.attention.self.value.weight", transpose=True)
        tensors[f"l{i}_vb"] = _arr(f"{prefix}.attention.self.value.bias")
        tensors[f"l{i}_ow"] = _arr(f"{prefix}.attention.output.dense.weight", transpose=True)
        tensors[f"l{i}_ob"] = _arr(f"{prefix}.attention.output.dense.bias")
        tensors[f"l{i}_aln_w"] = _arr(f"{prefix}.attention.output.LayerNorm.weight")
        tensors[f"l{i}_aln_b"] = _arr(f"{prefix}.attention.output.LayerNorm.bias")
        tensors[f"l{i}_iw"] = _arr(f"{prefix}.intermediate.dense.weight", transpose=True)
        tensors[f"l{i}_ib"] = _arr(f"{prefix}.intermediate.dense.bias")
        tensors[f"l{i}_pw"] = _arr(f"{prefix}.output.dense.weight", transpose=True)
        tensors[f"l{i}_pb"] = _arr(f"{prefix}.output.dense.bias")
        tensors[f"l{i}_oln_w"] = _arr(f"{prefix}.output.LayerNorm.weight")
        tensors[f"l{i}_oln_b"] = _arr(f"{prefix}.output.LayerNorm.bias")

    np.savez(weights_path, **tensors)

    tokenizer = sbert_model.tokenizer
    backend = getattr(tokenizer, "backend_tokenizer", None)
    if backend is None:
        backend = getattr(tokenizer, "_tokenizer", None)
    if backend is None:
        raise RuntimeError("SentenceTransformer tokenizer does not expose a fast backend_tokenizer.")
    backend.save(str(tokenizer_path))

    logger.info(
        "Exported pure-NumPy MiniLM query artifacts: %s (%.1f MB), %s",
        weights_path.name,
        weights_path.stat().st_size / (1024 * 1024),
        tokenizer_path.name,
    )
    return weights_path, tokenizer_path


class NumpyMiniLMEncoder:
    """Pure-NumPy MiniLM encoder backed by `tokenizers` + float16 weights."""

    def __init__(self, weights_path: Path, tokenizer_path: Path):
        from tokenizers import Tokenizer

        self.tokenizer = Tokenizer.from_file(str(tokenizer_path))
        with np.load(weights_path, allow_pickle=False) as archive:
            self._weights: Dict[str, np.ndarray] = {k: archive[k] for k in archive.files}

        self.n_layers = int(self._weights["n_layers"][0])
        self.num_heads = int(self._weights["num_heads"][0])
        self.max_seq_len = int(self._weights["max_seq_len"][0])
        self.eps = float(self._weights["layer_norm_eps"][0])
        self.hidden_size = int(self._weights["w_emb"].shape[1])
        self.head_dim = self.hidden_size // self.num_heads
        self._inv_sqrt_d = 1.0 / math.sqrt(self.head_dim)

        self.tokenizer.no_padding()
        self.tokenizer.enable_truncation(max_length=self.max_seq_len)

    def encode_single(self, text: str) -> np.ndarray:
        """Encode one query string into a unit-normalized float32 vector."""
        encoded = self.tokenizer.encode(text or "")
        input_ids = np.asarray(encoded.ids, dtype=np.int64)
        type_ids = np.asarray(encoded.type_ids, dtype=np.int64)
        seq_len = len(input_ids)
        if seq_len == 0:
            return np.zeros(self.hidden_size, dtype=np.float32)

        pos_ids = np.arange(seq_len, dtype=np.int64)

        w_emb = self._weights["w_emb"][input_ids].astype(np.float32)
        p_emb = self._weights["p_emb"][pos_ids].astype(np.float32)
        tt_emb = self._weights["tt_emb"][type_ids].astype(np.float32)
        x = w_emb + p_emb + tt_emb
        x = _layer_norm(
            x,
            self._weights["emb_ln_w"].astype(np.float32),
            self._weights["emb_ln_b"].astype(np.float32),
            eps=self.eps,
        )

        # Single-sequence attention mask contains only active tokens (1s) after no_padding()
        for i in range(self.n_layers):
            q = (x @ self._weights[f"l{i}_qw"].astype(np.float32)) + self._weights[f"l{i}_qb"].astype(np.float32)
            k = (x @ self._weights[f"l{i}_kw"].astype(np.float32)) + self._weights[f"l{i}_kb"].astype(np.float32)
            v = (x @ self._weights[f"l{i}_vw"].astype(np.float32)) + self._weights[f"l{i}_vb"].astype(np.float32)

            q = q.reshape(seq_len, self.num_heads, self.head_dim).transpose(1, 0, 2)
            k = k.reshape(seq_len, self.num_heads, self.head_dim).transpose(1, 0, 2)
            v = v.reshape(seq_len, self.num_heads, self.head_dim).transpose(1, 0, 2)

            scores = (q @ k.transpose(0, 2, 1)) * self._inv_sqrt_d
            probs = _softmax(scores, axis=-1)
            ctx = (probs @ v).transpose(1, 0, 2).reshape(seq_len, self.hidden_size)

            attn_out = (ctx @ self._weights[f"l{i}_ow"].astype(np.float32)) + self._weights[f"l{i}_ob"].astype(np.float32)
            x = _layer_norm(
                x + attn_out,
                self._weights[f"l{i}_aln_w"].astype(np.float32),
                self._weights[f"l{i}_aln_b"].astype(np.float32),
                eps=self.eps,
            )

            inter = _gelu((x @ self._weights[f"l{i}_iw"].astype(np.float32)) + self._weights[f"l{i}_ib"].astype(np.float32))
            ffn_out = (inter @ self._weights[f"l{i}_pw"].astype(np.float32)) + self._weights[f"l{i}_pb"].astype(np.float32)
            x = _layer_norm(
                x + ffn_out,
                self._weights[f"l{i}_oln_w"].astype(np.float32),
                self._weights[f"l{i}_oln_b"].astype(np.float32),
                eps=self.eps,
            )

        mask = np.asarray(encoded.attention_mask, dtype=np.float32)[:, None]
        denom = np.maximum(mask.sum(axis=0), 1e-9)
        pooled = (x * mask).sum(axis=0) / denom
        norm = float(np.linalg.norm(pooled))
        if norm > 0.0:
            pooled = pooled / norm
        return pooled.astype(np.float32)


def try_load_numpy_query_encoder(embeddings_dir: Path) -> Optional[NumpyMiniLMEncoder]:
    """Load `NumpyMiniLMEncoder` if exported artifacts exist, otherwise return None."""
    weights_path = embeddings_dir / QUERY_ENCODER_WEIGHTS_FILENAME
    tokenizer_path = embeddings_dir / QUERY_ENCODER_TOKENIZER_FILENAME
    if not (weights_path.exists() and tokenizer_path.exists()):
        return None
    try:
        return NumpyMiniLMEncoder(weights_path=weights_path, tokenizer_path=tokenizer_path)
    except Exception as exc:
        logger.warning("Failed to initialize NumpyMiniLMEncoder (%s); falling back.", exc)
        return None
