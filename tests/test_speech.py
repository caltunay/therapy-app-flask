from types import SimpleNamespace

from therapy.services import speech
from therapy.services.speech import transcribe_audio

WEBM = b'\x1aE\xdf\xa3rest'


def fake_google(monkeypatch, replies):
    """Reply per model: a transcript, None for no speech, or an exception"""
    configs = []

    def recognize(config, audio):
        configs.append(config)
        reply = replies[config.model]
        if isinstance(reply, Exception):
            raise reply
        results = [SimpleNamespace(alternatives=[SimpleNamespace(transcript=reply)])] if reply else []
        return SimpleNamespace(results=results)

    monkeypatch.setattr(speech, 'get_speech_client',
                        lambda: SimpleNamespace(recognize=recognize))
    return configs


def test_short_model_is_tried_first(monkeypatch):
    configs = fake_google(monkeypatch, {'latest_short': 'elma'})
    assert transcribe_audio(WEBM) == 'elma'
    assert len(configs) == 1
    assert configs[0].encoding.name == 'WEBM_OPUS'


def test_falls_back_to_default_model(monkeypatch):
    fake_google(monkeypatch, {'latest_short': RuntimeError('x'), 'default': 'elma'})
    assert transcribe_audio(WEBM) == 'elma'


def test_silence_returns_none_after_two_calls(monkeypatch):
    configs = fake_google(monkeypatch, {'latest_short': None, 'default': None})
    assert transcribe_audio(WEBM) is None
    assert len(configs) == 2
