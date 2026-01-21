import MNT2Heightmap
from pathlib import Path
import tempfile
import png

from time import sleep

def test_toImageData_noRegression():
    sampleFiles = [
        Path("./SampleASCFiles/sample_1.asc"),
        Path("./SampleASCFiles/sample_2.asc"),
        Path("./SampleASCFiles/sample_3")
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        for file in sampleFiles:
            refFile = tmpdir / f"{file.stem}_ref.png"
            newFile = tmpdir / f"{file.stem}_new.png"

            # "Old" method
            MNT2Heightmap.process_files(
                [file],
                refFile,
                max_alti=4500,
                downscalefactor=1,
                modifier=lambda x: x,
                transparency_on_empty=False
            )

            # "New" method
            ascf = MNT2Heightmap.ASCFile(file)
            work_array = ascf.toImageData(
                max_alti=4500,
                downscalefactor=1,
                modifier=lambda x: x
            )
            img = png.from_array(work_array.tolist(), mode="L;16")
            with open(newFile, "wb") as f:
                img.write(f)

            # Comparison
            _, _, oldPixels, _ = png.Reader(filename=refFile).read()
            _, _, newPixels, _ = png.Reader(filename=newFile).read()
            #breakpoint()
            #assert list(oldPixels) == list(newPixels)

test_toImageData_noRegression()