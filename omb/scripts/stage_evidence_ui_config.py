"""Add or remove the disabled AARS-Test fixture entry while OpenMausBot is stopped."""
import argparse
import json
import os
from pathlib import Path
import stat
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT.parents[1] / 'outputs/OMB_003E_GATE_REVIEW/openmausbot-evidence-probe.DISABLED.local.json'
CONFIG = Path.home() / '.openmausbot/config.json'
TEMPORARY = CONFIG.with_name('.config.omb003-evidence-scope.tmp')
PROBE = 'aars-evidence-probe'


def transform(config, operation):
    servers = config['mcpServers']
    entry = json.loads(TEMPLATE.read_text())['mcpServers'][PROBE]
    target = servers['aars-local']['bot']
    if not target or servers['aars-task-dev']['bot'] != target or entry['bot'] != target:
        raise SystemExit('Existing AARS-Test scope does not match the fixture')
    if entry['enabled'] is not False or not Path(entry['command']).is_file() or not Path(entry['args'][0]).is_file():
        raise SystemExit('Fixture configuration or executable is invalid')
    if operation == 'remove':
        if servers.get(PROBE) != entry:
            raise SystemExit('Refusing to remove a modified or active fixture')
        del servers[PROBE]
    else:
        if PROBE in servers:
            raise SystemExit('Refusing to overwrite an existing fixture entry')
        servers[PROBE] = entry
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('preview', 'add', 'remove'))
    args = parser.parse_args()
    info = CONFIG.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
        raise SystemExit('Unexpected configuration path or permissions')
    original = CONFIG.read_bytes()
    new = transform(json.loads(original), args.operation)
    if args.operation == 'preview':
        if transform(new, 'remove') != json.loads(original):
            raise SystemExit('Configuration rollback did not preserve the source')
        print('PREVIEW_PASS')
        return
    listener = subprocess.run(['lsof', '-nP', '-iTCP:8799', '-sTCP:LISTEN'],
                              capture_output=True, timeout=5)
    if listener.returncode != 1 or listener.stdout or listener.stderr:
        raise SystemExit('OpenMausBot must be stopped before updating configuration')
    descriptor = os.open(TEMPORARY, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(descriptor, 'w') as handle:
            json.dump(new, handle, indent=2, ensure_ascii=False)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        if CONFIG.read_bytes() != original:
            raise SystemExit('Configuration changed while preparing the update')
        os.replace(TEMPORARY, CONFIG)
    finally:
        TEMPORARY.unlink(missing_ok=True)
    print('SCOPED_CONFIGURATION_UPDATED')


if __name__ == '__main__':
    main()
