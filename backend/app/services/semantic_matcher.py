"""
CurricuLens Semantic Matcher Service
Leverages Sentence Transformers and cosine similarity for dense semantic matching of
academic subjects, units, topics, and learning outcomes with configurable thresholds,
in-memory caching, and explainability annotations.
"""

import os
import re
from typing import List, Dict, Any, Tuple, Optional
import numpy as np

# Ensure offline cache is used first without waiting for network timeouts in restricted environments
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

# Configurable defaults
DEFAULT_MODEL_NAME = "all-MiniLM-L6-v2"
DEFAULT_UNCHANGED_THRESHOLD = 0.82
DEFAULT_MODIFIED_THRESHOLD = 0.60
DEFAULT_REVIEW_THRESHOLD = 0.45

# Global in-memory caches
_MODEL_CACHE: Dict[str, Any] = {}
_EMBEDDING_CACHE: Dict[str, np.ndarray] = {}
_NEURAL_SKIPPED_LOGGED = False


def _is_neural_embeddings_enabled() -> bool:
    """Checks runtime configuration before importing torch/sentence_transformers (~530 MB RSS)."""
    env_override = os.getenv("ENABLE_NEURAL_EMBEDDINGS")
    if env_override is not None and env_override.strip() != "":
        return env_override.strip().lower() in ("true", "1", "yes")
    try:
        from app.config import settings
        return bool(getattr(settings, "ENABLE_NEURAL_EMBEDDINGS", True))
    except Exception:
        return os.getenv("APP_ENV", "development").strip().lower() != "production"


def clean_text_for_embedding(text: str) -> str:
    """Normalizes whitespace and characters for consistent embedding representation."""
    if not text:
        return ""
    t = re.sub(r"\s+", " ", text).strip()
    return t


def fallback_text_similarity(s1: str, s2: str) -> float:
    """
    Robust lexical-semantic fallback similarity (token set Jaccard + bigram overlap)
    used when neural model is initializing, unavailable, or running in an offline sandbox.
    """
    if not s1 or not s2:
        return 0.0

    t1 = s1.lower().strip()
    t2 = s2.lower().strip()
    if t1 == t2:
        return 1.0

    # Token-level set similarity
    words1 = set(re.findall(r"\b\w{2,}\b", t1))
    words2 = set(re.findall(r"\b\w{2,}\b", t2))

    if not words1 or not words2:
        return 0.0

    intersection = words1.intersection(words2)
    union = words1.union(words2)
    jaccard = len(intersection) / len(union) if union else 0.0

    # Exact containment bonus
    if t1 in t2 or t2 in t1:
        containment = min(len(t1), len(t2)) / max(len(t1), len(t2))
        return min(1.0, max(jaccard, 0.70 + 0.30 * containment))

    # Character n-gram overlap
    def get_bigrams(s):
        return set(s[i:i+2] for i in range(len(s)-1))

    bg1 = get_bigrams(t1)
    bg2 = get_bigrams(t2)
    bg_sim = (2.0 * len(bg1.intersection(bg2))) / (len(bg1) + len(bg2)) if (bg1 and bg2) else 0.0

    combined = 0.6 * jaccard + 0.4 * bg_sim
    return float(np.clip(combined, 0.0, 1.0))


def get_sentence_transformer_model(model_name: str = DEFAULT_MODEL_NAME):
    """Loads and caches SentenceTransformer model instance when neural embeddings are enabled."""
    global _NEURAL_SKIPPED_LOGGED
    if not _is_neural_embeddings_enabled():
        if not _NEURAL_SKIPPED_LOGGED:
            print(
                "[SemanticMatcher] Neural embeddings disabled (ENABLE_NEURAL_EMBEDDINGS=false). "
                "Using memory-safe lexical-semantic similarity fallback."
            )
            _NEURAL_SKIPPED_LOGGED = True
        return None

    if model_name in _MODEL_CACHE:
        return _MODEL_CACHE[model_name]

    try:
        from sentence_transformers import SentenceTransformer
        # Set cache dir to local storage if desired
        model = SentenceTransformer(model_name)
        _MODEL_CACHE[model_name] = model
        return model
    except Exception as e:
        print(f"[SemanticMatcher] Notice: SentenceTransformer '{model_name}' could not be loaded ({e}). Using semantic fallback.")
        return None


def get_active_matching_metadata(model_name: str = DEFAULT_MODEL_NAME) -> Dict[str, Any]:
    """
    Reports the actual semantic matching engine active in the current runtime
    without triggering heavy neural model imports when neural embeddings are disabled.
    """
    if _is_neural_embeddings_enabled() and get_sentence_transformer_model(model_name) is not None:
        return {
            "matching_backend": "neural_embeddings",
            "neural_embeddings_used": True,
            "model_name": model_name,
            "method_label": f"Dense Vector Embeddings (SentenceTransformer {model_name})",
            "disclosure": (
                f"Dense vector embeddings ({model_name}) with cosine similarity "
                "across normalized topics and course outcomes"
            ),
        }

    return {
        "matching_backend": "lexical_semantic_fallback",
        "neural_embeddings_used": False,
        "model_name": model_name,
        "method_label": "Lexical-Semantic Similarity Fallback (Token-Set Jaccard, Substring Containment & Bigram Overlap)",
        "disclosure": (
            "Memory-safe lexical-semantic fallback similarity (token-set Jaccard, "
            "substring containment, and character bigram overlap; neural dense embeddings "
            "disabled or unavailable in active runtime)"
        ),
    }


def get_embeddings(texts: List[str], model_name: str = DEFAULT_MODEL_NAME) -> np.ndarray:
    """
    Generates normalized dense embeddings for a list of texts.
    Uses in-memory cache to skip redundant calculations.
    """
    if not texts:
        return np.empty((0, 384))

    cleaned_texts = [clean_text_for_embedding(t) for t in texts]
    embeddings_list = []
    texts_to_compute = []
    indices_to_compute = []

    for idx, t in enumerate(cleaned_texts):
        cache_key = f"{model_name}:{t}"
        if cache_key in _EMBEDDING_CACHE:
            embeddings_list.append((idx, _EMBEDDING_CACHE[cache_key]))
        else:
            texts_to_compute.append(t)
            indices_to_compute.append(idx)

    if texts_to_compute:
        model = get_sentence_transformer_model(model_name)
        if model is not None:
            try:
                new_vecs = model.encode(
                    texts_to_compute,
                    batch_size=64,
                    show_progress_bar=False,
                    normalize_embeddings=True,
                )
                for txt, idx, vec in zip(texts_to_compute, indices_to_compute, new_vecs):
                    cache_key = f"{model_name}:{txt}"
                    _EMBEDDING_CACHE[cache_key] = vec
                    embeddings_list.append((idx, vec))
            except Exception as e:
                print(f"[SemanticMatcher] Model encoding failed: {e}. Falling back.")
                for txt, idx in zip(texts_to_compute, indices_to_compute):
                    dummy_vec = np.zeros(384)
                    embeddings_list.append((idx, dummy_vec))
        else:
            for txt, idx in zip(texts_to_compute, indices_to_compute):
                dummy_vec = np.zeros(384)
                embeddings_list.append((idx, dummy_vec))

    # Reorder into original sequence
    embeddings_list.sort(key=lambda x: x[0])
    return np.array([x[1] for x in embeddings_list])


def compute_similarity_matrix(
    base_texts: List[str],
    target_texts: List[str],
    model_name: str = DEFAULT_MODEL_NAME,
) -> np.ndarray:
    """
    Computes a pairwise similarity matrix between base_texts and target_texts.
    Values are cosine similarities bounded in [0.0, 1.0].
    """
    if not base_texts or not target_texts:
        return np.zeros((len(base_texts), len(target_texts)))

    model = get_sentence_transformer_model(model_name)
    if model is not None:
        try:
            base_vecs = get_embeddings(base_texts, model_name)
            target_vecs = get_embeddings(target_texts, model_name)
            # Dot product of L2-normalized vectors equals cosine similarity
            sim_matrix = np.dot(base_vecs, target_vecs.T)
            return np.clip(sim_matrix, 0.0, 1.0)
        except Exception as e:
            print(f"[SemanticMatcher] Neural matrix computation error: {e}. Using fallback.")

    # Fallback pairwise calculation
    mat = np.zeros((len(base_texts), len(target_texts)))
    for i, b in enumerate(base_texts):
        for j, t in enumerate(target_texts):
            mat[i, j] = fallback_text_similarity(b, t)
    return mat


def compute_single_similarity(
    text1: str,
    text2: str,
    model_name: str = DEFAULT_MODEL_NAME,
) -> float:
    """Computes semantic similarity between two individual strings."""
    if not text1 or not text2:
        return 0.0
    if text1.strip().lower() == text2.strip().lower():
        return 1.0

    mat = compute_similarity_matrix([text1], [text2], model_name)
    if mat.shape == (1, 1):
        return float(mat[0, 0])
    return fallback_text_similarity(text1, text2)


def generate_explanation(
    classification: str,
    similarity: float,
    base_topic: Optional[str],
    target_topic: Optional[str],
    base_unit: Optional[int],
    target_unit: Optional[int],
) -> str:
    """
    Generates a concise, transparent academic explanation for why a topic
    was classified into unchanged, modified, added, removed, or needs_review.
    """
    sim_percent = f"{similarity * 100:.1f}%"

    if classification == "unchanged":
        if base_unit == target_unit:
            return f"Exact semantic match ({sim_percent} similarity) preserved within Unit {base_unit}."
        return f"Semantically identical topic ({sim_percent} similarity); migrated from Unit {base_unit} to Unit {target_unit}."

    elif classification == "modified":
        if base_unit == target_unit:
            return f"Substantially related topic ({sim_percent} similarity) within Unit {base_unit} with updated terminology or scope."
        return f"Conceptually related topic ({sim_percent} similarity); rephrased and relocated from Unit {base_unit} to Unit {target_unit}."

    elif classification == "needs_review":
        if target_topic:
            return (
                f"Moderate semantic similarity ({sim_percent}) between '{base_topic}' and '{target_topic}'. "
                f"Manual academic review recommended to confirm equivalence."
            )
        return f"Uncertain boundary match ({sim_percent} similarity). Human verification required."

    elif classification == "added":
        return f"Newly introduced academic topic in updated curriculum; no corresponding topic in baseline syllabus."

    elif classification == "removed":
        return f"Omitted topic from baseline curriculum; no semantically matching topic identified in updated syllabus."

    return f"Topic evaluated with similarity score of {sim_percent}."
