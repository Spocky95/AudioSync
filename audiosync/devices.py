"""Fresh WASAPI enumeration; stable Core Audio endpoint identities."""
from dataclasses import dataclass
import pyaudiowpatch as pa
from pycaw.pycaw import AudioUtilities


@dataclass(frozen=True)
class Device:
    id: str
    name: str
    index: int
    rate: int
    channels: int
    loopback: int
    capture_channels: int


class DeviceManager:
    def enumerate(self, audio: pa.PyAudio) -> list[Device]:
        endpoints = AudioUtilities.GetAllDevices(data_flow=0, device_state=1)
        host = audio.get_host_api_info_by_type(pa.paWASAPI)
        result = []
        for info in audio.get_device_info_generator():
            if info['hostApi'] != host['index'] or info['isLoopbackDevice'] or not info['maxOutputChannels']:
                continue
            matches = [e for e in endpoints if e.FriendlyName == info['name']]
            # Never silently reconnect to an ambiguous endpoint.
            if len(matches) != 1:
                continue
            loop = audio.get_wasapi_loopback_analogue_by_dict(info)
            result.append(Device(matches[0].id, info['name'], info['index'],
                                 int(info['defaultSampleRate']), int(info['maxOutputChannels']),
                                 loop['index'], int(loop['maxInputChannels'])))
        return result

    def scan(self) -> list[Device]:
        with pa.PyAudio() as audio:
            return self.enumerate(audio)

    def volume(self, device_id: str, value: float | None = None) -> float:
        for device in AudioUtilities.GetAllDevices(data_flow=0, device_state=1):
            if device.id == device_id:
                endpoint = device.EndpointVolume
                if value is not None:
                    endpoint.SetMasterVolumeLevelScalar(max(0., min(1., value)), None)
                return endpoint.GetMasterVolumeLevelScalar()
        raise RuntimeError('Endpoint disconnected')
