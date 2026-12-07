"""Real stream-opening test. Copies system audio briefly; no generated sound."""
import time
import argparse
from audiosync.devices import DeviceManager
from audiosync.engine import AudioEngine, RouteConfig

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dual', action='store_true')
    parser.add_argument('--silent', action='store_true')
    parser.add_argument('--duration', type=float, default=3)
    parser.add_argument('--cycles', type=int, default=1)
    args = parser.parse_args()
    devices = DeviceManager().scan()
    source = next(d for d in devices if 'LIGHTSPEED' in d.name)
    output = next(d for d in devices if 'R27qe' in d.name)
    outputs = [output.id]
    if args.dual:
        outputs.append(next(d.id for d in devices if 'Oculus' in d.name))
    if args.silent:
        source = next(d for d in devices if 'Speakers (NVIDIA Broadcast)' == d.name)
    engine = AudioEngine()
    for cycle in range(args.cycles):
        try:
            engine.start(RouteConfig(source.id, outputs, gains=[0., 0.]))
            time.sleep(args.duration)
            print({'cycle': cycle, 'state': engine.state, 'error': engine.error, 'stats': engine.stats}, flush=True)
            assert engine.state == 'running', engine.error
            assert engine.reconnects == 0, 'Unexpected stream restarts'
            assert len(engine.stats.get('routes', [])) == len(outputs)
        finally:
            engine.stop()
            engine.thread.join(10)
            assert not engine.thread.is_alive(), 'Stream cleanup timed out'

if __name__ == '__main__':
    main()
