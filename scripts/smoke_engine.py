"""Real stream-opening test. Copies system audio briefly; no generated sound."""
import time
from audiosync.devices import DeviceManager
from audiosync.engine import AudioEngine, RouteConfig

def main():
    devices = DeviceManager().scan()
    source = next(d for d in devices if 'LIGHTSPEED' in d.name)
    output = next(d for d in devices if 'R27qe' in d.name)
    engine = AudioEngine()
    try:
        engine.start(RouteConfig(source.id, [output.id], gains=[0.]))
        time.sleep(3)
        print({'state': engine.state, 'error': engine.error, 'stats': engine.stats})
        assert engine.state == 'running', engine.error
    finally:
        engine.stop()
        engine.thread.join(10)
        assert not engine.thread.is_alive(), 'Stream cleanup timed out'

if __name__ == '__main__':
    main()
