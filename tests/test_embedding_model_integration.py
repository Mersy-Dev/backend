import os

import numpy as np
import pytest

from app.ml.embedding_model import embed


@pytest.mark.model
@pytest.mark.skipif(
    os.environ.get("RUN_MODEL_TESTS") != "1",
    reason="set RUN_MODEL_TESTS=1 to load the real embedding model",
)
def test_real_model_dartmouth_similarity_smoke():
    vectors = embed(
        [
            "The Dartmouth Conference took place in 1956.",
            "The Dartmouth Summer Research Project on Artificial Intelligence "
            "was proposed for 1956.",
            "Lagos is the largest city in Nigeria.",
        ]
    )
    related_similarity = float(np.dot(vectors[0], vectors[1]))
    unrelated_similarity = float(np.dot(vectors[0], vectors[2]))
    print(
        "Model smoke similarities: "
        f"related={related_similarity:.6f}, "
        f"unrelated={unrelated_similarity:.6f}"
    )

    assert related_similarity > unrelated_similarity
