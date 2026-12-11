"""Check the distributed content-only Unreal project and its configuration."""
import argparse
import configparser
import io
import json
from pathlib import Path, PurePosixPath
import zipfile


def verify(path):
    with zipfile.ZipFile(path) as archive:
        if archive.testzip():
            raise ValueError("Invalid archive checksum")
        projects = [name for name in archive.namelist() if name.endswith(".uproject")]
        if len(projects) != 1:
            raise ValueError("Expected one Unreal project")
        root = PurePosixPath(projects[0]).parent
        descriptor = json.loads(archive.read(projects[0]))
        plugins = {entry["Name"]: entry["Enabled"] for entry in descriptor["Plugins"]}
        if plugins.get("AndroidFileServer") is not False:
            raise ValueError("Android file server must be disabled in this desktop project")
        config = configparser.ConfigParser()
        config.read_string(archive.read(str(root / "Config/DefaultEngine.ini")).decode())
        maps = "/Script/EngineSettings.GameMapsSettings"
        if config.sections() != [maps] or set(config[maps]) != {"editorstartupmap", "gamedefaultmap"}:
            raise ValueError("Unexpected distributed project settings")
        for name in archive.namelist():
            parts = PurePosixPath(name).parts
            if name.startswith("/") or ".." in parts or any(p in {"Saved","Intermediate","DDC",".git"} for p in parts):
                raise ValueError(f"Unexpected project archive path: {name}")
            data = archive.read(name)
            if zipfile.is_zipfile(io.BytesIO(data)):
                raise ValueError("Unexpected nested archive")
            for marker in ("SecurityToken=", "BEGIN PRIVATE KEY", "BEGIN OPENSSH PRIVATE KEY"):
                if any(marker.lower().encode(enc) in data.lower() for enc in ("ascii","utf-16-le")):
                    raise ValueError(f"Unexpected credential field in {name}")
        print(f"{path.name} verified; startup map {config[maps]['editorstartupmap']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="+")
    for path in parser.parse_args().archives:
        verify(path)
