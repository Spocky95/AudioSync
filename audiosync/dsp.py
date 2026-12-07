"""Bounded buffers and continuous, variable-rate bandlimited resampling."""
from __future__ import annotations
import threading
import numpy as np
import soxr


def stereo(block: np.ndarray) -> np.ndarray:
    if block.shape[1] == 1:
        return np.repeat(block, 2, axis=1)
    if block.shape[1] == 2:
        return block
    # Windows standard 5.1/7.1 channel order. Omit LFE; retain center/surround.
    result = block[:, :2].copy()
    if block.shape[1] >= 3:
        result += block[:, 2:3] * .7071
    if block.shape[1] >= 6:
        result += block[:, 4:6] * .7071
    if block.shape[1] >= 8:
        result += block[:, 6:8] * .7071
    return np.clip(result, -1, 1)


class AudioBuffer:
    def __init__(self, capacity: int, channels: int):
        self.data = np.zeros((capacity, channels), dtype=np.float32)
        self.capacity = capacity
        self.read_index = 0
        self.size = 0
        self.overflows = 0
        self.underruns = 0
        self.lock = threading.Lock()

    def write(self, block: np.ndarray) -> None:
        with self.lock:
            if len(block) > self.capacity:
                block = block[-self.capacity:]
            excess = max(0, self.size + len(block) - self.capacity)
            if excess:
                self.read_index = (self.read_index + excess) % self.capacity
                self.size -= excess
                self.overflows += 1
            index = (self.read_index + self.size) % self.capacity
            first = min(len(block), self.capacity - index)
            self.data[index:index + first] = block[:first]
            self.data[:len(block) - first] = block[first:]
            self.size += len(block)

    def read(self, frames: int) -> tuple[np.ndarray, int]:
        result = np.zeros((frames, self.data.shape[1]), dtype=np.float32)
        with self.lock:
            count = min(frames, self.size)
            first = min(count, self.capacity - self.read_index)
            result[:first] = self.data[self.read_index:self.read_index + first]
            result[first:count] = self.data[:count-first]
            self.read_index = (self.read_index + count) % self.capacity
            self.size -= count
            self.underruns += count < frames
        return result, count


class AudioSynchronizer:
    def __init__(self, target: int):
        self.target = target
        self.filtered = float(target)
        self.integral = 0.
        self.ppm = 0.

    def update(self, queued: int, elapsed: float) -> float:
        alpha = min(1., elapsed / 2.)
        self.filtered += alpha * (queued - self.filtered)
        error = (self.filtered - self.target) / max(self.target, 1)
        self.integral = float(np.clip(self.integral + error * elapsed * 50, -1500, 1500))
        self.ppm = float(np.clip(error * 1500 + self.integral, -2000, 2000))
        return 1. + self.ppm / 1e6


class AudioResampler:
    def __init__(self, source_rate: int, output_rate: int, channels: int):
        self.source_rate, self.output_rate = source_rate, output_rate
        self.stream = soxr.ResampleStream(source_rate * 1.0021, output_rate, channels,
                                         dtype='float32', quality='HQ', vr=True)

    def process(self, block: np.ndarray, ratio: float) -> np.ndarray:
        self.stream.set_io_ratio(self.source_rate * ratio, self.output_rate,
                                 slew_len=max(1, int(len(block) * self.output_rate / self.source_rate)))
        return self.stream.resample_chunk(np.ascontiguousarray(block, dtype=np.float32))


class AudioRouter:
    def __init__(self, source_rate: int, output_rate: int, channels: int, buffer_ms: int, delay_ms: int):
        self.channels, self.rate, self.source_rate = channels, output_rate, source_rate
        self.target = int(output_rate * (buffer_ms + delay_ms) / 1000)
        self.buffer = AudioBuffer(self.target + int(output_rate * .4), channels)
        self.sync = AudioSynchronizer(self.target)
        self.resampler = AudioResampler(source_rate, output_rate, channels)
        self.primed = False
        self.last = np.zeros(channels, dtype=np.float32)
        self.gain = 0.
        self.peak = 0.
        self.callback_flags = 0

    def push(self, block: np.ndarray) -> None:
        mapped = stereo(block)
        if self.channels == 1:
            mapped = mapped.mean(axis=1, keepdims=True)
        ratio = self.sync.update(self.buffer.size, len(block) / self.source_rate) if self.primed else 1.
        self.buffer.write(self.resampler.process(mapped, ratio))

    def pull(self, frames: int, gain: float) -> np.ndarray:
        if not self.primed:
            if self.buffer.size < self.target:
                return np.zeros((frames, self.channels), dtype=np.float32)
            self.primed = True
            self.gain = 0.
        result, count = self.buffer.read(frames)
        result *= np.linspace(self.gain, gain, frames, dtype=np.float32)[:, None]
        self.gain = gain
        if count < frames:
            fade = min(count, max(1, int(self.rate * .005)))
            if fade:
                result[count-fade:count] *= np.linspace(1., 0., fade)[:, None]
            self.primed = False
        np.clip(result, -1, 1, out=result)
        self.peak = float(np.max(np.abs(result))) if frames else 0.
        return result

    def snapshot(self) -> dict:
        return {'buffer_ms': 1000 * self.buffer.size / self.rate,
                'resampler_ms': 1000 * self.resampler.stream.delay() / self.rate,
                'underruns': self.buffer.underruns, 'overflows': self.buffer.overflows,
                'flags': self.callback_flags, 'ppm': self.sync.ppm, 'peak': self.peak,
                'primed': self.primed, 'rate': self.rate}
