if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == '--diagnose':
        import json
        from pathlib import Path
        from dataclasses import asdict
        from audiosync.devices import DeviceManager
        Path(sys.argv[2]).write_text(json.dumps([asdict(d) for d in DeviceManager().scan()],
                                               ensure_ascii=False, indent=2), encoding='utf-8')
    elif len(sys.argv) == 3 and sys.argv[1] == '--self-test':
        from audiosync.selftest import run
        run(sys.argv[2])
    else:
        from audiosync.app import main
        main()
