## Morphology Analysis

- you need to have [git lfs](https://git-lfs.com) working on your machine
- other dependencies are managed with [mise](https://mise.jdx.dev/)
- copy `default.ini` to `config.ini` and change it to your liking
- run `make all` or manually run scripts with `uv run`

## Notes

- `output` folder content is treated as ephemeral and can be easily cleared with `make clean`. Copy results you care about into `preserved_output` which is ignored by git and `make clean`. This is where the results of segmentation are saved to.
- The lifs have already been converted to tiffs and are tracked in this repo using LFS. You can re-run conversion by running `lif2tiff.py` after setting the correct `raw_data` path in `config.ini`.
- Results of segmentation are stores as an HDF5 file.


## Processing pipeline

1. LIF files are converted into TIFF files using `readlif` Python library
  - scaled down to 8bit
  - one TIFF per channel (nucleus staining, cell body staining, brightfield)
2. nucleus channel segmented into binary masks
  - Otsu thresholding (skimage)
  - removal of areas below 1000 px-squared
3. brightfield segmented into binary masks of cell bodys
  - Meijering neuriteness filter with sigmas of 2,3,4 (skimage)
  - thresholding using triangle algorithm (skimage)
  - removal of speckle (areas below 50 px-squared)
  - binary closing with a disk of 10px radius (skimage)
4. Sholl analysis
  - cell body mask is skeletonized (skimage)
  - calculate distance of each skeleton pixel to the center of the nucleus
  - for eash Sholl radius
    - select all pixels whose distance matches the radius plus minus 1
    - dilate pixels with a disk of radius 2
    - split into distinct connected regions (connectivity uses Moore neighbourhoood i.e. 8 neighbours per pixel)
    - count distinct regions
5. Manual selection to exclude:
  - dead cells
  - cells touching edge of FOV
  - cells touching other cells
