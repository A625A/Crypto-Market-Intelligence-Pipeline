"""Save one pipeline file safely.

Every step hands its finished result to save(). Folders, file formats and
temporary files are handled here, so no other module has to think about them.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory


def save(data, path) -> None:
    """Replace the file at path with data, or leave the old file untouched.

    The ending of path picks the format: .csv and .parquet take a DataFrame,
    .json takes a dict or list.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Write next to the target first. The final replace is a single step, so
    # nobody can ever read a half-written file.
    with TemporaryDirectory(dir=path.parent) as folder:
        staged = Path(folder) / path.name

        if path.suffix == ".csv":
            data.to_csv(staged, index=False)
        elif path.suffix == ".parquet":
            data.to_parquet(staged, index=False)
        elif path.suffix == ".json":
            staged.write_text(json.dumps(data, indent=2), encoding="utf-8")
        else:
            raise ValueError(f"Cannot save {path.name}: use .csv, .parquet or .json.")

        staged.replace(path)
