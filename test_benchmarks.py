import MNT2Heightmap
from pathlib import Path
from numpy import sqrt


def test_benchmark_defaults(benchmark, tmp_path):
    infiles = list(Path("SampleASCFiles/bench/realistic").iterdir())
    outfile = Path(tmp_path/"output_bench.png")
    outfile.unlink(missing_ok=True)
    benchmark.pedantic(MNT2Heightmap.process_files, args=(infiles, outfile, 4500), rounds=1, iterations=1)


def test_benchmark_nomodifier(benchmark, tmp_path):
    infiles = list(Path("SampleASCFiles/bench/realistic").iterdir())
    outfile = Path(tmp_path/"output_bench.png")
    outfile.unlink(missing_ok=True)
    benchmark.pedantic(MNT2Heightmap.process_files, args=(infiles, outfile, 4500, 1, False, lambda x: x,False), rounds=1, iterations=1)


def test_benchmark_sqrtmodifier(benchmark, tmp_path):
    infiles = list(Path("SampleASCFiles/bench/realistic").iterdir())
    outfile = Path(tmp_path / "output_bench.png")
    outfile.unlink(missing_ok=True)
    benchmark.pedantic(MNT2Heightmap.process_files, args=(infiles, outfile, 4500, 1, False, sqrt, False), rounds=1, iterations=1)


def test_benchmark_largeset(benchmark, tmp_path):
    infiles = list(Path("SampleASCFiles/bench/largeset").iterdir())
    outfile = Path(tmp_path / "output_bench.png")
    outfile.unlink(missing_ok=True)
    benchmark.pedantic(MNT2Heightmap.process_files, args=(infiles, outfile, 4500, 1, False, lambda x: x, False), rounds=1, iterations=1)


def test_benchmark_tinyfiles(benchmark, tmp_path):
    infiles = list(Path("SampleASCFiles/bench/tinyfiles").iterdir())
    outfile = Path(tmp_path / "output_bench.png")
    outfile.unlink(missing_ok=True)
    benchmark.pedantic(MNT2Heightmap.process_files, args=(infiles, outfile, 4500, 1, False, lambda x: x, False), rounds=1, iterations=1)

