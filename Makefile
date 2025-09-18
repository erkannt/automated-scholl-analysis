.PHONY: all
all: overview segmentation sholl plots

.PHONY: plots
plots:
	uv run plot_results.py
	pnpm prettier -w results.html

.PHONY: overview
overview:
	uv run place_channels_next_to_each_other.py

.PHONY: segmentation
segmentation:
	uv run segmentation.py

.PHONY: sholl
sholl:
	uv run sholl_analysis.py

.PHONY: tiffs
tiffs:
	uv run lif2tiff.py

.PHONY: clean
clean:
	rm -rf output/*
