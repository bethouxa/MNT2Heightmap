"""Fetch or generate the input files used by the benchmarks in SampleASCFiles/bench.

largeset   every 5 m tile of IGN's RGE ALTI® delivery for Isère (D038), 383 tiles
realistic  every 25 m tile of IGN's BD ALTI® delivery for Isère (D038), 27 tiles
tinyfiles  1224 generated 5x5 tiles, to measure per-file overhead

IGN distributes both products as one 7z archive per département on the Géoplateforme
(https://data.geopf.fr/telechargement/resource/RGEALTI and .../BDALTI). For those sets this
script downloads the archive, checks its SHA-256 hash, extracts the .asc tiles listed
in SampleASCFiles/bench/<set>.sha256 and checks each tile against that list.
Extraction needs 7-Zip (7z / 7zz / 7za on PATH, or the default Windows install).

The tiny tiles are generated: their values come from SHA-256, so every run, on any
machine and Python version, writes the same bytes.

Data: RGE ALTI® and BD ALTI® by INSTITUT NATIONAL DE L'INFORMATION GEOGRAPHIQUE ET
FORESTIERE, under Open License 2.0.

Usage:
    python prepare_bench_data.py                  # fetch/generate whatever is missing
    python prepare_bench_data.py realistic        # only some sets
    python prepare_bench_data.py --force          # redo and overwrite
    python prepare_bench_data.py --keep-archive   # keep IGN's 7z files

Disclaimer: this script was AI-generated.    
"""

import argparse
import hashlib
import http.client
import importlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import ModuleType
from typing import BinaryIO, Final, Protocol, TypedDict


class ProgressBar(Protocol):
    """The part of the tqdm progress bar that this script uses."""

    def update(self, n: int) -> object: ...

    def close(self) -> None: ...


class IgnArchive(TypedDict):
    """The data of one IGN archive.

    Keys:
        description: A text that the script shows before the download.
        url: The download URL of the 7z archive.
        size: The size of the archive in bytes.
        sha256: The SHA-256 hash of the archive.
    """

    description: str
    url: str
    size: int
    sha256: str


TQDM: ModuleType | None
try:
    TQDM = importlib.import_module("tqdm")
except ImportError:  # The progress bar is optional.
    TQDM = None

ROOT: Final[Path] = Path(__file__).resolve().parent
BENCH: Final[Path] = ROOT / "SampleASCFiles" / "bench"
GEOPF: Final[str] = "https://data.geopf.fr/telechargement/download"

# IGN gives only an MD5 hash for each archive. MD5 is not safe, thus the script
# does not use it. The SHA-256 hashes below are of the archives that IGN supplied
# on 2026-12-20. On that date, their MD5 hashes were equal to the IGN values.
IGN_DATASETS: Final[dict[str, IgnArchive]] = {
    "largeset": {
        "description": "RGE ALTI 2.0, 5 m, ASC, Lambert-93/IGN69 - Isere (D038), edition 2020-11-13",
        "url": f"{GEOPF}/RGEALTI/RGEALTI_2-0_5M_ASC_LAMB93-IGN69_D038_2020-11-13/"
               "RGEALTI_2-0_5M_ASC_LAMB93-IGN69_D038_2020-11-13.7z",
        "size": 505357331,
        "sha256": "9072233a94aab925fb7ac2ba3d48802860a6c4e935182e9ed42673e943df62c6",
    },
    "realistic": {
        "description": "BD ALTI 2.0, 25 m, ASC, Lambert-93/IGN69 - Isere (D038), edition 2020-11-13",
        "url": f"{GEOPF}/BDALTI/BDALTIV2_2-0_25M_ASC_LAMB93-IGN69_D038_2020-11-13/"
               "BDALTIV2_2-0_25M_ASC_LAMB93-IGN69_D038_2020-11-13.7z",
        "size": 50536882,
        "sha256": "9ad9ef20163cbe3b1351c18429b2f0cef86de46351f4d982360bbdcc9459f080",
    },
}

# The tiny tiles cycle through the corners of SampleASCFiles/sample_{1,2,3}.asc, which the
# tinyfiles benchmark used to copy 408 times each, so the output image keeps the same size.
TINY_COUNT: Final[int] = 1224
TINY_SIZE: Final[int] = 5
TINY_CORNERS: Final[list[tuple[int, int]]] = [(25, 25), (30, 25), (30, 25)]

DATASETS: Final[list[str]] = [*IGN_DATASETS, "tinyfiles"]

CHUNK: Final[int] = 1 << 20


def read_manifest(path: Path) -> dict[str, str]:
    """Read a checksum list and return its entries.

    The checksum list has the format of the sha256sum tool. Each line has a
    SHA-256 value, then a file name. The function ignores empty lines. It
    removes the binary-mode mark (*) from the start of a file name.

    Parameters:
        path: The path of the checksum list.

    Return value:
        A dict. The keys are the file names. The values are the SHA-256 values
        in lowercase.
    """
    entries: dict[str, str] = {}
    line: str
    digest: str
    name: str
    for line in path.read_text(encoding="ascii").splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            entries[name.lstrip("*")] = digest.lower()
    return entries


def sha256_file(path: Path) -> str:
    """Calculate the SHA-256 hash of a file.

    The function reads the file in blocks of 1 MiB. Thus, it can calculate the
    hash of a large file with little memory.

    Parameters:
        path: The path of the file.

    Return value:
        The hash as a hexadecimal string.
    """
    h: hashlib._Hash = hashlib.sha256()
    f: BinaryIO
    chunk: bytes
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def find_7z() -> str:
    """Find the 7-Zip program.

    First, the function examines the PATH for these commands, in this
    sequence: 7z, 7zz, 7za. If the PATH does not contain one of these
    commands, the function examines the 7-Zip folder in each Windows program
    folder.

    If the function does not find 7-Zip, it stops the script with an error
    message.

    Return value:
        The path of the 7-Zip program.
    """
    name: str
    exe: str | None
    for name in ("7z", "7zz", "7za"):
        exe = shutil.which(name)
        if exe:
            return exe
    base: str | None
    candidate: Path
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
        if base:
            candidate = Path(base) / "7-Zip" / "7z.exe"
            if candidate.is_file():
                return str(candidate)
    sys.exit("7-Zip not found: install it (https://www.7-zip.org) or put 7z/7zz/7za on PATH")


def download(url: str, target: Path, expected_size: int, retries: int = 5) -> None:
    """Download a file to a local path.

    If the local file contains the first part of the download, the function
    continues the download from the end of that part. It sends an HTTP Range
    request for the remaining bytes. If the server does not accept the Range
    request, the function starts the download again from the start.

    If the local file has more bytes than expected_size, the function deletes
    the file and starts the download again.

    If a network error occurs, the function waits, then starts the download
    again. The wait time becomes longer after each error. The maximum wait
    time is 30 seconds.

    If the tqdm package is installed, the function shows a progress bar.

    Parameters:
        url: The URL of the file.
        target: The local path for the file.
        expected_size: The size of the file in bytes.
        retries: The maximum number of times that the function starts the
            download.

    Raises:
        urllib.error.URLError, http.client.HTTPException, TimeoutError or
        ConnectionError: The last network error, if all the downloads stop
            with an error.
        RuntimeError: If the size of the local file is not equal to
            expected_size at the end.
    """
    attempt: int
    have: int
    request: urllib.request.Request
    response: http.client.HTTPResponse
    bar: ProgressBar | None
    out: BinaryIO
    chunk: bytes
    for attempt in range(1, retries + 1):
        have = target.stat().st_size if target.exists() else 0
        if have == expected_size:
            return
        if have > expected_size:
            target.unlink()
            have = 0
        request = urllib.request.Request(url, headers={"User-Agent": "topo2stl-bench-downloader"})
        if have:
            request.add_header("Range", f"bytes={have}-")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                if have and response.status != 206:  # The server ignored the range: start again.
                    have = 0
                bar = TQDM.tqdm(total=expected_size, initial=have, unit="B", unit_scale=True,
                                unit_divisor=1024, desc=target.name) if TQDM else None
                with open(target, "ab" if have else "wb") as out:
                    while chunk := response.read(CHUNK):
                        out.write(chunk)
                        if bar:
                            bar.update(len(chunk))
                if bar:
                    bar.close()
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError) as e:
            if attempt == retries:
                raise
            print(f"  download interrupted ({e}), retrying ({attempt}/{retries})...")
            time.sleep(min(2 ** attempt, 30))
    size: int = target.stat().st_size
    if size != expected_size:
        raise RuntimeError(f"{target.name}: got {size} bytes, expected {expected_size}")


def fetch_ign(name: str, force: bool, keep_archive: bool) -> bool:
    """Download one IGN dataset and put its tiles in the benchmark folder.

    The function does these steps:

    1. It compares the tiles in SampleASCFiles/bench/<name> with the checksum
       list SampleASCFiles/bench/<name>.sha256. If all the tiles are in the
       folder and force is False, the function stops.
    2. It downloads the 7z archive into SampleASCFiles/bench/.download.
    3. It compares the SHA-256 hash of the archive with the hash in
       IGN_DATASETS.
    4. It extracts all the .asc files into a temporary folder.
    5. It calculates the SHA-256 hash of each tile in the checksum list. If
       the hash is correct, it moves the tile into the dataset folder.
    6. If keep_archive is False, it deletes the archive.

    Step 1 does not calculate the hashes of the tiles that are in the folder.
    It only finds the file names that are not in the folder.

    Parameters:
        name: The name of the dataset, for example "largeset". The name must
            be a key of IGN_DATASETS.
        force: If True, the function downloads all the tiles again and
            replaces them.
        keep_archive: If True, the function does not delete the archive.

    Return value:
        True if all the tiles are correct. False if one or more tiles are not
        in the archive or have an incorrect hash. The function writes a
        message for each of these tiles.

    Raises:
        RuntimeError: If the SHA-256 hash of the archive is not correct. The
            function deletes the archive before it raises the error.
        subprocess.CalledProcessError: If 7-Zip stops with an error.
    """
    spec: IgnArchive = IGN_DATASETS[name]
    dest: Path = BENCH / name
    expected: dict[str, str] = read_manifest(BENCH / f"{name}.sha256")
    missing: list[str] = [n for n in expected if not (dest / n).is_file()]
    if not missing and not force:
        print(f"[{name}] all {len(expected)} tiles already present in {dest.relative_to(ROOT)}, skipping "
              f"(use --force to re-download)")
        return True

    print(f"[{name}] {spec['description']}")
    print(f"[{name}] {len(expected) if force else len(missing)} of {len(expected)} tiles to fetch")

    archive_dir: Path = BENCH / ".download"
    archive_dir.mkdir(parents=True, exist_ok=True)
    archive: Path = archive_dir / spec["url"].rsplit("/", 1)[1]
    download(spec["url"], archive, spec["size"])

    print(f"[{name}] checking archive SHA-256...")
    if sha256_file(archive) != spec["sha256"]:
        archive.unlink()
        raise RuntimeError(f"{archive.name}: SHA-256 mismatch, the archive was deleted; run the script again")

    print(f"[{name}] extracting tiles...")
    dest.mkdir(parents=True, exist_ok=True)
    bad: list[str] = []
    tmp: str
    tile: str
    digest: str
    src: Path
    with tempfile.TemporaryDirectory(dir=archive_dir) as tmp:
        subprocess.run([find_7z(), "e", "-y", "-bso0", "-bsp0", f"-o{tmp}", str(archive), "*.asc", "-r"],
                       check=True)
        for tile, digest in expected.items():
            src = Path(tmp) / tile
            if not src.is_file():
                bad.append(f"{tile}: not in archive")
            elif sha256_file(src) != digest:
                bad.append(f"{tile}: checksum differs from manifest")
            else:
                shutil.move(src, dest / tile)

    if not keep_archive:
        archive.unlink()
        if not any(archive_dir.iterdir()):
            archive_dir.rmdir()

    if bad:
        print(f"[{name}] {len(bad)} tile(s) failed:", *bad, sep="\n  ")
        return False
    print(f"[{name}] {len(expected)} tiles verified in {dest.relative_to(ROOT)}")
    return True


def tiny_tile(index: int) -> bytes:
    """Make the content of one tiny tile.

    The tile has 5 columns and 5 rows. Its header has the same format as the
    header of SampleASCFiles/sample_1.asc. Each line ends with CR LF. There is
    no line end after the last row.

    The function uses the corners in TINY_CORNERS in sequence. Tile 0 has the
    first corner, tile 1 has the second corner, and tile 2 has the third
    corner. Tile 3 has the first corner again.

    The values are integers from 0 to 99. The function calculates them from
    the SHA-256 hash of a text that contains the index. Thus, the same index
    always gives the same tile, on all computers and with all Python versions.

    Parameters:
        index: The number of the tile. The first tile is 0.

    Return value:
        The content of the tile as ASCII bytes.
    """
    xll: int
    yll: int
    xll, yll = TINY_CORNERS[index % len(TINY_CORNERS)]
    digest: bytes = hashlib.sha256(f"topo2stl tiny tile {index}".encode()).digest()
    values: list[int] = [b % 100 for b in digest[:TINY_SIZE * TINY_SIZE]]
    header: list[str] = [
        f"ncols        {TINY_SIZE}",
        f"nrows        {TINY_SIZE}",
        f"xllcorner    {xll}",
        f"yllcorner    {yll}",
        "cellsize     1.000000000000",
        "NODATA_value  -99999.00",
        "",
    ]
    rows: list[str] = [" " + " ".join(str(v) for v in values[r * TINY_SIZE:(r + 1) * TINY_SIZE])
                       for r in range(TINY_SIZE)]
    return "\r\n".join(header + rows).encode("ascii")


def generate_tiny(force: bool) -> bool:
    """Make all the tiny tiles in SampleASCFiles/bench/tinyfiles.

    The function writes TINY_COUNT files: tiny_0000.asc, tiny_0001.asc, and
    so on. Each file contains the result of tiny_tile for its number.

    If all the files are in the folder and force is False, the function does
    not write the files. It does not compare the content of these files with
    the correct content.

    The function does not delete other files in the folder.

    Parameters:
        force: If True, the function writes all the files again.

    Return value:
        Always True. The value has the same meaning as the return value of
        fetch_ign.
    """
    dest: Path = BENCH / "tinyfiles"
    names: list[str] = [f"tiny_{i:04d}.asc" for i in range(TINY_COUNT)]
    if not force and all((dest / n).is_file() for n in names):
        print(f"[tinyfiles] all {TINY_COUNT} tiles already present in {dest.relative_to(ROOT)}, skipping "
              f"(use --force to regenerate)")
        return True
    dest.mkdir(parents=True, exist_ok=True)
    i: int
    n: str
    for i, n in enumerate(names):
        (dest / n).write_bytes(tiny_tile(i))
    print(f"[tinyfiles] {TINY_COUNT} tiles generated in {dest.relative_to(ROOT)}")
    return True


def main() -> None:
    """Read the command-line arguments and prepare the datasets.

    The arguments select the datasets. If there are no arguments, the
    function prepares all the datasets in DATASETS. For each IGN dataset, the
    function calls fetch_ign. For the tinyfiles dataset, it calls
    generate_tiny.

    The script stops with exit code 0 if all the datasets are correct. It
    stops with exit code 1 if one or more datasets are not correct. It stops
    with exit code 2 if an argument is not a dataset name.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("datasets", nargs="*", metavar="DATASET",
                        help=f"which benchmark sets to prepare: {', '.join(DATASETS)} (default: all)")
    parser.add_argument("--force", action="store_true", help="redo and overwrite existing tiles")
    parser.add_argument("--keep-archive", action="store_true",
                        help="keep IGN's 7z archives in SampleASCFiles/bench/.download")
    args: argparse.Namespace = parser.parse_args()
    datasets: list[str] = args.datasets or DATASETS
    force: bool = args.force
    keep_archive: bool = args.keep_archive
    unknown: set[str] = set(datasets) - set(DATASETS)
    if unknown:
        parser.error(f"unknown dataset(s): {', '.join(sorted(unknown))}; choose from {', '.join(DATASETS)}")

    ok: bool = True
    name: str
    for name in datasets:
        if name in IGN_DATASETS:
            ok &= fetch_ign(name, force, keep_archive)
        else:
            ok &= generate_tiny(force)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
