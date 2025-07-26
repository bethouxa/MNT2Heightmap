import MNT2Heightmap
from pathlib import Path
import os
from datetime import datetime
import tempfile
import png


class TestASCFile:
    def test_NODATA_handling_on_load(self):
        nodata = MNT2Heightmap.ASCFile(Path("./SampleASCFiles/sample_NODATA.asc"))
        _ = nodata.data  # Populates has_nodata
        assert nodata.has_nodata is True
        nonodata = MNT2Heightmap.ASCFile(Path("./SampleASCFiles/sample_1.asc"))
        _ = nonodata.data
        assert nonodata.has_nodata is False

    def test_image_data_is_valid(self):
        with tempfile.TemporaryDirectory() as outdir:
            a = MNT2Heightmap.ASCFile(Path("./SampleASCFiles/sample_1.asc"))
            image_data = a.toImageData()
            img = png.from_array(image_data.tolist(), mode="L;16")
            img.save(Path(outdir)/'output.png')


class TestPathParsing:
    def test_folder_input(self):
        infiles, outpath = MNT2Heightmap._make_paths(
            inpath=Path("./SampleASCFiles"),
            outpath=Path("."),
            dsf=1,
            modifier=lambda x: x,
            transp=False
        )
        date = datetime.today().strftime('%Y-%m-%d')
        expected_infiles = [p.resolve() for p in Path("./SampleASCFiles").iterdir()]
        infiles = [infile.resolve() for infile in infiles]
        assert infiles == expected_infiles
        assert outpath.resolve() == Path(f".\SampleASCFiles_scale1_{date}.png").resolve()

    def test_folder_output(self):
        infiles, outpath = MNT2Heightmap._make_paths(
            inpath=Path("./SampleASCFiles"),
            outpath=Path("."),
            dsf=1,
            modifier=lambda x: x,
            transp=False
        )
        date = datetime.today().strftime('%Y-%m-%d')
        assert outpath.resolve() == Path(f"./SampleASCFiles_scale1_{date}.png").resolve()
