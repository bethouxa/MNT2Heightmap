import MNT2Heightmap
from pathlib import Path
import os
from datetime import datetime
import tempfile
import png
import pytest


class TestASCFile:
    def test_NODATA_handling_on_load(self):
        """Check if NODATA values are correctly identified"""
        nodata = MNT2Heightmap.ASCFile(Path("./SampleASCFiles/sample_NODATA.asc"))
        assert nodata.has_nodata is True

        nonodata = MNT2Heightmap.ASCFile(Path("./SampleASCFiles/sample_1.asc"))
        assert nonodata.has_nodata is False

    def test_image_data_is_valid(self, tmp_path):
        """Tests that the returned image data is valid"""
        a = MNT2Heightmap.ASCFile(Path("./SampleASCFiles/sample_1.asc"))
        image_data = a.toImageData()
        img = png.from_array(image_data.tolist(), mode="L;16")
        img.save(Path(tmp_path)/'output.png')  # Will error if data is invalid


class TestPathParsing:
    """Tests relevant to path parsing (mostly _make_paths function)"""    

    def test_input_single_file(self, tmp_path):
        test_file = tmp_path / "single.asc"
        test_file.touch()
        infiles, _ = MNT2Heightmap._make_paths(inpaths=[str(test_file)])
        assert len(infiles) == 1
        assert infiles[0].resolve() == test_file.resolve()

    def test_folder_as_input(self, tmp_path):
        """
        When input = "c:/directory/", make_paths gives ["c:/directory/file1.mnt","c:/directory/file2.mnt",...]
        """
        for i in range(1, 10):
            open(tmp_path / f"input{i}.asc", "w").close()
        infiles, _ = MNT2Heightmap._make_paths([str(tmp_path)])
        expected_infiles = [p.resolve() for p in tmp_path.iterdir()]
        infiles_abs = [infile.resolve() for infile in infiles]
        assert infiles_abs == expected_infiles


    def test_output_name_when_input_is_directory(self, tmp_path):
        """
        When output = "c:/directory", make_paths returns "c:/directory/<input file stem>_<downscalefactor>_<date>.png"
        """
        open(tmp_path/'plop.asc', 'w').close()
        open(tmp_path/'plop2.asc', 'w').close()
        infiles, outpath = MNT2Heightmap._make_paths(
            inpaths=[str(tmp_path)],
            outpath=Path("."),
            dsf=1,
            transp=False
        )
        date = datetime.today().strftime('%Y-%m-%d')
        assert outpath.resolve() == Path(f"./{tmp_path.stem}_scale1_{date}.png").resolve()

    def test_nonexistent_path(self, tmp_path):
        """

        :param tmp_path:
        :return:
        """
        non_existent = tmp_path / "doesnotexist.asc"
        try:
            MNT2Heightmap._make_paths(inpaths=[str(non_existent)])
            assert False, "Should have raised FileNotFoundError"
        except FileNotFoundError as e:
            assert str(non_existent) in str(e)

    def test_output_path_when_output_is_single_file(self, tmp_path):
        """Test that when output is a single file path, it is returned correctly"""
        inpath = tmp_path / "in.asc"
        inpath.touch()
        outpath = tmp_path / "out.png"
        _, result_out = MNT2Heightmap._make_paths(
            inpaths=[str(inpath)],
            outpath=outpath,
            dsf=1,
            transp=False
        )
        assert result_out.resolve() == outpath.resolve()

    def test_output_path_when_output_is_directory_and_input_is_file(self, tmp_path):
        """Test that when output is a directory, the output filename is constructed correctly"""
        inpath = tmp_path / "in.asc"
        inpath.touch()
        _, result_out = MNT2Heightmap._make_paths(
            inpaths=[str(inpath)],
            outpath=tmp_path,
            dsf=1, transp=False
        )
        date = datetime.today().strftime('%Y-%m-%d')
        expected_out = tmp_path / f"in_scale1_{date}.png"
        assert result_out.resolve() == expected_out.resolve()

    def test_output_path_when_output_is_directory_and_input_is_directory(self, tmp_path):
        """Test that when output is a directory and input is a directory, the output filename is constructed correctly"""
        [(tmp_path / f"input{i}.asc").touch() for i in range(1, 4)]
        _, result_out = MNT2Heightmap._make_paths(
            inpaths=[str(tmp_path)],
            outpath=tmp_path,
            dsf=1, transp=False
        )
        date = datetime.today().strftime('%Y-%m-%d')
        expected_out = tmp_path / f"{tmp_path.name}_scale1_{date}.png"
        assert result_out.resolve() == expected_out.resolve()
