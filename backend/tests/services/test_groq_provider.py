from unittest.mock import MagicMock, patch
from app.services.llm.groq_provider import GroqProvider, load_groq_keys_from_env


def test_groq_loads_deduplicated_keys_from_env(monkeypatch):
    for i in range(1, 11):
        monkeypatch.delenv(f"GROQ_API_KEY_{i}", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_API_KEY_1", "gsk_test_key_number_one_123456")
    monkeypatch.setenv("GROQ_API_KEY_2", "gsk_test_key_number_one_123456")  # duplicate
    monkeypatch.setenv("GROQ_API_KEY_3", "gsk_test_key_number_two_123456")
    keys = load_groq_keys_from_env()
    assert len(keys) == 2
    assert keys[0] == "gsk_test_key_number_one_123456"
    assert keys[1] == "gsk_test_key_number_two_123456"


def test_groq_rotates_key_on_429():
    provider = GroqProvider(api_keys=["gsk_key_one_123456789", "gsk_key_two_123456789"])

    r429 = MagicMock(status_code=429)
    r200 = MagicMock(status_code=200)
    r200.json.return_value = {
        "choices": [{"message": {"content": '{"candidate_name": "Aarav"}'}}]
    }

    with patch("app.services.llm.groq_provider.httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.side_effect = [r429, r200]
        res = provider.complete_json({}, [{"role": "user", "content": "Extract name"}])

    assert res == {"candidate_name": "Aarav"}
