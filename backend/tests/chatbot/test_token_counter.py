import pytest

from app.util.token_counter import _get_encoding, count_tokens


@pytest.mark.parametrize("model", ["gpt-6-luna", "gpt-6-luna-2026-11-01", "gpt-4.1-mini", "gpt-4o-mini"])
def test_new_openai_models_use_o200k(model):
    assert _get_encoding(model).name == "o200k_base"


def test_unknown_non_openai_model_falls_back_to_cl100k():
    assert _get_encoding("some-local-model").name == "cl100k_base"


def test_luna_counts_vietnamese_like_gpt_41():
    text = "Máy Astro 6A hỗ trợ cắt plasma; vào menu Cài đặt để chỉnh tốc độ và chiều cao mỏ cắt. " * 10
    assert count_tokens(text, "gpt-6-luna") == count_tokens(text, "gpt-4.1-mini")
