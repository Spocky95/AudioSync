"""Stream lifecycle owner. All PortAudio operations run outside the GUI thread."""
from __future__ import annotations
from dataclasses import dataclass, field
import logging
import queue
import threading
import time
import numpy as np
import pyaudiowpatch as pa
import comtypes
from .devices import DeviceManager


@dataclass
class RouteConfig:
    source: str = ''
    outputs: list[str] = field(default_factory=list)
    delays: list[int] = field(default_factory=lambda: [0, 0])
    gains: list[float] = field(default_factory=lambda: [1., 1.])
    buffer_ms: int = 80
    block: int = 480
    rate: int = 0

    def validate(self) -> None:
        if not self.source or not self.outputs:
            raise ValueError('Select source and output devices')
        if self.source in self.outputs or len(set(self.outputs)) != len(self.outputs):
            raise ValueError('Loopback source and outputs must be different')
        if len(self.outputs) > 2 or any(not 0 <= d <= 1000 for d in self.delays):
            raise ValueError('Invalid route or delay')
        if not 20 <= self.buffer_ms <= 300 or self.block not in (240, 480, 960, 1920):
            raise ValueError('Invalid buffering configuration')


class AudioEngine:
    def __init__(self) -> None:
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.state = 'stopped'
        self.error = ''
        self.stats: dict = {}
        self.gains = [1., 1.]
        self.global_gain = 1.
        self.test_requested = threading.Event()
        self.reconnects = 0

    def start(self, config: RouteConfig) -> None:
        config.validate()
        if self.thread and self.thread.is_alive():
            raise RuntimeError('Engine is still running/stopping')
        self.stop_event.clear()
        self.gains = config.gains.copy()
        self.error = ''
        self.stats = {}
        self.reconnects = 0
        self.state = 'starting'
        self.thread = threading.Thread(target=self._run, args=(config,), daemon=False, name='AudioEngine')
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.state = 'stopping'

    def _run(self, config: RouteConfig) -> None:
        comtypes.CoInitialize()
        try:
            while not self.stop_event.is_set():
                try:
                    self._session(config)
                except Exception as exc:
                    self.reconnects += 1
                    logging.exception('Audio session failed')
                    self.error = str(exc)
                    self.state = 'reconnecting'
                    self.stop_event.wait(2.)
        finally:
            self.state = 'stopped'
            comtypes.CoUninitialize()

    def _session(self, config: RouteConfig) -> None:
        from .dsp import AudioRouter
        streams = []
        audio = pa.PyAudio()
        incoming: queue.Queue = queue.Queue(maxsize=32)
        counts = {'capture_drops': 0, 'capture_flags': 0}
        last_capture = time.monotonic()
        test_stream = None
        try:
            devices = {d.id: d for d in DeviceManager().enumerate(audio)}
            source = devices[config.source]
            outputs = [devices[key] for key in config.outputs]
            capture_rate = config.rate or source.rate
            routers = [AudioRouter(capture_rate, d.rate, min(2, d.channels),
                                   config.buffer_ms, config.delays[i]) for i, d in enumerate(outputs)]

            def capture(data, frames, timing, status):
                nonlocal last_capture
                last_capture = time.monotonic()
                counts['capture_flags'] += bool(status)
                try:
                    incoming.put_nowait(data)
                except queue.Full:
                    counts['capture_drops'] += 1
                return None, pa.paContinue

            for i, (device, router) in enumerate(zip(outputs, routers)):
                def render(data, frames, timing, status, r=router, index=i):
                    r.callback_flags += bool(status)
                    result = r.pull(frames, self.gains[index] * self.global_gain)
                    return result.tobytes(), pa.paContinue
                stream = audio.open(format=pa.paFloat32, channels=router.channels,
                                    rate=device.rate, output=True, output_device_index=device.index,
                                    frames_per_buffer=config.block, stream_callback=render, start=False)
                streams.append(stream)
            capture_stream = audio.open(format=pa.paFloat32, channels=source.capture_channels,
                                        rate=capture_rate, input=True, input_device_index=source.loopback,
                                        frames_per_buffer=config.block, stream_callback=capture, start=False)
            streams.append(capture_stream)
            for stream in streams:
                stream.start_stream()
            self.state = 'running'
            self.error = ''
            next_check = time.monotonic() + 2
            test_stream = None
            test_remaining = 0
            test_position = 0
            while not self.stop_event.is_set():
                if time.monotonic() >= next_check:
                    from pycaw.pycaw import AudioUtilities
                    present = {d.id for d in AudioUtilities.GetAllDevices(data_flow=0, device_state=1)}
                    if not {config.source, *config.outputs}.issubset(present):
                        raise RuntimeError('Selected endpoint disconnected')
                    next_check = time.monotonic() + 2
                if not all(s.is_active() for s in streams):
                    raise RuntimeError('Audio device stream became inactive')
                if self.test_requested.is_set():
                    self.test_requested.clear()
                    # Play into the source endpoint: loopback copies exactly the same pulses.
                    test_remaining = capture_rate * 3
                    test_position = 0
                    def pulse(data, frames, timing, status):
                        nonlocal test_position, test_remaining
                        positions = np.arange(frames) + test_position
                        phase = positions % capture_rate
                        envelope = np.where(phase < capture_rate * .035,
                                            np.sin(np.pi * np.minimum(phase / (capture_rate * .035), 1)) ** 2, 0)
                        samples = (.12 * envelope * np.sin(2 * np.pi * 880 * positions / capture_rate)).astype('float32')
                        test_position += frames
                        test_remaining -= frames
                        return np.repeat(samples[:, None], 2, axis=1).tobytes(), (pa.paComplete if test_remaining <= 0 else pa.paContinue)
                    if test_stream:
                        test_stream.close()
                    test_stream = audio.open(format=pa.paFloat32, channels=2, rate=capture_rate,
                                             output=True, output_device_index=source.index,
                                             stream_callback=pulse, frames_per_buffer=config.block)
                    # Test stream completion is normal; it is not part of stream-health checking.
                try:
                    raw = incoming.get(timeout=.1)
                except queue.Empty:
                    # WASAPI legitimately suspends loopback callbacks during digital silence.
                    # Endpoint presence and stream activity are checked separately above.
                    self.stats = {**counts, 'rate': capture_rate, 'source_peak': 0.,
                                  'routes': [r.snapshot() for r in routers],
                                  'silent_seconds': time.monotonic() - last_capture,
                                  'driver_ms': [s.get_output_latency() * 1000 for s in streams[:-1]]}
                    continue
                block = np.frombuffer(raw, dtype=np.float32).reshape(-1, source.capture_channels)
                for router in routers:
                    router.push(block)
                self.stats = {**counts, 'rate': capture_rate,
                              'source_peak': float(np.max(np.abs(block))) if block.size else 0.,
                              'routes': [r.snapshot() for r in routers],
                              'driver_ms': [s.get_output_latency() * 1000 for s in streams[:-1]]}
        finally:
            if test_stream:
                try:
                    test_stream.close()
                except Exception:
                    logging.exception('Test stream close failed')
            for stream in reversed(streams):
                try:
                    stream.close()
                except Exception:
                    logging.exception('Stream close failed')
            audio.terminate()
