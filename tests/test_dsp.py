import numpy as np
import pytest
from audiosync.dsp import AudioBuffer, AudioResampler, AudioRouter, AudioSynchronizer, stereo
from audiosync.engine import RouteConfig


def test_ring_wrap_and_overflow_keeps_newest():
    buffer = AudioBuffer(5, 1)
    buffer.write(np.arange(4, dtype='float32')[:, None])
    assert buffer.read(3)[0][:, 0].tolist() == [0, 1, 2]
    buffer.write(np.arange(4, 10, dtype='float32')[:, None])
    assert buffer.read(5)[0][:, 0].tolist() == [5, 6, 7, 8, 9]
    assert buffer.overflows == 1


def test_underrun_is_zero_filled_and_counted():
    buffer = AudioBuffer(8, 2)
    buffer.write(np.ones((2, 2), dtype='float32'))
    result, count = buffer.read(5)
    assert count == 2
    assert np.all(result[2:] == 0)
    assert buffer.underruns == 1


@pytest.mark.parametrize('rate', [44100, 48000, 96000])
def test_resampler_frequency_and_continuity(rate):
    source_rate = 48000
    x = .5 * np.sin(2 * np.pi * 1000 * np.arange(source_rate) / source_rate)
    resampler = AudioResampler(source_rate, rate, 2)
    chunks = [resampler.process(np.repeat(part[:, None], 2, axis=1).astype('float32'), 1.)
              for part in np.array_split(x, 100)]
    y = np.concatenate(chunks)[1000:, 0]
    peak_hz = np.argmax(abs(np.fft.rfft(y))) * rate / len(y)
    assert abs(peak_hz - 1000) < 2
    assert np.max(np.abs(np.diff(y))) < .09
    assert abs(np.sqrt(np.mean(y*y)) - .35355) < .002


def test_channel_mapping_includes_center_without_lfe():
    block = np.zeros((10, 8), dtype='float32')
    block[:, 2] = .5
    block[:, 3] = 1.
    assert np.allclose(stereo(block), .35355)


def test_delay_primes_before_audio_and_recovers_from_underrun():
    router = AudioRouter(48000, 48000, 2, 30, 200)
    block = np.ones((480, 2), dtype='float32') * .1
    for _ in range(20):
        router.push(block)
        assert not router.pull(480, 1.).any()
    for _ in range(10):
        router.push(block)
    assert router.pull(480, 1.).any()
    for _ in range(50):
        router.pull(480, 1.)
    assert not router.primed
    assert router.buffer.underruns == 1


@pytest.mark.parametrize('ppm', [-1000, -100, 100, 1000])
def test_clock_controller_bounds_ten_minutes_of_drift(ppm):
    controller = AudioSynchronizer(4800)
    queued = 4800.
    for _ in range(60000):
        ratio = controller.update(round(queued), .01)
        queued += 480 * (1 + ppm / 1e6) / ratio - 480
        assert 1000 < queued < 9000
    assert abs(queued - 4800) < 100
    assert abs(controller.ppm - ppm) < 30


@pytest.mark.parametrize('outputs', [['a'], ['b', 'b'], []])
def test_route_rejects_feedback_or_duplicate_outputs(outputs):
    with pytest.raises(ValueError):
        RouteConfig('a', outputs).validate()


def test_two_routes_have_independent_delays_and_rates():
    a = AudioRouter(48000, 44100, 2, 30, 0)
    b = AudioRouter(48000, 48000, 2, 30, 500)
    for _ in range(20):
        block = np.ones((480, 2), dtype='float32') * .1
        a.push(block)
        b.push(block)
        a.pull(441, 1.)
        assert not b.pull(480, 1.).any()
    assert a.primed and not b.primed
