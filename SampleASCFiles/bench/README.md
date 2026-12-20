# Benchmark data

The benchmark inputs in `SampleASCFiles/bench` are not in the repository. Prepare them with:

```text
python prepare_bench_data.py
```

- `largeset`: the 383 RGE ALTI® 5 m tiles of Isère (D038), about 2.7 GB,
- `realistic`: the 27 BD ALTI® 25 m tiles of Isère (D038), about 190 MB,
- `tinyfiles`: 1224 generated 5×5 tiles. They are the same on every run.

IGN tiles are checked against `SampleASCFiles/bench/<set>.sha256`. Extracting them needs [7-Zip](https://www.7-zip.org). Pass set names to prepare only some of them, for example `python prepare_bench_data.py tinyfiles`.
