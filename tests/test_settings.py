import json
from audiosync.settings import SettingsManager


def test_atomic_unicode_roundtrip(tmp_path):
    path = tmp_path / 'settings.json'
    manager = SettingsManager(path)
    manager.data = {'last': {'primary': 'Słuchawki'}, 'profiles': {'Movies': {'delay': 140}}}
    manager.save()
    assert SettingsManager(path).data == manager.data
    assert not path.with_suffix('.tmp').exists()


def test_corrupt_json_uses_defaults(tmp_path):
    path = tmp_path / 'settings.json'
    path.write_text('{bad json')
    assert SettingsManager(path).data == {}
