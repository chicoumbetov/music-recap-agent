import pytest

from kit import Fault
from model import provider

ENV_NAMES = (
    'LLM_PROVIDER', 'LOCAL_LLM_BASE_URL', 'LOCAL_LLM_MODEL',
    'LOCAL_LLM_API_KEY', 'LOCAL_LLM_TIMEOUT', 'CLOUD_LLM_BASE_URL',
    'CLOUD_LLM_MODEL', 'CLOUD_LLM_API_KEY', 'CLOUD_LLM_TIMEOUT',
    'OPENAI_API_KEY',
)


def clear_env(monkeypatch):
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


def test_defaults_to_local_even_with_openai_key(monkeypatch):
    clear_env(monkeypatch)
    monkeypatch.setenv('OPENAI_API_KEY', 'sk-test')
    cfg = provider()
    assert (cfg.name, cfg.base_url, cfg.model, cfg.api_key, cfg.timeout) == (
        'local', 'http://127.0.0.1:11434/v1', 'qwen3.5:4b', None, 120.0)


def test_local_overrides(monkeypatch):
    clear_env(monkeypatch)
    monkeypatch.setenv('LLM_PROVIDER', 'local')
    monkeypatch.setenv('LOCAL_LLM_BASE_URL', 'http://localhost:11434/v1/')
    monkeypatch.setenv('LOCAL_LLM_MODEL', 'qwen3.5:9b')
    monkeypatch.setenv('LOCAL_LLM_TIMEOUT', '45')
    cfg = provider()
    assert (cfg.model, cfg.timeout, cfg.api_key) == ('qwen3.5:9b', 45.0, None)


def test_cloud_requires_explicit_provider_and_key(monkeypatch):
    clear_env(monkeypatch)
    monkeypatch.setenv('LLM_PROVIDER', 'cloud')
    with pytest.raises(Fault, match='LLM_CONFIG'):
        provider()
    monkeypatch.setenv('OPENAI_API_KEY', 'sk-fallback')
    cfg = provider()
    assert (cfg.name, cfg.api_key, cfg.model) == ('cloud', 'sk-fallback', 'gpt-6-luna')


def test_cloud_prefers_own_key(monkeypatch):
    clear_env(monkeypatch)
    monkeypatch.setenv('LLM_PROVIDER', 'cloud')
    monkeypatch.setenv('CLOUD_LLM_API_KEY', 'sk-own')
    monkeypatch.setenv('OPENAI_API_KEY', 'sk-fallback')
    assert provider().api_key == 'sk-own'


@pytest.mark.parametrize('name, value', [
    ('LLM_PROVIDER', 'other'),
    ('LOCAL_LLM_TIMEOUT', 'abc'),
    ('LOCAL_LLM_TIMEOUT', '0'),
])
def test_bad_config(monkeypatch, name, value):
    clear_env(monkeypatch)
    monkeypatch.setenv(name, value)
    with pytest.raises(Fault, match='LLM_CONFIG'):
        provider()
