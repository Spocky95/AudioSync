import json
from dataclasses import asdict
from audiosync.devices import DeviceManager

if __name__ == '__main__':
    print(json.dumps([asdict(d) for d in DeviceManager().scan()], indent=2, ensure_ascii=False))
