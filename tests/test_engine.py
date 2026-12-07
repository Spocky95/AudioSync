import time
from audiosync.engine import AudioEngine, RouteConfig


def test_retry_can_be_stopped_without_waiting_full_backoff(monkeypatch):
    engine = AudioEngine()
    calls = []
    def fail(config):
        calls.append(config)
        raise RuntimeError('unplugged')
    monkeypatch.setattr(engine, '_session', fail)
    engine.start(RouteConfig('source', ['destination']))
    deadline = time.monotonic() + 2
    while engine.state != 'reconnecting' and time.monotonic() < deadline:
        time.sleep(.005)
    assert engine.state == 'reconnecting'
    engine.stop()
    engine.thread.join(.5)
    assert not engine.thread.is_alive()
    assert engine.state == 'stopped'
    assert len(calls) == 1
